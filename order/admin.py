from django.contrib import admin

from .models import Cart, CartItem, Order, OrderItem, OrderStatusLog


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0
    readonly_fields = ("added_at",)


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("user", "items_count", "updated_at")
    search_fields = ("user__mobile",)
    inlines = [CartItemInline]

    def items_count(self, obj):
        return obj.items.count()

    items_count.short_description = "تعداد آیتم"


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = (
        "product_code",
        "product_name",
        "weight",
        "karat",
        "wage",
        "gold_price_per_gram",
        "unit_price",
        "quantity",
        "total_price",
    )


class OrderStatusLogInline(admin.TabularInline):
    model = OrderStatusLog
    extra = 0
    can_delete = False
    readonly_fields = (
        "from_status",
        "to_status",
        "source",
        "actor",
        "note",
        "created_at",
    )
    ordering = ("created_at",)

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "tracking_code",
        "user",
        "status",
        "pickup_code",
        "total_amount",
        "created_at",
        "delivered_at",
    )
    list_filter = ("status", "created_at")
    search_fields = (
        "tracking_code",
        "user__mobile",
        "user__first_name",
        "user__last_name",
        "id",
        "pickup_code",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
        "total_amount",
        "tracking_code",
        "pickup_code",
        "pickup_code_attempts",
        "pickup_code_locked_until",
        "delivered_at",
        "delivered_by",
    )
    inlines = [OrderItemInline, OrderStatusLogInline]


@admin.register(OrderStatusLog)
class OrderStatusLogAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "order",
        "from_status",
        "to_status",
        "source",
        "actor",
        "created_at",
    )
    list_filter = ("to_status", "source", "created_at")
    search_fields = (
        "order__tracking_code",
        "order__id",
        "actor__mobile",
        "note",
    )
    readonly_fields = (
        "order",
        "from_status",
        "to_status",
        "source",
        "actor",
        "note",
        "created_at",
    )
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
