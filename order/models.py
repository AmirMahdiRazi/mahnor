from datetime import timedelta
from decimal import Decimal
import secrets

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Cart(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cart",
        verbose_name="کاربر",
    )
    created_at = models.DateTimeField("تاریخ ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("آخرین تغییر", auto_now=True)

    class Meta:
        verbose_name = "سبد خرید"
        verbose_name_plural = "سبدهای خرید"

    def __str__(self):
        return f"سبد {self.user}"

    @property
    def total_price(self):
        total = 0
        for item in self.items.select_related("product"):
            price = item.current_price
            if price is None:
                return None
            total += price
        return total

    @property
    def items_count(self):
        return self.items.count()

    @property
    def total_weight(self):
        total = Decimal("0")
        for item in self.items.select_related("product"):
            w = item.product.weight
            if not isinstance(w, Decimal):
                w = Decimal(str(w))
            total += w * item.quantity
        return total

    @property
    def total_wage(self):
        return sum(int(item.product.wage) * item.quantity for item in self.items.select_related("product"))

    @property
    def total_gold_value(self):
        if self.total_price is None:
            return None
        return max(0, int(self.total_price) - int(self.total_wage))


class CartItem(models.Model):
    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="سبد",
    )
    product = models.ForeignKey(
        "products.Product",
        on_delete=models.CASCADE,
        related_name="cart_items",
        verbose_name="محصول",
    )
    quantity = models.PositiveIntegerField("تعداد", default=1)
    added_at = models.DateTimeField("زمان افزودن", auto_now_add=True)

    class Meta:
        verbose_name = "آیتم سبد"
        verbose_name_plural = "آیتم‌های سبد"
        unique_together = [("cart", "product")]

    def __str__(self):
        return f"{self.product} × {self.quantity}"

    @property
    def current_price(self):
        unit = self.product.price
        if unit is None:
            return None
        return unit * self.quantity


TRACKING_CODE_LENGTH = 3
TRACKING_CODE_MAX_LENGTH = 10


def generate_unique_tracking_code(length: int = TRACKING_CODE_LENGTH) -> str:
    if length < 1 or length > TRACKING_CODE_MAX_LENGTH:
        raise ValueError("طول کد پیگیری نامعتبر است.")
    modulus = 10 ** length
    for _ in range(200):
        code = f"{secrets.randbelow(modulus):0{length}d}"
        if not Order.objects.filter(tracking_code=code).exists():
            return code
    raise RuntimeError("نتوانستیم کد پیگیری یکتا بسازیم.")


def generate_unique_pickup_code():
    for _ in range(80):
        code = f"{secrets.randbelow(1_000_000):06d}"
        if not Order.objects.filter(pickup_code=code).exists():
            return code
    raise RuntimeError("نتوانستیم کد تحویل یکتا بسازیم.")


