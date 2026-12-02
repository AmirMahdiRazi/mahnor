from decimal import Decimal

from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import RegexValidator, MinValueValidator
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
import random


class UserManager(BaseUserManager):

    def create_user(self, mobile, password=None, **extra_fields):
        if not mobile:
            raise ValueError("Mobile is required")
        if not password:
            raise ValueError("Password must have value")
        user = self.model(mobile=mobile, **extra_fields)
        validate_password(password, user)
        user.set_password(password)
        user.full_clean()
        user.save(using=self._db)
        return user

    def create_superuser(self, mobile, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True")
        return self.create_user(mobile=mobile, password=password, **extra_fields)


class User(AbstractUser):
    username = None
    mobile = models.CharField(
        max_length=11,
        unique=True,
        validators=[
            RegexValidator(
                regex=r"^09\d{9}$",
                message="شماره موبایل باید با 09 شروع شود و ۱۱ رقم باشد.",
            )
        ],
    )
    national_id = models.CharField(
        max_length=10,
        unique=True,
        null=True,
        blank=True,
        verbose_name="کد ملی",
        help_text="۱۰ رقم کد ملی",
    )
    birth_date = models.CharField(
        max_length=10,
        null=True,
        blank=True,
        verbose_name="تاریخ تولد (شمسی)",
        help_text="فرمت YYYY/MM/DD شمسی",
    )

    account_locked = models.BooleanField(
        default=False, db_index=True, verbose_name="حساب قفل است"
    )
    lock_message_user = models.TextField(
        blank=True,
        verbose_name="پیام قفل برای کاربر",
        help_text="متنی که کاربر عادی هنگام ورود/استفاده می‌بیند",
    )
    lock_message_owner = models.TextField(
        blank=True,
        verbose_name="توضیح قفل برای صاحب گالری",
        help_text="علت و اقدام پیشنهادی برای صاحب گالری",
    )
    locked_at = models.DateTimeField(null=True, blank=True, verbose_name="زمان قفل")
    locked_by = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users_locked",
        verbose_name="قفل‌کننده",
    )

    USERNAME_FIELD = "mobile"
    REQUIRED_FIELDS = []
    objects = UserManager()

    def is_gallery_owner(self) -> bool:
        return bool(self.is_staff and self.is_superuser and self.is_active)

    def is_panel_admin(self) -> bool:
        return bool(self.is_staff and not self.is_superuser and self.is_active)

    def display_name(self) -> str:
        full = f"{(self.first_name or '').strip()} {(self.last_name or '').strip()}".strip()
        return full or self.mobile


class Wallet(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="wallet", verbose_name="کاربر"
    )
    balance = models.DecimalField(
        max_digits=14, decimal_places=0, default=0, verbose_name="موجودی نقدی (ریال)"
    )
    melted_gold = models.DecimalField(
        max_digits=12, decimal_places=3, default=0, verbose_name="طلای آب‌شده (گرم)"
    )
    gold_sot = models.DecimalField(
        max_digits=12, decimal_places=3, default=0, verbose_name="سوت طلا"
    )
    updated_at = models.DateTimeField(auto_now=True, verbose_name="آخرین به‌روزرسانی")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ایجاد")

    class Meta:
        verbose_name = "کیف پول"
        verbose_name_plural = "کیف پول‌ها"

    def __str__(self):
        return f"کیف پول {self.user.mobile} — {self.balance:,} ریال"

    @property
    def has_assets(self):
        return self.balance > 0 or self.melted_gold > 0 or self.gold_sot > 0


def generate_deposit_ref_code():
    for _ in range(40):
        code = f"{random.randint(10000, 99999)}"
        if not WalletDeposit.objects.filter(ref_code=code).exists():
            return code
    return f"{random.randint(10000, 99999)}"


