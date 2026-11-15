from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from products.models import Product

from .models import Cart, CartItem, Order, OrderItem


def get_or_create_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


@login_required
@require_POST
def add_to_cart(request):
    """
    افزودن محصول به سبد.
    از فرم صفحه محصول فراخوانی می‌شود.
    """
    product_id = request.POST.get("item_id") or request.POST.get("product_id")
    product_code = request.POST.get("item_code") or request.POST.get("code")
    quantity = int(request.POST.get("quantity", 1))

    if product_id:
        product = get_object_or_404(Product, pk=product_id, is_active=True)
    elif product_code:
        product = get_object_or_404(Product, code=product_code, is_active=True)
    else:
        messages.error(request, "محصول مشخص نشده است.")
        return redirect(request.META.get("HTTP_REFERER", "home"))

    # چون قطعات طلا معمولاً یکتا هستند، quantity را ۱ نگه می‌داریم
    quantity = 1

    cart = get_or_create_cart(request.user)

    # اگر قبلاً در سبد بود، دوباره اضافه نکن
    item, created = CartItem.objects.get_or_create(
        cart=cart,
        product=product,
        defaults={"quantity": quantity},
    )
    if not created:
        messages.info(request, "این محصول از قبل در سبد شماست.")
    else:
        messages.success(request, f"{product.name} به سبد اضافه شد.")

    # اگر درخواست AJAX بود
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({
            "ok": True,
            "message": "به سبد اضافه شد",
            "cart_count": cart.items_count,
        })

    return redirect("order:cart")


@login_required
def cart_view(request):
    """صفحه سبد خرید — قیمت‌ها لحظه‌ای نمایش داده می‌شوند."""
    cart = get_or_create_cart(request.user)
    items = cart.items.select_related("product", "product__category").all()

    context = {
        "cart": cart,
        "items": items,
        "total": cart.total_price,
    }
    return render(request, "order/cart.html", context)


@login_required
@require_POST
def remove_from_cart(request, item_id):
    """حذف یک آیتم از سبد."""
    cart = get_or_create_cart(request.user)
    item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    item.delete()
    messages.success(request, "محصول از سبد حذف شد.")
    return redirect("order:cart")


@login_required
@require_POST
def clear_cart(request):
    """خالی کردن کامل سبد."""
    cart = get_or_create_cart(request.user)
    cart.items.all().delete()
    messages.success(request, "سبد خرید خالی شد.")
    return redirect("order:cart")


@login_required
@require_POST
def create_order(request):
    """
    ثبت سفارش از روی سبد.
    در این لحظه قیمت‌ها و اجرت قفل می‌شوند.
    """
    cart = get_or_create_cart(request.user)
    items = list(cart.items.select_related("product").all())

    if not items:
        messages.warning(request, "سبد خرید شما خالی است.")
        return redirect("order:cart")

    note = request.POST.get("note", "").strip()

    with transaction.atomic():
        order_items_data = []
        total_amount = 0

        for cart_item in items:
            product = cart_item.product

            # دوباره چک کنیم محصول هنوز فعال باشد
            if not product.is_active:
                messages.error(
                    request,
                    f"محصول «{product.name}» دیگر موجود نیست و از سبد حذف شد."
                )
                cart_item.delete()
                continue

            # قیمت لحظه‌ای را قفل می‌کنیم
            unit_price = product.price
            gold_per_gram = product._gold_price_per_gram()
            line_total = unit_price * cart_item.quantity

            order_items_data.append({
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
            })
            total_amount += line_total

        if not order_items_data:
            messages.error(request, "هیچ محصول معتبری برای ثبت سفارش وجود ندارد.")
            return redirect("order:cart")

        # ساخت سفارش
        order = Order.objects.create(
            user=request.user,
            status=Order.STATUS_PENDING,
            total_amount=total_amount,
            note=note,
        )

        # ساخت آیتم‌ها + غیرفعال کردن محصولات (چون فروخته شدند)
        for data in order_items_data:
            product = data.pop("product")
            OrderItem.objects.create(order=order, product=product, **data)

            # قطعه فروخته شد → از ویترین خارج شود
            product.is_active = False
            product.save(update_fields=["is_active"])

        # خالی کردن سبد
        cart.items.all().delete()

    messages.success(
        request,
        f"سفارش شما با شماره {order.pk} ثبت شد. لطفاً برای تحویل حضوری به گالری مراجعه کنید."
    )
    return redirect("order:order_detail", order_id=order.pk)


@login_required
def order_list(request):
    """لیست سفارش‌های کاربر."""
    orders = (
        Order.objects.filter(user=request.user)
        .prefetch_related("items")
        .order_by("-created_at")
    )
    return render(request, "order/order_list.html", {"orders": orders})


@login_required
def order_detail(request, order_id):
    """جزئیات یک سفارش."""
    order = get_object_or_404(
        Order.objects.prefetch_related("items"),
        pk=order_id,
        user=request.user,
    )
    return render(request, "order/order_detail.html", {"order": order})


@login_required
@require_POST
def cancel_order(request, order_id):
    """لغو سفارش توسط کاربر (فقط اگر هنوز pending باشد)."""
    order = get_object_or_404(Order, pk=order_id, user=request.user)

    if not order.can_cancel:
        messages.error(request, "این سفارش قابل لغو نیست.")
        return redirect("order:order_detail", order_id=order.pk)

    with transaction.atomic():
        order.status = Order.STATUS_CANCELLED
        order.save(update_fields=["status", "updated_at"])

        # برگرداندن محصولات به حالت فعال (اختیاری — اگر بخوای)
        for item in order.items.select_related("product"):
            if item.product and not item.product.is_active:
                item.product.is_active = True
                item.product.save(update_fields=["is_active"])

    messages.success(request, "سفارش با موفقیت لغو شد.")
    return redirect("order:order_list")
