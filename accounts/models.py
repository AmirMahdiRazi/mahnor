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
                message="شماره تماس باید با 09 شروع شود و 11 رقم باشد.",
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
    birth_date = models.DateField(
        null=True,
        blank=True,
        verbose_name="تاریخ تولد",
        help_text="تاریخ میلادی ذخیره‌شده از ورودی شمسی",
    )

    USERNAME_FIELD = "mobile"
    REQUIRED_FIELDS = []
    objects = UserManager()


class Wallet(models.Model):
    """کیف پول کاربر — موجودی نقدی، طلای آب‌شده و سوت."""

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="wallet", verbose_name="کاربر"
    )
    balance = models.DecimalField(
        max_digits=14,
        decimal_places=0,
        default=0,
        verbose_name="موجودی نقدی (ریال)",
        help_text="پول شارژشده که هنوز خرج نشده",
    )
    melted_gold = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=0,
        verbose_name="طلای آب‌شده (گرم)",
        help_text="میزان طلای آب‌شده خریداری‌شده",
    )
    gold_sot = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=0,
        verbose_name="سوت طلا",
        help_text="سوت طلایی که کاربر دارد",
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
        help_text="حداقل ۵٬۰۰۰٬۰۰۰ ریال",
    )
    ref_code = models.CharField(max_length=5, unique=True, verbose_name="کد پیگیری سامانه")
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_AWAITING,
        verbose_name="وضعیت",
        db_index=True,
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
    """درخواست برداشت نقدی — انتقال کارت‌به‌کارت توسط ادمین."""

    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"

    STATUS_CHOICES = [
        (STATUS_PENDING, "در انتظار بررسی"),
        (STATUS_APPROVED, "تأیید و پرداخت‌شده"),
        (STATUS_REJECTED, "رد شده"),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="wallet_withdrawals",
        verbose_name="کاربر",
    )
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=0,
        validators=[MinValueValidator(1)],
        verbose_name="مبلغ (ریال)",
        help_text="فقط از موجودی نقدی",
    )
    ref_code = models.CharField(max_length=5, unique=True, verbose_name="کد پیگیری سامانه")
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        verbose_name="وضعیت",
        db_index=True,
    )
    card_number = models.CharField(max_length=19, verbose_name="شماره کارت مقصد کاربر")
    user_note = models.TextField(blank=True, verbose_name="توضیح کاربر")
    admin_note = models.TextField(blank=True, verbose_name="پیام ادمین برای کاربر")
    balance_held = models.BooleanField(
        default=True,
        verbose_name="مبلغ از موجودی رزرو شده",
        help_text="با ثبت درخواست از موجودی کم می‌شود؛ در صورت رد برمی‌گردد",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="زمان ثبت")
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name="زمان بررسی ادمین")

    class Meta:
        verbose_name = "برداشت کیف پول"
        verbose_name_plural = "برداشت‌های کیف پول"
        ordering = ["-created_at"]

    def __str__(self):
        return f"برداشت {self.ref_code} — {self.amount:,.0f} ریال ({self.get_status_display()})"