class WalletDeposit(models.Model):
    STATUS_AWAITING = "awaiting"
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_EXPIRED = "expired"

    STATUS_CHOICES = [
        (STATUS_AWAITING, "در انتظار پرداخت"),
        (STATUS_PENDING, "در انتظار تأیید"),
        (STATUS_APPROVED, "تأیید شده"),
        (STATUS_REJECTED, "رد شده"),
        (STATUS_EXPIRED, "منقضی شده"),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="wallet_deposits", verbose_name="کاربر"
    )
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=0,
        validators=[MinValueValidator(5_000_000)],
        verbose_name="مبلغ (ریال)",
    )
    ref_code = models.CharField(max_length=5, unique=True, verbose_name="کد پیگیری سامانه")
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_AWAITING, verbose_name="وضعیت", db_index=True
    )
    card_number = models.CharField(max_length=19, verbose_name="شماره کارت نمایش‌داده‌شده")
    expires_at = models.DateTimeField(verbose_name="مهلت پرداخت")
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name="تاریخ و ساعت واریز")
    bank_tracking = models.CharField(max_length=64, blank=True, verbose_name="شماره پیگیری بانکی")
    receipt_image = models.ImageField(
        upload_to="wallet/deposits/%Y/%m/", blank=True, null=True, verbose_name="عکس رسید"
    )
    user_note = models.TextField(blank=True, verbose_name="توضیح کاربر")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="زمان ایجاد")
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name="زمان ارسال رسید")
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name="زمان بررسی ادمین")
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_deposits",
        verbose_name="بررسی‌کننده",
    )
    admin_note = models.TextField(blank=True, verbose_name="یادداشت ادمین")

    class Meta:
        verbose_name = "واریز کیف پول"
        verbose_name_plural = "واریزهای کیف پول"
        ordering = ["-created_at"]

    def __str__(self):
        return f"واریز {self.ref_code} — {self.amount:,.0f} ریال ({self.get_status_display()})"

    @property
    def is_expired(self):
        if self.status != self.STATUS_AWAITING:
            return self.status == self.STATUS_EXPIRED
        return timezone.now() >= self.expires_at

    def mark_expired_if_needed(self):
        if self.status == self.STATUS_AWAITING and timezone.now() >= self.expires_at:
            self.status = self.STATUS_EXPIRED
            self.save(update_fields=["status"])
            return True
        return False

    @property
    def seconds_remaining(self):
        if self.status != self.STATUS_AWAITING:
            return 0
        delta = (self.expires_at - timezone.now()).total_seconds()
        return max(0, int(delta))


def generate_withdraw_ref_code():
    for _ in range(40):
        code = f"{random.randint(10000, 99999)}"
        if not WalletWithdraw.objects.filter(ref_code=code).exists():
            return code
    return f"{random.randint(10000, 99999)}"


class WalletWithdraw(models.Model):
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"

    STATUS_CHOICES = [
        (STATUS_PENDING, "در انتظار بررسی"),
        (STATUS_APPROVED, "تأیید و پرداخت‌شده"),
        (STATUS_REJECTED, "رد شده"),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="wallet_withdrawals", verbose_name="کاربر"
    )
    amount = models.DecimalField(
        max_digits=14, decimal_places=0, validators=[MinValueValidator(1)], verbose_name="مبلغ (ریال)"
    )
    ref_code = models.CharField(max_length=5, unique=True, verbose_name="کد پیگیری سامانه")
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, verbose_name="وضعیت", db_index=True
    )
    card_number = models.CharField(max_length=19, verbose_name="شماره کارت مقصد کاربر")
    user_note = models.TextField(blank=True, verbose_name="توضیح کاربر")
    admin_note = models.TextField(blank=True, verbose_name="پیام ادمین برای کاربر")
    balance_held = models.BooleanField(default=True, verbose_name="مبلغ از موجودی رزرو شده")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="زمان ثبت")
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name="زمان بررسی ادمین")
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_withdrawals",
        verbose_name="بررسی‌کننده",
    )

    class Meta:
        verbose_name = "برداشت کیف پول"
        verbose_name_plural = "برداشت‌های کیف پول"
        ordering = ["-created_at"]

    def __str__(self):
        return f"برداشت {self.ref_code} — {self.amount:,.0f} ریال ({self.get_status_display()})"


class SiteSettings(models.Model):
    """تنظیمات سراسری (تک‌ردیف)."""

    convert_fee_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("3.00"),
        validators=[MinValueValidator(0)],
        verbose_name="کارمزد تبدیل نقد→طلا (%)",
    )
    convert_min_rial = models.PositiveIntegerField(
        default=2_000_000,
        verbose_name="حداقل مبلغ تبدیل نقد→طلا (ریال)",
    )
    gold_to_cash_fee_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("5.00"),
        validators=[MinValueValidator(0)],
        verbose_name="کارمزد تبدیل طلا→نقد (%)",
    )
    gold_to_cash_min_rial = models.PositiveIntegerField(
        default=2_000_000,
        verbose_name="حداقل ارزش تبدیل طلا→نقد (ریال)",
    )
    gallery_phone = models.CharField(
        max_length=32,
        blank=True,
        default="021-00000000",
        verbose_name="شماره تماس گالری",
    )
    gallery_address = models.TextField(
        blank=True,
        default="",
        verbose_name="آدرس گالری",
    )
    about_us = models.TextField(
        blank=True,
        default="",
        verbose_name="متن درباره ما / تماس با ما",
    )
    gallery_image = models.ImageField(
        upload_to="gallery/info/%Y/%m/",
        blank=True,
        null=True,
        verbose_name="تصویر گالری (صفحه تماس)",
    )
    updated_at = models.DateTimeField(auto_now=True, verbose_name="آخرین تغییر")

    class Meta:
        verbose_name = "تنظیمات سایت"
        verbose_name_plural = "تنظیمات سایت"

    def __str__(self):
        return "تنظیمات سایت"


