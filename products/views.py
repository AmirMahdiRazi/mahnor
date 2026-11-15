from django.shortcuts import render, get_object_or_404
from .models import Category, Product


def home(request):
    categories = Category.objects.filter(is_active=True).prefetch_related("products")
    products = (
        Product.objects.filter(is_active=True)
        .select_related("category")
        .order_by("-created_at")
    )
    return render(request, "home/home.html", {
        "categories": categories,
        "products": products,
    })


def product_detail(request, code):
    """
    صفحه جزئیات یک محصول.
    الان با فیلد code جستجو می‌کند.
    بعداً اگر خواستی به جای code از slug یا هر فیلد دیگری استفاده کنی،
    فقط همین get_object_or_404 را تغییر بده.
    """
    product = get_object_or_404(
        Product.objects.select_related("category"),
        code=code,
        is_active=True,
    )
    return render(request, "product/product.html", {
        "item": product,  # تمپلیت product.html از متغیر item استفاده می‌کند
    })
