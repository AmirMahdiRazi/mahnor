"""
منطق کسب‌وکار سفارش و سبد — جدا از لایه HTTP.
"""
from __future__ import annotations

from django.db import transaction

from products.models import Product

from .emails import send_order_confirmed_notification
from .models import Cart, CartItem, Order, OrderItem, generate_unique_tracking_code


class OrderError(Exception):
    """خطای دامنه سفارش با پیام قابل‌نمایش به کاربر."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class EmptyCartError(OrderError):
    pass


class InvalidOrderStateError(OrderError):
    pass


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

    order._removed_product_names = removed_names  # noqa: SLF001
    return order


@transaction.atomic
def cancel_order_and_restock(order: Order) -> None:
    if order.status not in (Order.STATUS_PENDING, Order.STATUS_CONFIRMED):
        raise InvalidOrderStateError("این سفارش قابل لغو نیست.")

    order.status = Order.STATUS_CANCELLED
    order.save(update_fields=["status", "updated_at"])

    for item in order.items.select_related("product"):
        product = item.product
        if product is not None and not product.is_active:
            product.is_active = True
            product.save(update_fields=["is_active"])


@transaction.atomic
def confirm_order(order: Order) -> str:
    if order.status != Order.STATUS_PENDING:
        raise InvalidOrderStateError("فقط سفارش در انتظار قابل تأیید است.")
    pickup_code = order.mark_confirmed()

    # بعد از commit تراکنش، ایمیل ارسال شود تا در صورت rollback ایمیل نرود.
    transaction.on_commit(lambda: send_order_confirmed_notification(order))

    return pickup_code


@transaction.atomic
def deliver_order(order: Order, staff_user, pickup_code: str) -> None:
    ok, msg = order.verify_pickup_code(pickup_code)
    if not ok:
        raise OrderError(msg)
    order.mark_delivered(staff_user)
