from decimal import Decimal

from django.db import models
from django.utils.text import slugify


class Category(models.Model):
    """
    دسته‌بندی محصول: انگشتر، گردنبند، دستبند، گوشواره، سرویس کامل و ...
    بعداً از ادمین می‌توان دسته جدید اضافه کرد.
    """

    name = models.CharField("نام دسته", max_length=100)
    slug = models.SlugField(
        "اسلاگ",
        max_length=120,
        unique=True,
        help_text="برای فیلتر در فرانت، مثلاً ring یا necklace. در صورت خالی بودن از روی نام ساخته می‌شود.",
        blank=True,
    )
    sort_order = models.PositiveSmallIntegerField("ترتیب نمایش", default=0)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name = "دسته"
        verbose_name_plural = "دسته‌ها"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name, allow_unicode=True) or "category"
            slug = base
            n = 1
            while Category.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)


class Product(models.Model):
    """
    محصول گالری.
    قیمت لحظه‌ای = (وزن × قیمت هر گرم طلای ۱۸ از GoldPrice) + اجرت ثابت
    """

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
        verbose_name="دسته",
    )
    name = models.CharField("نام محصول", max_length=155)
    detail = models.CharField("توضیح کوتاه", max_length=255, blank=True)
    image = models.ImageField(
        "عکس",
        upload_to="products/",
        null=True,
        blank=True,
        help_text="اختیاری",
    )
    karat = models.PositiveSmallIntegerField("عیار", default=18)
    weight = models.DecimalField(
        "وزن (گرم)",
        max_digits=8,
        decimal_places=3,
        help_text="مثلاً 3.200",
    )
    code = models.CharField("کد محصول", max_length=64, unique=True)
    wage = models.PositiveIntegerField(
        "اجرت (تومان)",
        help_text="مبلغ ثابت اجرت به تومان",
    )
    is_active = models.BooleanField("فعال / قابل نمایش", default=True)
    created_at = models.DateTimeField("تاریخ ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("آخرین ویرایش", auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "محصول"
        verbose_name_plural = "محصولات"

    def __str__(self):
        return f"{self.name} ({self.code})"

    def _gold_price_per_gram(self):
        """
        آخرین قیمت طلای ۱۸ عیار از مدل GoldPrice.
        اگر اپ GoldPrice فرق دارد، label را عوض کنید.
        """
        from django.apps import apps

        # اگر مدل GoldPrice در اپ دیگری است، مثلاً 'gallery.GoldPrice' را اصلاح کنید
        for label in ("gallery.GoldPrice", "gold.GoldPrice", "home.GoldPrice", "core.GoldPrice"):
            try:
                app_label, model_name = label.split(".")
                GoldPrice = apps.get_model(app_label, model_name)
                latest = GoldPrice.objects.order_by("-created_at").first()
                if latest is not None:
                    return int(latest.gold_18)
            except (LookupError, AttributeError):
                continue
        return 0

    @property
    def price(self):
        """قیمت لحظه‌ای به تومان: وزن × قیمت گرم ۱۸ + اجرت."""
        per_gram = self._gold_price_per_gram()
        weight = self.weight if isinstance(self.weight, Decimal) else Decimal(str(self.weight))
        gold_part = int(weight * Decimal(per_gram))
        return gold_part + int(self.wage)

    @property
    def price_display(self):
        """قیمت با جداکننده هزارگان فارسی."""
        return f"{self.price:,}".replace(",", "٬")
