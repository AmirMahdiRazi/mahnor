from django import forms

from .forms import normalize_digits
from .site_settings import get_site_settings


class ConvertRequestForm(forms.Form):
    amount = forms.CharField(
        label="مبلغ تبدیل (ریال)",
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "placeholder": "مثلاً 2,000,000",
                "inputmode": "numeric",
                "autocomplete": "off",
                "dir": "ltr",
                "class": "amount-input",
                "id": "id_amount",
            }
        ),
        error_messages={"required": "مبلغ را وارد کنید."},
    )
    user_note = forms.CharField(
        label="پیام (اختیاری)",
        required=False,
        max_length=500,
        widget=forms.Textarea(
            attrs={"rows": 2, "placeholder": "در صورت نیاز توضیح بنویسید (اختیاری)"}
        ),
    )

    def __init__(self, *args, available_balance=0, **kwargs):
        self.available_balance = int(available_balance or 0)
        super().__init__(*args, **kwargs)

    def clean_amount(self):
        raw = self.cleaned_data["amount"]
        digits = (
            normalize_digits(str(raw))
            .replace(",", "")
            .replace("٬", "")
            .replace("،", "")
            .replace(" ", "")
            .strip()
        )
        if not digits.isdigit():
            raise forms.ValidationError("مبلغ معتبر وارد کنید.")
        amount = int(digits)
        settings_obj = get_site_settings()
        min_rial = int(settings_obj.convert_min_rial)
        if amount < min_rial:
            raise forms.ValidationError(f"حداقل مبلغ تبدیل {min_rial:,} ریال است.")
        if amount > self.available_balance:
            raise forms.ValidationError(
                f"مبلغ بیشتر از موجودی نقدی شماست (موجودی: {self.available_balance:,} ریال)."
            )
        return amount

    def clean_user_note(self):
        return (self.cleaned_data.get("user_note") or "").strip()