class Order(models.Model):
    STATUS_PENDING = "pending"
    STATUS_CONFIRMED = "confirmed"
    STATUS_DELIVERED = "delivered"
    STATUS_CANCELLED = "cancelled"

    STATUS_CHOICES = [
        (STATUS_PENDING, "در انتظار"),
        (STATUS_CONFIRMED, "تأیید شده"),
        (STATUS_DELIVERED, "تحویل‌داده‌شده"),
        (STATUS_CANCELLED, "لغو شده"),
    ]

    MAX_PICKUP_ATTEMPTS = 5
    PICKUP_LOCK_MINUTES = 15

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
        verbose_name="کاربر",
    )
    status = models.CharField(
        "وضعیت",
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
    )
    total_amount = models.PositiveIntegerField(
        "مبلغ کل (ریال)",
        help_text="قیمت قفل‌شده در لحظه ثبت سفارش (ریال)",
    )
    note = models.TextField("توضیحات کاربر", blank=True)

    tracking_code = models.CharField(
        "کد پیگیری",
        max_length=TRACKING_CODE_MAX_LENGTH,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        help_text=f"فعلاً {TRACKING_CODE_LENGTH} رقم؛ فیلد تا {TRACKING_CODE_MAX_LENGTH} رقم جا دارد.",
    )

    pickup_code = models.CharField(
        "کد تحویل",
        max_length=6,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        help_text="کد ۶ رقمی یکتا برای تحویل حضوری",
    )
    pickup_code_attempts = models.PositiveSmallIntegerField(
        "تلاش‌های ناموفق کد",
        default=0,
    )
    pickup_code_locked_until = models.DateTimeField(
        "قفل ورود کد تا",
        null=True,
        blank=True,
    )

    delivered_at = models.DateTimeField("زمان تحویل", null=True, blank=True)
    delivered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="delivered_orders",
        verbose_name="تحویل‌دهنده",
    )

    created_at = models.DateTimeField("تاریخ ثبت", auto_now_add=True)
    updated_at = models.DateTimeField("آخرین تغییر", auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "سفارش"
        verbose_name_plural = "سفارش‌ها"

    def __str__(self):
        return f"سفارش #{self.pk} - {self.user} - {self.get_status_display()}"

    @property
    def user_order_number(self):
        if not self.pk:
            return None
        return (
            Order.objects.filter(user_id=self.user_id)
            .filter(
                Q(created_at__lt=self.created_at)
                | Q(created_at=self.created_at, pk__lte=self.pk)
            )
            .count()
        )

    @property
    def can_cancel(self):
        return self.status == self.STATUS_PENDING

    @property
    def is_pickup_locked(self):
        if self.pickup_code_locked_until and self.pickup_code_locked_until > timezone.now():
            return True
        return False

    @property
    def total_weight(self):
        total = Decimal("0")
        for item in self.items.all():
            w = item.weight if isinstance(item.weight, Decimal) else Decimal(str(item.weight))
            total += w * item.quantity
        return total

    @property
    def total_wage(self):
        return sum(int(item.wage) * item.quantity for item in self.items.all())

    @property
    def total_gold_value(self):
        return max(0, int(self.total_amount) - int(self.total_wage))

    def ensure_tracking_code(self, save=True):
        if self.tracking_code:
            return self.tracking_code
        self.tracking_code = generate_unique_tracking_code()
        if save and self.pk:
            self.save(update_fields=["tracking_code", "updated_at"])
        return self.tracking_code

    def mark_confirmed(self, save=True):
        self.status = self.STATUS_CONFIRMED
        if not self.pickup_code:
            self.pickup_code = generate_unique_pickup_code()
        self.pickup_code_attempts = 0
        self.pickup_code_locked_until = None
        if save:
            self.save(
                update_fields=[
                    "status",
                    "pickup_code",
                    "pickup_code_attempts",
                    "pickup_code_locked_until",
                    "updated_at",
                ]
            )
        return self.pickup_code

    def verify_pickup_code(self, code: str) -> tuple[bool, str]:
        if self.status != self.STATUS_CONFIRMED:
            return False, "این سفارش در وضعیت تحویل حضوری نیست."

        if self.is_pickup_locked:
            return False, "ورود کد موقتاً قفل شده است. کمی بعد دوباره تلاش کنید."

        entered = (code or "").strip()
        if not entered.isdigit() or len(entered) != 6:
            return False, "کد تحویل باید ۶ رقم باشد."

        if entered == self.pickup_code:
            self.pickup_code_attempts = 0
            self.pickup_code_locked_until = None
            self.save(update_fields=["pickup_code_attempts", "pickup_code_locked_until", "updated_at"])
            return True, "کد صحیح است."

        self.pickup_code_attempts += 1
        if self.pickup_code_attempts >= self.MAX_PICKUP_ATTEMPTS:
            self.pickup_code_locked_until = timezone.now() + timedelta(
                minutes=self.PICKUP_LOCK_MINUTES
            )
            self.pickup_code_attempts = 0
            self.save(
                update_fields=["pickup_code_attempts", "pickup_code_locked_until", "updated_at"]
            )
            return False, f"کد نادرست بود. ورود کد برای {self.PICKUP_LOCK_MINUTES} دقیقه قفل شد."

        remaining = self.MAX_PICKUP_ATTEMPTS - self.pickup_code_attempts
        self.save(update_fields=["pickup_code_attempts", "updated_at"])
        return False, f"کد نادرست است. {remaining} تلاش باقی مانده."

    def mark_delivered(self, staff_user, save=True):
        if self.status != self.STATUS_CONFIRMED:
            raise ValueError("فقط سفارش تأییدشده قابل تحویل است.")
        self.status = self.STATUS_DELIVERED
        self.delivered_at = timezone.now()
        self.delivered_by = staff_user
        if save:
            self.save(
                update_fields=["status", "delivered_at", "delivered_by", "updated_at"]
            )


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="سفارش",
    )
    product = models.ForeignKey(
        "products.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_items",
        verbose_name="محصول",
    )
    product_code = models.CharField("کد محصول", max_length=64)
    product_name = models.CharField("نام محصول", max_length=155)
    weight = models.DecimalField("وزن (گرم)", max_digits=8, decimal_places=3)
    karat = models.PositiveSmallIntegerField("عیار")
    wage = models.PositiveIntegerField("اجرت (ریال)")
    gold_price_per_gram = models.PositiveIntegerField(
        "قیمت هر گرم طلا در لحظه سفارش (ریال)",
        help_text="قیمت طلای ۱۸ عیار در زمان ثبت سفارش به ریال",
    )
    unit_price = models.PositiveIntegerField("قیمت واحد (ریال)")
    quantity = models.PositiveIntegerField("تعداد", default=1)
    total_price = models.PositiveIntegerField("قیمت کل آیتم (ریال)")

    class Meta:
        verbose_name = "آیتم سفارش"
        verbose_name_plural = "آیتم‌های سفارش"

    def __str__(self):
        return f"{self.product_name} ({self.product_code})"


