from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User, Wallet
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
