"""
منطق کسب‌وکار سفارش و سبد — جدا از لایه HTTP.
"""
from __future__ import annotations

import logging

from django.db import transaction

from products.models import Product

from .emails import send_order_confirmed_notification
from .models import (
    Cart,
    CartItem,
    Order,
    OrderItem,
    OrderStatusLog,
    generate_unique_tracking_code,
)

logger = logging.getLogger(__name__)


class OrderError(Exception):
    """خطای دامنه سفارش با پیام قابل‌نمایش به کاربر."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class EmptyCartError(OrderError):
    pass


class InvalidOrderStateError(OrderError):
    pass


def log_order_status(
    order: Order,
    *,
    to_status: str,
    from_status: str | None = None,
    source: str = OrderStatusLog.SOURCE_OTHER,
    actor=None,
    note: str = "",
) -> OrderStatusLog:
    """ثبت یک ردیف در تاریخچه وضعیت سفارش + لاگ فایل."""
    prev = from_status if from_status is not None else ""
    entry = OrderStatusLog.objects.create(
        order=order,
        from_status=prev,
        to_status=to_status,
        source=source,
        actor=actor,
        note=(note or "")[:255],
    )
    actor_label = getattr(actor, "mobile", None) or getattr(actor, "pk", None) or "system"
    logger.info(
        "order_status order_id=%s tracking=%s %s→%s source=%s actor=%s note=%s",
        order.pk,
        order.tracking_code,
        prev or "-",
        to_status,
        source,
        actor_label,
        note or "",
    )
    return entry


def get_or_create_cart(user) -> Cart:
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def resolve_product(*, product_id=None, product_code=None) -> Product | None:
    if product_id:
        try:
            return Product.objects.get(pk=product_id, is_active=True)
        except (Product.DoesNotExist, ValueError, TypeError):
            return None
    if product_code:
        try:
            return Product.objects.get(code=product_code, is_active=True)
        except Product.DoesNotExist:
            return None
    return None


def add_product_to_cart(cart: Cart, product: Product) -> tuple[CartItem, bool]:
    if not product.price_is_available:
        raise OrderError("سامانه قیمت طلا در دسترس نیست؛ فعلاً نمی‌توان به سبد اضافه کرد.")

    item, created = CartItem.objects.get_or_create(
        cart=cart,
        product=product,
        defaults={"quantity": 1},
    )
    return item, created


def _build_order_lines(cart_items) -> tuple[list[dict], list[str]]:
    lines: list[dict] = []
    removed_names: list[str] = []

    for cart_item in cart_items:
        product = cart_item.product
        if not product.is_active:
            removed_names.append(product.name)
            cart_item.delete()
            continue

        unit_price = product.price
        gold_per_gram = product._gold_price_per_gram()
        if unit_price is None or gold_per_gram is None:
            raise OrderError(
                "سامانه قیمت طلا در دسترس نیست؛ ثبت سفارش ممکن نیست. کمی بعد دوباره تلاش کنید."
            )

        line_total = unit_price * cart_item.quantity
        lines.append(
            {
                "product": product,
                "product_code": product.code,
                "product_name": product.name,
                "weight": product.weight,
                "karat": product.karat,
                "wage": product.wage,
                "gold_price_per_gram": gold_per_gram,
                "unit_price": unit_price,
                "quantity": cart_item.quantity,
                "total_price": line_total,
            }
        )

    return lines, removed_names


@transaction.atomic
def create_order_from_cart(cart: Cart, *, note: str = "") -> Order:
    items = list(cart.items.select_related("product").all())
    if not items:
        raise EmptyCartError("سبد خرید شما خالی است.")

    lines, removed_names = _build_order_lines(items)
    if not lines:
        raise OrderError("هیچ محصول معتبری برای ثبت سفارش وجود ندارد.")

    total_amount = sum(line["total_price"] for line in lines)

    order = Order.objects.create(
        user=cart.user,
        status=Order.STATUS_PENDING,
        total_amount=total_amount,
        note=(note or "").strip(),
        tracking_code=generate_unique_tracking_code(),
    )

    for line in lines:
        product = line.pop("product")
        OrderItem.objects.create(order=order, product=product, **line)
        product.is_active = False
        product.save(update_fields=["is_active"])

    cart.items.all().delete()

    log_order_status(
        order,
        from_status="",
        to_status=Order.STATUS_PENDING,
        source=OrderStatusLog.SOURCE_CREATED,
        actor=cart.user,
        note="ثبت سفارش از سبد خرید",
    )

    order._removed_product_names = removed_names  # noqa: SLF001
    return order


@transaction.atomic
def cancel_order_and_restock(
    order: Order,
    *,
    actor=None,
    by_staff: bool = False,
    note: str = "",
) -> None:
    if order.status not in (Order.STATUS_PENDING, Order.STATUS_CONFIRMED):
        raise InvalidOrderStateError("این سفارش قابل لغو نیست.")

    prev = order.status
    order.status = Order.STATUS_CANCELLED
    order.save(update_fields=["status", "updated_at"])

    for item in order.items.select_related("product"):
        product = item.product
        if product is not None and not product.is_active:
            product.is_active = True
            product.save(update_fields=["is_active"])

    source = (
        OrderStatusLog.SOURCE_CANCELLED_STAFF
        if by_staff
        else OrderStatusLog.SOURCE_CANCELLED_USER
    )
    log_order_status(
        order,
        from_status=prev,
        to_status=Order.STATUS_CANCELLED,
        source=source,
        actor=actor,
        note=note or ("لغو توسط پرسنل" if by_staff else "لغو توسط مشتری"),
    )


@transaction.atomic
def confirm_order(order: Order, *, actor=None) -> str:
    if order.status != Order.STATUS_PENDING:
        raise InvalidOrderStateError("فقط سفارش در انتظار قابل تأیید است.")

    prev = order.status
    pickup_code = order.mark_confirmed()

    log_order_status(
        order,
        from_status=prev,
        to_status=Order.STATUS_CONFIRMED,
        source=OrderStatusLog.SOURCE_CONFIRMED,
        actor=actor,
        note="تأیید نهایی سفارش و صدور کد تحویل",
    )

    # بعد از commit تراکنش، ایمیل ارسال شود تا در صورت rollback ایمیل نرود.
    transaction.on_commit(lambda: send_order_confirmed_notification(order))

    return pickup_code


@transaction.atomic
def deliver_order(order: Order, staff_user, pickup_code: str) -> None:
    ok, msg = order.verify_pickup_code(pickup_code)
    if not ok:
        raise OrderError(msg)

    prev = order.status
    order.mark_delivered(staff_user)

    log_order_status(
        order,
        from_status=prev,
        to_status=Order.STATUS_DELIVERED,
        source=OrderStatusLog.SOURCE_DELIVERED,
        actor=staff_user,
        note="تحویل حضوری با کد صحیح",
    )