class OrderStatusLog(models.Model):
    """تاریخچه تغییر وضعیت سفارش برای پیگیری و حسابرسی."""

    SOURCE_CREATED = "created"
    SOURCE_CONFIRMED = "confirmed"
    SOURCE_CANCELLED_USER = "cancelled_by_user"
    SOURCE_CANCELLED_STAFF = "cancelled_by_staff"
    SOURCE_DELIVERED = "delivered"
    SOURCE_OTHER = "other"

    SOURCE_CHOICES = [
        (SOURCE_CREATED, "ثبت سفارش"),
        (SOURCE_CONFIRMED, "تأیید سفارش"),
        (SOURCE_CANCELLED_USER, "لغو توسط مشتری"),
        (SOURCE_CANCELLED_STAFF, "لغو توسط پرسنل"),
        (SOURCE_DELIVERED, "تحویل"),
        (SOURCE_OTHER, "سایر"),
    ]

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="status_logs",
        verbose_name="سفارش",
    )
    from_status = models.CharField(
        "وضعیت قبلی",
        max_length=20,
        choices=Order.STATUS_CHOICES,
        blank=True,
        default="",
    )
    to_status = models.CharField(
        "وضعیت جدید",
        max_length=20,
        choices=Order.STATUS_CHOICES,
    )
    source = models.CharField(
        "منبع تغییر",
        max_length=32,
        choices=SOURCE_CHOICES,
        default=SOURCE_OTHER,
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_status_actions",
        verbose_name="عامل",
    )
    note = models.CharField("توضیح", max_length=255, blank=True)
    created_at = models.DateTimeField("زمان", auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "لاگ وضعیت سفارش"
        verbose_name_plural = "لاگ‌های وضعیت سفارش"

    def __str__(self):
        return (
            f"#{self.order_id} "
            f"{self.from_status or '—'} → {self.to_status} "
            f"({self.get_source_display()})"
        )

    def get_from_status_display_safe(self):
        if not self.from_status:
            return "—"
        return dict(Order.STATUS_CHOICES).get(self.from_status, self.from_status)
