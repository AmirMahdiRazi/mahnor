from decimal import Decimal, InvalidOperation, ROUND_DOWN

from django import forms

from .forms import normalize_digits
from .site_settings import get_site_settings
from gold.pricing import get_live_gold_18_per_gram


class GoldToCashRequestForm(forms.Form):
    gold_grams = forms.CharField(
        label="مقدار طلای آب‌شده (گرم)",
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "placeholder": "مثلاً 1.250",
                "inputmode": "decimal",
                "autocomplete": "off",
                "dir": "ltr",
                "class": "amount-input",
                "id": "id_gold_grams",
            }
        ),
        error_messages={"required": "مقدار طلا را وارد کنید."},
    )
    user_note = forms.CharField(
        label="پیام (اختیاری)",
        required=False,
        max_length=500,
        widget=forms.Textarea(
            attrs={"rows": 2, "placeholder": "در صورت نیاز توضیح بنویسید (اختیاری)"}
        ),
    )

    def __init__(self, *args, available_grams=0, **kwargs):
        self.available_grams = Decimal(str(available_grams or 0)).quantize(
            Decimal("0.001")
        )
        super().__init__(*args, **kwargs)

    def clean_gold_grams(self):
        raw = normalize_digits(str(self.cleaned_data["gold_grams"] or "")).strip()
        raw = raw.replace(",", ".").replace("٬", ".").replace(" ", "")
        try:
            grams = Decimal(raw).quantize(Decimal("0.001"), rounding=ROUND_DOWN)
        except (InvalidOperation, ValueError):
            raise forms.ValidationError("مقدار معتبر وارد کنید (مثلاً 1.250).")

        if grams <= 0:
            raise forms.ValidationError("مقدار باید بیشتر از صفر باشد.")

        if grams > self.available_grams:
            raise forms.ValidationError(
                f"مقدار بیشتر از موجودی طلای آب‌شده شماست "
                f"(موجودی: {self.available_grams} گرم)."
            )

        rate = get_live_gold_18_per_gram()
        if not rate or int(rate) <= 0:
            raise forms.ValidationError(
                "نرخ طلا در دسترس نیست. لطفاً چند لحظه دیگر دوباره تلاش کنید."
            )

        gross = int((grams * Decimal(int(rate))).to_integral_value(rounding=ROUND_DOWN))
        min_rial = int(get_site_settings().gold_to_cash_min_rial)
        if gross < min_rial:
            raise forms.ValidationError(
                f"حداقل ارزش تبدیل {min_rial:,} ریال است "
                f"(ارزش فعلی: {gross:,} ریال)."
            )
        return grams

    def clean_user_note(self):
        return (self.cleaned_data.get("user_note") or "").strip()
