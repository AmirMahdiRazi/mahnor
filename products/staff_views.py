"""
پنل پرسنل برای مدیریت محصولات گالری.
"""
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .forms import ProductForm
from .models import Product


@staff_member_required
def staff_product_list(request):
    q = (request.GET.get("q") or "").strip()
    qs = Product.objects.select_related("category").order_by("-created_at")

    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(code__icontains=q)
            | Q(detail__icontains=q)
            | Q(category__name__icontains=q)
        )

    return render(
        request,
        "products/staff/product_list.html",
        {
            "products": qs[:200],
            "q": q,
            "total_count": Product.objects.count(),
            "active_count": Product.objects.filter(is_active=True).count(),
        },
    )


@staff_member_required
@require_http_methods(["GET", "POST"])
def staff_product_create(request):
    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save()
            messages.success(
                request,
                f"محصول «{product.name}» با کد {product.code} ثبت شد.",
            )
            if request.POST.get("_add_another"):
                return redirect("products:staff_product_create")
            return redirect("products:staff_product_list")
        messages.error(request, "لطفاً خطاهای فرم را برطرف کنید.")
    else:
        form = ProductForm(initial={"karat": 18, "is_active": True})

    return render(
        request,
        "products/staff/product_form.html",
        {
            "form": form,
            "page_title": "ثبت کالای جدید",
            "submit_label": "ثبت کالا",
            "is_edit": False,
        },
    )


@staff_member_required
@require_http_methods(["GET", "POST"])
def staff_product_edit(request, product_id):
    product = get_object_or_404(Product.objects.select_related("category"), pk=product_id)

    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            product = form.save()
            messages.success(
                request,
                f"محصول «{product.name}» به‌روزرسانی شد.",
            )
            return redirect("products:staff_product_list")
        messages.error(request, "لطفاً خطاهای فرم را برطرف کنید.")
    else:
        form = ProductForm(instance=product)

    return render(
        request,
        "products/staff/product_form.html",
        {
            "form": form,
            "product": product,
            "page_title": f"ویرایش: {product.name}",
            "submit_label": "ذخیره تغییرات",
            "is_edit": True,
        },
    )
