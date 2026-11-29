from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User, Wallet, WalletDeposit
from .forms import CustomUserCreationForm, CustomUserChangeForm


@admin.register(User)
class CustomUserAdmin(UserAdmin):

    add_form = CustomUserCreationForm
    form = CustomUserChangeForm
    model = User

    list_display = (
        "mobile",
        "is_active",
        "is_staff",
        "is_superuser",
    )

    ordering = ("mobile",)

    fieldsets = (
        (None, {
            "fields": ("mobile", "password"),
        }),
        ("Personal info", {
            "fields": ("first_name", "last_name", "email"),
        }),
        ("Permissions", {
            "fields": (
                "is_active",
                "is_staff",
                "is_superuser",
                "groups",
                "user_permissions",
            ),
        }),
        ("Important dates", {
            "fields": ("last_login", "date_joined"),
        }),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": (
                "mobile",
                "password1",
                "password2",
                "is_active",
                "is_staff",
                "is_superuser",
            ),
        }),
    )

    search_fields = ("mobile",)

    filter_horizontal = ("groups", "user_permissions")


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "balance",
        "melted_gold",
        "gold_sot",
        "updated_at",
        "created_at",
    )
    search_fields = ("user__mobile",)
    readonly_fields = ("updated_at", "created_at")
    ordering = ("-updated_at",)
    fieldsets = (
        (None, {
            "fields": ("user",),
        }),
        ("موجودی", {
            "fields": ("balance", "melted_gold", "gold_sot"),
        }),
        ("زمان", {
            "fields": ("created_at", "updated_at"),
        }),
    )


@admin.register(WalletDeposit)
class WalletDepositAdmin(admin.ModelAdmin):
    """فقط مشاهده برای الان — تأیید ادمین بعداً اضافه می‌شود."""

    list_display = (
        "ref_code",
        "user",
        "amount",
        "status",
        "created_at",
        "submitted_at",
    )
    list_filter = ("status",)
    search_fields = ("ref_code", "user__mobile", "bank_tracking")
    readonly_fields = (
        "ref_code",
        "user",
        "amount",
        "card_number",
        "expires_at",
        "paid_at",
        "bank_tracking",
        "receipt_image",
        "user_note",
        "created_at",
        "submitted_at",
        "status",
    )
    ordering = ("-created_at",)