def generate_convert_ref_code():
    for _ in range(40):
        code = f"{random.randint(10000, 99999)}"
        if not WalletConvert.objects.filter(ref_code=code).exists():
            return code
    return f"{random.randint(10000, 99999)}"


class WalletConvert(models.Model):
    """تبدیل نقد به طلای آب‌شده با رزرو و تأیید ادمین."""

    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"

    STATUS_CHOICES = [
        (STATUS_PENDING, "در انتظار بررسی"),
        (STATUS_APPROVED, "تأیید شده"),
        (STATUS_REJECTED, "رد شده"),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="wallet_converts",
        verbose_name="کاربر",
    )
    ref_code = models.CharField(max_length=5, unique=True, verbose_name="کد پیگیری")
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        verbose_name="وضعیت",
        db_index=True,
    )
    amount_rial = models.DecimalField(
        max_digits=14,
        decimal_places=0,
        validators=[MinValueValidator(1)],
        verbose_name="مبلغ درخواستی (ریال)",
    )
    fee_percent = models.DecimalField(
        max_digits=5, decimal_places=2, verbose_name="درصد کارمزد در لحظه ثبت"
    )
    fee_rial = models.DecimalField(
        max_digits=14, decimal_places=0, verbose_name="مبلغ کارمزد (ریال)"
    )
    net_rial = models.DecimalField(
        max_digits=14, decimal_places=0, verbose_name="مبلغ خالص پس از کارمزد (ریال)"
    )
    gold_price_per_gram = models.PositiveIntegerField(
        verbose_name="نرخ هر گرم طلای آب‌شده در لحظه ثبت"
    )
    gold_grams = models.DecimalField(
        max_digits=12, decimal_places=3, verbose_name="گرم طلای آب‌شده"
    )
    user_note = models.TextField(blank=True, verbose_name="توضیح کاربر")
    admin_note = models.TextField(blank=True, verbose_name="پیام ادمین برای کاربر")
    balance_held = models.BooleanField(default=True, verbose_name="مبلغ از موجودی رزرو شده")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="زمان ثبت")
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name="زمان بررسی ادمین")
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_converts",
        verbose_name="بررسی‌کننده",
    )

    class Meta:
        verbose_name = "تبدیل نقد به طلا"
        verbose_name_plural = "تبدیل‌های نقد به طلا"
        ordering = ["-created_at"]

    def __str__(self):
        return f"تبدیل {self.ref_code} — {self.amount_rial:,.0f} ریال ({self.get_status_display()})"


def generate_gold_to_cash_ref_code():
    for _ in range(40):
        code = f"{random.randint(10000, 99999)}"
        if not WalletGoldToCash.objects.filter(ref_code=code).exists():
            return code
    return f"{random.randint(10000, 99999)}"


class WalletGoldToCash(models.Model):
    """تبدیل طلای آب‌شده به نقد با رزرو گرم و تأیید ادمین."""

    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"

    STATUS_CHOICES = [
        (STATUS_PENDING, "در انتظار بررسی"),
        (STATUS_APPROVED, "تأیید شده"),
        (STATUS_REJECTED, "رد شده"),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="wallet_gold_to_cash",
        verbose_name="کاربر",
    )
    ref_code = models.CharField(max_length=5, unique=True, verbose_name="کد پیگیری")
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        verbose_name="وضعیت",
        db_index=True,
    )
    gold_grams = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
        verbose_name="گرم طلای آب‌شده",
    )
    gold_price_per_gram = models.PositiveIntegerField(
        verbose_name="نرخ هر گرم در لحظه ثبت",
    )
    gross_rial = models.DecimalField(
        max_digits=14,
        decimal_places=0,
        validators=[MinValueValidator(1)],
        verbose_name="ارزش ناخالص (ریال)",
    )
    fee_percent = models.DecimalField(
        max_digits=5, decimal_places=2, verbose_name="درصد کارمزد در لحظه ثبت"
    )
    fee_rial = models.DecimalField(
        max_digits=14, decimal_places=0, verbose_name="مبلغ کارمزد (ریال)"
    )
    net_rial = models.DecimalField(
        max_digits=14, decimal_places=0, verbose_name="مبلغ خالص پس از کارمزد (ریال)"
    )
    user_note = models.TextField(blank=True, verbose_name="توضیح کاربر")
    admin_note = models.TextField(blank=True, verbose_name="پیام ادمین برای کاربر")
    gold_held = models.BooleanField(default=True, verbose_name="گرم از موجودی رزرو شده")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="زمان ثبت")
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name="زمان بررسی ادمین")
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_gold_to_cash",
        verbose_name="بررسی‌کننده",
    )

    class Meta:
        verbose_name = "تبدیل طلا به نقد"
        verbose_name_plural = "تبدیل‌های طلا به نقد"
        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"طلا→نقد {self.ref_code} — {self.gold_grams} گرم "
            f"({self.get_status_display()})"
        )
