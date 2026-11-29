from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import RegexValidator
from django.contrib.auth.password_validation import validate_password


class UserManager(BaseUserManager):

    def create_user(self, mobile, password=None, **extra_fields):

        if not mobile:
            raise ValueError("Mobile is required")
        if not password:
            raise ValueError("Password must have value")
        
        user = self.model(
            mobile=mobile,
            **extra_fields
        )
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

        return self.create_user(
            mobile=mobile,
            password=password,
            **extra_fields
        )


class User(AbstractUser):

    username = None

    mobile = models.CharField(
        max_length=11,
        unique=True,
        validators=[
            RegexValidator(
                regex=r"^09\d{9}$",
                message="شماره تماس باید با 09 شروع شود و 11 رقم باشد."
            )
        ]
    )

    USERNAME_FIELD = "mobile"

    REQUIRED_FIELDS = []

    objects = UserManager()


class Wallet(models.Model):
    """کیف پول کاربر — موجودی نقدی، طلای آب‌شده و سوت."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="wallet",
        verbose_name="کاربر",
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
