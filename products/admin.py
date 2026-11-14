from django.contrib import admin

from .models import Category, Product


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "slug")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "code",
        "category",
        "karat",
        "weight",
        "wage",
        "is_active",
        "created_at",
    )
    list_filter = ("category", "is_active", "karat")
    search_fields = ("name", "code", "detail")
    list_editable = ("is_active",)
    readonly_fields = ("created_at", "updated_at")
    autocomplete_fields = ("category",)
