from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.db import transaction
from django.utils import timezone
from django.utils.html import format_html

from .forms import CustomUserCreationForm, CustomUserChangeForm
from .models import SiteSettings, User, Wallet, WalletConvert, WalletDeposit, WalletWithdraw


@admin.register(User)
class CustomUserAdmin(UserAdmin):

    add_form = CustomUserCreationForm
    form = CustomUserChangeForm
    model = User

    list_display = (
        "mobile",
        "first_name",
        "last_name",
        "national_id",
        "birth_date",
        "is_active",
        "is_staff",
    )

    ordering = ("mobile",)

    fieldsets = (
        (None, {"fields": ("mobile", "password")}),
        ("اطلاعات شخصی", {
            "fields": ("first_name", "last_name", "email", "national_id", "birth_date"),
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
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": (
                "mobile",
                "password1",
                "password2",
                "first_name",
                "last_name",
                "national_id",
                "birth_date",
                "is_active",
                "is_staff",
                "is_superuser",
            ),
        }),
    )

    search_fields = ("mobile", "national_id", "first_name", "last_name")
    filter_horizontal = ("groups", "user_permissions")


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ("user", "balance", "melted_gold", "gold_sot", "updated_at", "created_at")
    search_fields = ("user__mobile",)
    readonly_fields = ("updated_at", "created_at")
    ordering = ("-updated_at",)


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ("convert_fee_percent", "convert_min_rial", "updated_at")

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WalletConvert)
class WalletConvertAdmin(admin.ModelAdmin):
    list_display = (
        "ref_code",
        "user",
        "amount_rial",
        "gold_grams",
        "status",
        "created_at",
        "reviewed_at",
    )
    list_filter = ("status",)
    search_fields = ("ref_code", "user__mobile")
    ordering = ("-created_at",)
    readonly_fields = (
        "ref_code",
        "user",
        "amount_rial",
        "fee_percent",
        "fee_rial",
        "net_rial",
        "gold_price_per_gram",
        "gold_grams",
        "user_note",
        "created_at",
        "reviewed_at",
        "balance_held",
    )

    def has_add_permission(self, request):
        return False


@admin.register(WalletDeposit)
class WalletDepositAdmin(admin.ModelAdmin):
    list_display = (
        "ref_code",
        "user_mobile",
        "amount_display",
        "status",
        "bank_tracking",
        "submitted_at",
        "reviewed_at",
        "created_at",
        "receipt_preview",
    )
    list_filter = ("status", "created_at", "submitted_at")
    search_fields = ("ref_code", "user__mobile", "user__first_name", "user__last_name", "bank_tracking")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    list_per_page = 25

    readonly_fields = (
        "ref_code", "user", "amount", "card_number", "expires_at", "paid_at",
        "bank_tracking", "receipt_image", "user_note", "created_at",
        "submitted_at", "reviewed_at", "receipt_preview",
    )

    fieldsets = (
        ("شناسه تراکنش", {"fields": ("ref_code", "status", "user", "amount")}),
        ("اطلاعات پرداخت کاربر", {
            "fields": ("paid_at", "bank_tracking", "card_number", "user_note", "receipt_image", "receipt_preview"),
        }),
        ("زمان‌ها", {"fields": ("created_at", "expires_at", "submitted_at", "reviewed_at")}),
        ("بررسی ادمین", {"fields": ("admin_note",)}),
    )

    actions = ("approve_deposits", "reject_deposits")

    @admin.display(description="موبایل", ordering="user__mobile")
    def user_mobile(self, obj):
        return obj.user.mobile

    @admin.display(description="مبلغ (ریال)", ordering="amount")
    def amount_display(self, obj):
        try:
            return f"{int(obj.amount):,}".replace(",", "٬")
        except (TypeError, ValueError):
            return obj.amount

    @admin.display(description="رسید")
    def receipt_preview(self, obj):
        if not obj.receipt_image:
            return "—"
        try:
            return format_html(
                '<a href="{}" target="_blank" rel="noopener">'
                '<img src="{}" alt="رسید" style="max-height:64px;max-width:96px;border-radius:6px;" />'
                "</a>",
                obj.receipt_image.url,
                obj.receipt_image.url,
            )
        except Exception:
            return "فایل"

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("user")

    @admin.action(description="✓ تأیید و شارژ کیف پول")
    def approve_deposits(self, request, queryset):
        approved = 0
        skipped = 0
        for deposit in queryset.select_related("user"):
            if deposit.status != WalletDeposit.STATUS_PENDING:
                skipped += 1
                continue
            try:
                with transaction.atomic():
                    deposit = WalletDeposit.objects.select_for_update().get(pk=deposit.pk)
                    if deposit.status != WalletDeposit.STATUS_PENDING:
                        skipped += 1
                        continue
                    wallet, _ = Wallet.objects.select_for_update().get_or_create(user=deposit.user)
                    credit = int(deposit.amount)
                    wallet.balance = int(wallet.balance) + credit
                    wallet.save(update_fields=["balance", "updated_at"])
                    deposit.status = WalletDeposit.STATUS_APPROVED
                    deposit.reviewed_at = timezone.now()
                    deposit.save(update_fields=["status", "reviewed_at"])
                    approved += 1
            except Exception as exc:
                self.message_user(request, f"خطا در تأیید {deposit.ref_code}: {exc}", level=messages.ERROR)
        if approved:
            self.message_user(request, f"{approved} تراکنش تأیید شد.", level=messages.SUCCESS)
        if skipped:
            self.message_user(request, f"{skipped} مورد رد شد.", level=messages.WARNING)

    @admin.action(description="✗ رد درخواست")
    def reject_deposits(self, request, queryset):
        rejected = 0
        for deposit in queryset:
            if deposit.status != WalletDeposit.STATUS_PENDING:
                continue
            deposit.status = WalletDeposit.STATUS_REJECTED
            deposit.reviewed_at = timezone.now()
            deposit.save(update_fields=["status", "reviewed_at"])
            rejected += 1
        if rejected:
            self.message_user(request, f"{rejected} تراکنش رد شد.", level=messages.SUCCESS)

    def has_add_permission(self, request):
        return False


@admin.register(WalletWithdraw)
class WalletWithdrawAdmin(admin.ModelAdmin):
    list_display = ("ref_code", "user", "amount", "status", "card_number", "created_at", "reviewed_at")
    list_filter = ("status",)
    search_fields = ("ref_code", "user__mobile", "card_number")
    ordering = ("-created_at",)
    readonly_fields = ("ref_code", "user", "amount", "card_number", "user_note", "created_at", "reviewed_at", "balance_held")

    def has_add_permission(self, request):
        return False
