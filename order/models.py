from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class Cart(models.Model):
    """
    سبد خرید هر کاربر (فقط کاربران لاگین‌شده).
    """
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
        """جمع کل قیمت لحظه‌ای آیتم‌های سبد."""
        return sum(item.current_price for item in self.items.select_related("product"))

    @property
    def items_count(self):
        return self.items.count()

    @property
    def total_weight(self):
        """وزن کل قطعات سبد (گرم)."""
        total = Decimal("0")
        for item in self.items.select_related("product"):
            w = item.product.weight
            if not isinstance(w, Decimal):
                w = Decimal(str(w))
            total += w * item.quantity
        return total

    @property
    def total_wage(self):
        """جمع اجرت ساخت آیتم‌های سبد."""
        return sum(int(item.product.wage) * item.quantity for item in self.items.select_related("product"))

    @property
    def total_gold_value(self):
        """ارزش طلا (قیمت کل منهای اجرت)."""
        return max(0, int(self.total_price) - int(self.total_wage))


class CartItem(models.Model):
    """
    یک آیتم داخل سبد.
    چون هر قطعه طلا معمولاً یکتاست، quantity تقریباً همیشه ۱ است.
    """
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
        unique_together = [("cart", "product")]  # هر محصول فقط یک‌بار در سبد

    def __str__(self):
        return f"{self.product} × {self.quantity}"

    @property
    def current_price(self):
        """قیمت لحظه‌ای این آیتم (بر اساس قیمت طلای فعلی)."""
        return self.product.price * self.quantity


class Order(models.Model):
    """
    سفارش ثبت‌شده.
    قیمت‌ها در لحظه ثبت سفارش قفل می‌شوند.
    """
    STATUS_PENDING = "pending"
    STATUS_CONFIRMED = "confirmed"
    STATUS_CANCELLED = "cancelled"

    STATUS_CHOICES = [
        (STATUS_PENDING, "در انتظار"),
        (STATUS_CONFIRMED, "تأیید شده"),
        (STATUS_CANCELLED, "لغو شده"),
    ]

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
        "مبلغ کل (تومان)",
        help_text="قیمت قفل‌شده در لحظه ثبت سفارش",
    )
    note = models.TextField("توضیحات کاربر", blank=True)
    created_at = models.DateTimeField("تاریخ ثبت", auto_now_add=True)
    updated_at = models.DateTimeField("آخرین تغییر", auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "سفارش"
        verbose_name_plural = "سفارش‌ها"

    def __str__(self):
        return f"سفارش #{self.pk} - {self.user} - {self.get_status_display()}"

    @property
    def can_cancel(self):
        return self.status == self.STATUS_PENDING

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


class OrderItem(models.Model):
    """
    آیتم سفارش — قیمت و مشخصات در لحظه ثبت قفل می‌شود.
    """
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
    # اسنپ‌شات اطلاعات محصول (حتی اگر محصول بعداً حذف یا تغییر کند)
    product_code = models.CharField("کد محصول", max_length=64)
    product_name = models.CharField("نام محصول", max_length=155)
    weight = models.DecimalField("وزن (گرم)", max_digits=8, decimal_places=3)
    karat = models.PositiveSmallIntegerField("عیار")
    wage = models.PositiveIntegerField("اجرت (تومان)")
    gold_price_per_gram = models.PositiveIntegerField(
        "قیمت هر گرم طلا در لحظه سفارش",
        help_text="قیمت طلای ۱۸ عیار در زمان ثبت سفارش",
    )
    unit_price = models.PositiveIntegerField("قیمت واحد (تومان)")
    quantity = models.PositiveIntegerField("تعداد", default=1)
    total_price = models.PositiveIntegerField("قیمت کل آیتم (تومان)")

    class Meta:
        verbose_name = "آیتم سفارش"
        verbose_name_plural = "آیتم‌های سفارش"

    def __str__(self):
        return f"{self.product_name} ({self.product_code})"
