from decimal import Decimal

from django.db import models
from django.utils.text import slugify


class Category(models.Model):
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
    قیمت لحظه‌ای فقط از Redis (منبع زنده طلا) محاسبه می‌شود — واحد: ریال.
    عکس محصول هنگام ذخیره به WebP تبدیل می‌شود.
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
        help_text="پس از آپلود به‌صورت WebP ذخیره می‌شود",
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
        "اجرت (ریال)",
        help_text="مبلغ ثابت اجرت به ریال",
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

    def save(self, *args, **kwargs):
        # تبدیل عکس جدید به WebP قبل از ذخیره روی دیسک
        if self.image and hasattr(self.image, "file"):
            name = (getattr(self.image, "name", "") or "").lower()
            # فقط اگر هنوز webp نیست یا فایل تازه آپلود شده
            needs = not name.endswith(".webp")
            if needs or getattr(self.image, "_file", None) is not None:
                try:
                    from products.image_utils import image_file_to_webp_content

                    f = self.image
                    # فایل در حافظه / TemporaryUploadedFile
                    if hasattr(f, "open"):
                        try:
                            f.open("rb")
                        except Exception:
                            pass
                    content = image_file_to_webp_content(f, basename=self.code or "product")
                    # جایگزینی فیلد بدون ذخیرهٔ نسخهٔ اصلی
                    self.image.save(content.name, content, save=False)
                except Exception:
                    # اگر تبدیل شکست خورد، فایل اصلی حفظ می‌شود تا ثبت کالا متوقف نشود
                    pass
        super().save(*args, **kwargs)

    def _gold_price_per_gram(self):
        """قیمت هر گرم طلای ۱۸ فقط از Redis زنده (ریال)."""
        from gold.pricing import get_live_gold_18_per_gram

        return get_live_gold_18_per_gram()

    @property
    def price(self):
        """
        قیمت لحظه‌ای به ریال یا None اگر طلا نامعتبر باشد.
        """
        per_gram = self._gold_price_per_gram()
        if per_gram is None or per_gram <= 0:
            return None
        weight = self.weight if isinstance(self.weight, Decimal) else Decimal(str(self.weight))
        gold_part = int(weight * Decimal(per_gram))
        return gold_part + int(self.wage)

    @property
    def price_display(self):
        """نمایش قیمت یا «نامشخص»."""
        value = self.price
        if value is None:
            return "نامشخص"
        return f"{value:,}".replace(",", "٬")

    @property
    def price_is_available(self):
        return self.price is not None
