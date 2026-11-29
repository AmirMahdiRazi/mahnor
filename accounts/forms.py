from django import forms
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from django.contrib.auth import authenticate
from django.core.validators import FileExtensionValidator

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
    """مرحله ۱: مبلغ واریز (حداقل ۵۰۰٬۰۰۰ تومان)."""

    amount = forms.DecimalField(
        label="مبلغ واریز (تومان)",
        min_value=500_000,
        max_digits=14,
        decimal_places=0,
        widget=forms.NumberInput(
            attrs={
                "placeholder": "مثلاً ۵۰۰۰۰۰",
                "inputmode": "numeric",
                "min": "500000",
                "step": "1000",
            }
        ),
        error_messages={
            "min_value": "حداقل مبلغ واریز ۵۰۰٬۰۰۰ تومان است.",
            "required": "مبلغ را وارد کنید.",
            "invalid": "مبلغ معتبر وارد کنید.",
        },
    )

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount < 500_000:
            raise forms.ValidationError("حداقل مبلغ واریز ۵۰۰٬۰۰۰ تومان است.")
        if amount != int(amount):
            raise forms.ValidationError("مبلغ باید عدد صحیح باشد.")
        return int(amount)


class DepositProofForm(forms.Form):
    """مرحله ۲: اطلاعات بعد از واریز کارت‌به‌کارت."""

    paid_at = forms.DateTimeField(
        label="تاریخ و ساعت واریز",
        input_formats=[
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%d %H:%M",
            "%Y/%m/%d %H:%M",
        ],
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
        error_messages={
            "required": "تاریخ و ساعت واریز را وارد کنید.",
            "invalid": "تاریخ و ساعت معتبر نیست.",
        },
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
        error_messages={"required": "عکس رسید پرداخت را بارگذاری کنید."},
    )
    user_note = forms.CharField(
        label="توضیحات (اختیاری)",
        required=False,
        max_length=500,
        widget=forms.Textarea(
            attrs={"rows": 2, "placeholder": "در صورت نیاز توضیح بنویسید"}
        ),
    )

    def clean_receipt_image(self):
        image = self.cleaned_data.get("receipt_image")
        if image and image.size > 5 * 1024 * 1024:
            raise forms.ValidationError("حجم عکس نباید بیشتر از ۵ مگابایت باشد.")
        return image
