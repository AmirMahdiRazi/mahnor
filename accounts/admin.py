from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.db import transaction
from django.utils import timezone
from django.utils.html import format_html

from .forms import CustomUserCreationForm, CustomUserChangeForm
from .models import User, Wallet, WalletDeposit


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
    """مدیریت تراکنش‌های واریز کیف پول — تأیید / رد توسط ادمین."""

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
    search_fields = (
        "ref_code",
        "user__mobile",
        "user__first_name",
        "user__last_name",
        "bank_tracking",
    )
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    list_per_page = 25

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
        "reviewed_at",
        "receipt_preview",
    )

    fieldsets = (
        ("شناسه تراکنش", {
            "fields": ("ref_code", "status", "user", "amount"),
        }),
        ("اطلاعات پرداخت کاربر", {
            "fields": (
                "paid_at",
                "bank_tracking",
                "card_number",
                "user_note",
                "receipt_image",
                "receipt_preview",
            ),
        }),
        ("زمان‌ها", {
            "fields": ("created_at", "expires_at", "submitted_at", "reviewed_at"),
        }),
        ("بررسی ادمین", {
            "fields": ("admin_note",),
            "description": "در صورت رد، دلیل را در یادداشت بنویسید. برای تأیید/رد از اکشن‌های بالای لیست استفاده کنید.",
        }),
    )

    actions = ("approve_deposits", "reject_deposits")

    @admin.display(description="موبایل", ordering="user__mobile")
    def user_mobile(self, obj):
        return obj.user.mobile

    @admin.display(description="مبلغ (تومان)", ordering="amount")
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
        qs = super().get_queryset(request)
        return qs.select_related("user")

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
                    deposit = (
                        WalletDeposit.objects.select_for_update()
                        .get(pk=deposit.pk)
                    )
                    if deposit.status != WalletDeposit.STATUS_PENDING:
                        skipped += 1
                        continue
                    wallet, _ = Wallet.objects.select_for_update().get_or_create(
                        user=deposit.user
                    )
                    # مبلغ واریز به تومان است؛ موجودی کیف پول به ریال (×۱۰)
                    credit = int(deposit.amount) * 10
                    wallet.balance = int(wallet.balance) + credit
                    wallet.save(update_fields=["balance", "updated_at"])

                    deposit.status = WalletDeposit.STATUS_APPROVED
                    deposit.reviewed_at = timezone.now()
                    deposit.save(update_fields=["status", "reviewed_at"])
                    approved += 1
            except Exception as exc:
                self.message_user(
                    request,
                    f"خطا در تأیید {deposit.ref_code}: {exc}",
                    level=messages.ERROR,
                )
        if approved:
            self.message_user(
                request,
                f"{approved} تراکنش تأیید و به کیف پول اضافه شد.",
                level=messages.SUCCESS,
            )
        if skipped:
            self.message_user(
                request,
                f"{skipped} مورد رد شد (فقط وضعیت «در انتظار تأیید» قابل تأیید است).",
                level=messages.WARNING,
            )

    @admin.action(description="✗ رد درخواست (بدون شارژ)")
    def reject_deposits(self, request, queryset):
        rejected = 0
        skipped = 0
        for deposit in queryset:
            if deposit.status != WalletDeposit.STATUS_PENDING:
                skipped += 1
                continue
            deposit.status = WalletDeposit.STATUS_REJECTED
            deposit.reviewed_at = timezone.now()
            deposit.save(update_fields=["status", "reviewed_at"])
            rejected += 1
        if rejected:
            self.message_user(
                request,
                f"{rejected} تراکنش رد شد. موجودی کاربر تغییر نکرد.",
                level=messages.SUCCESS,
            )
        if skipped:
            self.message_user(
                request,
                f"{skipped} مورد رد نشد (فقط «در انتظار تأیید» قابل رد است).",
                level=messages.WARNING,
            )

    def has_add_permission(self, request):
        return False
