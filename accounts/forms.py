from django import forms
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from django.contrib.auth import authenticate
from django.core.validators import FileExtensionValidator

from .jalali import current_jalali_date_time, parse_jalali_date_time
from .models import User


class CustomUserCreationForm(UserCreationForm):

    class Meta:
        model = User
        fields = ("mobile",)


class CustomUserChangeForm(UserChangeForm):

    class Meta:
        model = User
        fields = "__all__"


class RegisterForm(UserCreationForm):

    first_name = forms.CharField(
        label="نام",
        max_length=150
    )

    last_name = forms.CharField(
        label="نام خانوادگی",
        max_length=150
    )

    class Meta:
        model = User
        fields = (
            "mobile",
            "first_name",
            "last_name",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["mobile"].label = "شماره موبایل"
        self.fields["password1"].label = "رمز عبور"
        self.fields["password2"].label = "تکرار رمز عبور"


class MobileLoginForm(forms.Form):
    mobile = forms.CharField(
        label="شماره موبایل",
        max_length=11,
    )

    password = forms.CharField(
        label="رمز عبور",
        widget=forms.PasswordInput,
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()

        mobile = cleaned_data.get("mobile")
        password = cleaned_data.get("password")

        if mobile and password:
            self.user = authenticate(
                self.request,
                mobile=mobile,
                password=password,
            )

            if self.user is None:
                raise forms.ValidationError(
                    "شماره موبایل یا رمز عبور اشتباه است."
                )

            if not self.user.is_active:
                raise forms.ValidationError(
                    "حساب کاربری شما غیرفعال است."
                )

        return cleaned_data


class DepositAmountForm(forms.Form):
    """مرحله ۱: مبلغ واریز با جداکننده هزارگان (حداقل ۵۰۰٬۰۰۰ تومان)."""

    amount = forms.CharField(
        label="مبلغ واریز (تومان)",
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "placeholder": "مثلاً 500,000",
                "inputmode": "numeric",
                "autocomplete": "off",
                "dir": "ltr",
                "class": "amount-input",
                "id": "id_amount",
            }
        ),
        error_messages={
            "required": "مبلغ را وارد کنید.",
        },
    )

    def clean_amount(self):
        raw = self.cleaned_data["amount"]
        digits = (
            str(raw)
            .replace(",", "")
            .replace("٬", "")
            .replace("،", "")
            .replace(" ", "")
            .strip()
        )
        if not digits.isdigit():
            raise forms.ValidationError("مبلغ معتبر وارد کنید.")
        amount = int(digits)
        if amount < 500_000:
            raise forms.ValidationError("حداقل مبلغ واریز ۵۰۰٬۰۰۰ تومان است.")
        return amount


class DepositProofForm(forms.Form):
    """مرحله ۲: اطلاعات بعد از واریز — تاریخ شمسی + ساعت."""

    paid_date = forms.CharField(
        label="تاریخ واریز (شمسی)",
        max_length=12,
        widget=forms.TextInput(
            attrs={
                "placeholder": "1403/09/08",
                "dir": "ltr",
                "autocomplete": "off",
                "inputmode": "numeric",
            }
        ),
        error_messages={"required": "تاریخ واریز را وارد کنید."},
        help_text="به‌صورت پیش‌فرض زمان حال — در صورت نیاز تغییر دهید",
    )
    paid_time = forms.CharField(
        label="ساعت واریز",
        max_length=8,
        widget=forms.TextInput(
            attrs={
                "placeholder": "14:30",
                "dir": "ltr",
                "autocomplete": "off",
                "inputmode": "numeric",
            }
        ),
        error_messages={"required": "ساعت واریز را وارد کنید."},
        help_text="به‌صورت پیش‌فرض زمان حال — در صورت نیاز تغییر دهید",
    )

    bank_tracking = forms.CharField(
        label="شماره پیگیری بانکی",
        max_length=64,
        widget=forms.TextInput(
            attrs={"placeholder": "شماره پیگیری رسید بانکی", "autocomplete": "off"}
        ),
        error_messages={"required": "شماره پیگیری بانکی را وارد کنید."},
    )
    receipt_image = forms.ImageField(
        label="عکس رسید پرداخت",
        validators=[
            FileExtensionValidator(
                allowed_extensions=["jpg", "jpeg", "png", "webp"],
                message="فرمت مجاز: jpg، png یا webp",
            )
        ],
        widget=forms.ClearableFileInput(
            attrs={
                "accept": "image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp",
            }
        ),
        error_messages={
            "required": "عکس رسید پرداخت را بارگذاری کنید.",
            "invalid": "فایل تصویر معتبر نیست.",
            "invalid_image": "فایل انتخاب‌شده یک تصویر معتبر نیست.",
        },
    )
    user_note = forms.CharField(
        label="توضیحات (اختیاری)",
        required=False,
        max_length=500,
        widget=forms.Textarea(
            attrs={"rows": 2, "placeholder": "در صورت نیاز توضیح بنویسید (اختیاری)"}
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound:
            j_date, j_time = current_jalali_date_time()
            self.fields["paid_date"].initial = j_date
            self.fields["paid_time"].initial = j_time

    def clean(self):
        cleaned = super().clean()
        date_str = cleaned.get("paid_date")
        time_str = cleaned.get("paid_time")
        if date_str and time_str:
            try:
                cleaned["paid_at"] = parse_jalali_date_time(date_str, time_str)
            except ValueError as exc:
                raise forms.ValidationError(str(exc)) from exc
            except Exception:
                raise forms.ValidationError(
                    "تاریخ یا ساعت معتبر نیست. فرمت تاریخ: 1403/09/08 و ساعت: 14:30"
                )
        return cleaned

    def clean_user_note(self):
        note = self.cleaned_data.get("user_note") or ""
        return note.strip()

    def clean_receipt_image(self):
        image = self.cleaned_data.get("receipt_image")
        if image and image.size > 5 * 1024 * 1024:
            raise forms.ValidationError("حجم عکس نباید بیشتر از ۵ مگابایت باشد.")
        return image
