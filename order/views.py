from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import Wallet

from .models import CartItem, Order
from .services import (
    EmptyCartError,
    OrderError,
    add_product_to_cart,
    cancel_order_and_restock,
    create_order_from_cart,
    get_or_create_cart,
    resolve_product,
)


@login_required
@require_POST
def add_to_cart(request):
    product = resolve_product(
        product_id=request.POST.get("item_id") or request.POST.get("product_id"),
        product_code=request.POST.get("item_code") or request.POST.get("code"),
    )
    if product is None:
        messages.error(request, "محصول مشخص نشده یا موجود نیست.")
        return redirect(request.META.get("HTTP_REFERER", "home"))

    cart = get_or_create_cart(request.user)
    try:
        _, created = add_product_to_cart(cart, product)
    except OrderError as exc:
        messages.error(request, exc.message)
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"ok": False, "message": exc.message}, status=503)
        return redirect(request.META.get("HTTP_REFERER", "home"))

    if created:
        messages.success(request, f"{product.name} به سبد اضافه شد.")
    else:
        messages.info(request, "این محصول از قبل در سبد شماست.")

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({
            "ok": True,
            "message": "به سبد اضافه شد",
            "cart_count": cart.items_count,
        })

    return redirect("order:cart")


@login_required
def cart_view(request):
    cart = get_or_create_cart(request.user)
    items = cart.items.select_related("product", "product__category").all()
    return render(
        request,
        "order/cart.html",
        {"cart": cart, "items": items, "total": cart.total_price},
    )


@login_required
@require_POST
def remove_from_cart(request, item_id):
    cart = get_or_create_cart(request.user)
    item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    item.delete()
    messages.success(request, "محصول از سبد حذف شد.")
    return redirect("order:cart")


@login_required
@require_POST
def clear_cart(request):
    cart = get_or_create_cart(request.user)
    cart.items.all().delete()
    messages.success(request, "سبد خرید خالی شد.")
    return redirect("order:cart")


@login_required
@require_POST
def create_order(request):
    cart = get_or_create_cart(request.user)
    note = request.POST.get("note", "")

    try:
        order = create_order_from_cart(cart, note=note)
    except EmptyCartError as exc:
        messages.warning(request, exc.message)
        return redirect("order:cart")
    except OrderError as exc:
        messages.error(request, exc.message)
        return redirect("order:cart")

    for name in getattr(order, "_removed_product_names", []):
        messages.error(request, f"محصول «{name}» دیگر موجود نیست و از سبد حذف شد.")

    messages.success(request, f"سفارش شماره {order.user_order_number} ثبت شد.")
    return redirect("order:order_detail", order_id=order.pk)


@login_required
def order_list(request):
    orders = list(
        Order.objects.filter(user=request.user)
        .prefetch_related("items")
        .order_by("-created_at")
    )
    ready = next(
        (o for o in orders if o.status == Order.STATUS_CONFIRMED and o.pickup_code),
        None,
    )
    wallet, _ = Wallet.objects.get_or_create(user=request.user)
    return render(
        request,
        "order/order_list.html",
        {"orders": orders, "ready_order": ready, "wallet": wallet},
    )


@login_required
def order_detail(request, order_id):
    order = get_object_or_404(
        Order.objects.prefetch_related("items", "status_logs"),
        pk=order_id,
        user=request.user,
    )
    return render(request, "order/order_detail.html", {"order": order})


@login_required
@require_POST
def cancel_order(request, order_id):
    order = get_object_or_404(Order, pk=order_id, user=request.user)

    if not order.can_cancel:
        messages.error(request, "این سفارش قابل لغو نیست.")
        return redirect("order:order_detail", order_id=order.pk)

    try:
        cancel_order_and_restock(
            order,
            actor=request.user,
            by_staff=False,
            note="لغو توسط مشتری",
        )
    except OrderError as exc:
        messages.error(request, exc.message)
        return redirect("order:order_detail", order_id=order.pk)

    messages.success(request, "سفارش با موفقیت لغو شد.")
    return redirect("order:order_list")
