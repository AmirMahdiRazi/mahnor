from django.shortcuts import render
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