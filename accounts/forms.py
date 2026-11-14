from django import forms
from django.contrib.auth.forms import UserCreationForm, UserChangeForm


from django.contrib.auth import authenticate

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