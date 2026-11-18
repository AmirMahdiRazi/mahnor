"""
پنل پرسنل برای مدیریت محصولات و دسته‌های گالری.
"""
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from .forms import CategoryForm, ProductForm
from .models import Category, Product


# ---------------------------------------------------------------------------
# محصولات
# ---------------------------------------------------------------------------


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
    initial = {"karat": 18, "is_active": True}
    cat_id = request.GET.get("category")
    if cat_id and str(cat_id).isdigit():
        if Category.objects.filter(pk=int(cat_id), is_active=True).exists():
            initial["category"] = int(cat_id)

    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save()
            messages.success(
                request,
                f"محصول «{product.name}» با کد {product.code} ثبت شد.",
            )
            if request.POST.get("_add_another"):
                return redirect("staff_product_create")
            return redirect("staff_product_list")
        messages.error(request, "لطفاً خطاهای فرم را برطرف کنید.")
    else:
        form = ProductForm(initial=initial)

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
            return redirect("staff_product_list")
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


# ---------------------------------------------------------------------------
# دسته‌ها
# ---------------------------------------------------------------------------


@staff_member_required
def staff_category_list(request):
    q = (request.GET.get("q") or "").strip()
    qs = Category.objects.annotate(product_count=Count("products")).order_by(
        "sort_order", "name"
    )
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(slug__icontains=q))

    return render(
        request,
        "products/staff/category_list.html",
        {
            "categories": qs,
            "q": q,
            "total_count": Category.objects.count(),
            "active_count": Category.objects.filter(is_active=True).count(),
        },
    )


@staff_member_required
@require_http_methods(["GET", "POST"])
def staff_category_create(request):
    """
    ثبت دسته جدید.
    اگر ?next=product_create باشد بعد از ذخیره به فرم کالا برمی‌گردد
    و دسته تازه‌ثبت‌شده از قبل انتخاب می‌شود.
    """
    next_to = (request.GET.get("next") or request.POST.get("next") or "").strip()

    if request.method == "POST":
        form = CategoryForm(request.POST)
        if form.is_valid():
            category = form.save()
            messages.success(request, f"دسته «{category.name}» ثبت شد.")
            if next_to == "product_create":
                url = reverse("staff_product_create")
                return redirect(f"{url}?category={category.pk}")
            if request.POST.get("_add_another"):
                return redirect("staff_category_create")
            return redirect("staff_category_list")
        messages.error(request, "لطفاً خطاهای فرم را برطرف کنید.")
    else:
        form = CategoryForm(initial={"sort_order": 0, "is_active": True})

    return render(
        request,
        "products/staff/category_form.html",
        {
            "form": form,
            "page_title": "ثبت دسته جدید",
            "submit_label": "ثبت دسته",
            "is_edit": False,
            "next": next_to,
        },
    )


@staff_member_required
@require_http_methods(["GET", "POST"])
def staff_category_edit(request, category_id):
    category = get_object_or_404(Category, pk=category_id)

    if request.method == "POST":
        form = CategoryForm(request.POST, instance=category)
        if form.is_valid():
            category = form.save()
            messages.success(request, f"دسته «{category.name}» به‌روزرسانی شد.")
            return redirect("staff_category_list")
        messages.error(request, "لطفاً خطاهای فرم را برطرف کنید.")
    else:
        form = CategoryForm(instance=category)

    return render(
        request,
        "products/staff/category_form.html",
        {
            "form": form,
            "category": category,
            "page_title": f"ویرایش دسته: {category.name}",
            "submit_label": "ذخیره تغییرات",
            "is_edit": True,
            "next": "",
        },
    )
