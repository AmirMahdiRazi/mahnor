from django import forms

from .models import Category, Product


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "slug", "sort_order", "is_active"]
        labels = {
            "name": "نام دسته",
            "slug": "اسلاگ",
            "sort_order": "ترتیب نمایش",
            "is_active": "فعال / قابل نمایش",
        }
        help_texts = {
            "name": "مثلاً انگشتر، گردنبند، گوشواره",
            "slug": "اختیاری — برای فیلتر فرانت (مثلاً ring). اگر خالی باشد از نام ساخته می‌شود",
            "sort_order": "عدد کوچکتر زودتر در لیست دیده می‌شود",
            "is_active": "دسته‌های غیرفعال در فرم کالا و سایت نشان داده نمی‌شوند",
        }
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "staff-input", "placeholder": "مثلاً انگشتر"}
            ),
            "slug": forms.TextInput(
                attrs={"class": "staff-input", "placeholder": "مثلاً ring — اختیاری"}
            ),
            "sort_order": forms.NumberInput(
                attrs={"class": "staff-input", "min": 0, "value": 0}
            ),
            "is_active": forms.CheckboxInput(attrs={"class": "staff-checkbox"}),
        }

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        if not name:
            raise forms.ValidationError("نام دسته الزامی است.")
        return name

    def clean_slug(self):
        slug = (self.cleaned_data.get("slug") or "").strip()
        return slug


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            "category",
            "name",
            "detail",
            "image",
            "karat",
            "weight",
            "code",
            "wage",
            "is_active",
        ]
        labels = {
            "category": "دسته",
            "name": "نام محصول",
            "detail": "توضیح کوتاه",
            "image": "عکس",
            "karat": "عیار",
            "weight": "وزن (گرم)",
            "code": "کد محصول",
            "wage": "اجرت (ریال)",
            "is_active": "فعال / قابل نمایش در سایت",
        }
        help_texts = {
            "category": "دسته نمایش در گالری",
            "detail": "اختیاری — حداکثر ۲۵۵ کاراکتر",
            "image": "JPG/PNG/… آپلود کنید؛ به‌صورت WebP فشرده ذخیره می‌شود",
            "karat": "معمولاً ۱۸",
            "weight": "مثلاً ۳.۲۰۰",
            "code": "یکتا؛ برای پیگیری و آدرس صفحه محصول",
            "wage": "مبلغ ثابت اجرت به ریال (جدا از ارزش طلا)",
            "is_active": "اگر غیرفعال باشد در فروشگاه دیده نمی‌شود",
        }
        widgets = {
            "category": forms.Select(attrs={"class": "staff-input"}),
            "name": forms.TextInput(
                attrs={"class": "staff-input", "placeholder": "مثلاً انگشتر طرح کلاسیک"}
            ),
            "detail": forms.TextInput(
                attrs={"class": "staff-input", "placeholder": "توضیح کوتاه اختیاری"}
            ),
            "image": forms.ClearableFileInput(
                attrs={"class": "staff-input", "accept": "image/jpeg,image/png,image/webp,image/*"}
            ),
            "karat": forms.NumberInput(attrs={"class": "staff-input", "min": 1, "max": 24}),
            "weight": forms.NumberInput(
                attrs={
                    "class": "staff-input",
                    "step": "0.001",
                    "min": "0.001",
                    "placeholder": "3.200",
                }
            ),
            "code": forms.TextInput(
                attrs={"class": "staff-input", "placeholder": "مثلاً R-1820"}
            ),
            "wage": forms.NumberInput(
                attrs={"class": "staff-input", "min": 0, "step": 10000, "placeholder": "5000000"}
            ),
            "is_active": forms.CheckboxInput(attrs={"class": "staff-checkbox"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(is_active=True).order_by(
            "sort_order", "name"
        )
        self.fields["category"].empty_label = "— انتخاب دسته —"

    def clean_code(self):
        code = (self.cleaned_data.get("code") or "").strip()
        if not code:
            raise forms.ValidationError("کد محصول الزامی است.")
        qs = Product.objects.filter(code__iexact=code)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("این کد محصول قبلاً ثبت شده است.")
        return code

    def clean_weight(self):
        weight = self.cleaned_data.get("weight")
        if weight is not None and weight <= 0:
            raise forms.ValidationError("وزن باید بزرگ‌تر از صفر باشد.")
        return weight
