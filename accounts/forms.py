import re

from django import forms
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from django.contrib.auth import authenticate
from django.core.validators import FileExtensionValidator

from .jalali import current_jalali_date_time, gregorian_to_jalali, parse_jalali_date_time
from .models import User
from django.utils import timezone


class CustomUserCreationForm(UserCreationForm):

    class Meta:
        model = User
        fields = ("mobile",)


class CustomUserChangeForm(UserChangeForm):

    class Meta:
        model = User
        fields = "__all__"


_DIGIT_MAP = str.maketrans(
    "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
    "01234567890123456789",
)


def normalize_digits(value: str) -> str:
    return (value or "").translate(_DIGIT_MAP)


def normalize_iran_mobile(raw: str) -> str:
    """تبدیل به فرمت استاندارد ۰۹xxxxxxxxx (۱۱ رقم)."""
    text = normalize_digits((raw or "").strip())
    # حذف فاصله، خط تیره و +
    text = re.sub(r"[\s\-()]", "", text)
    if text.startswith("+"):
        text = text[1:]
    digits = "".join(ch for ch in text if ch.isdigit())

    # 98912... → 0912...
    if digits.startswith("98") and len(digits) == 12:
        digits = "0" + digits[2:]
    # 912... (۱۰ رقم بدون صفر) → 0912...
    if len(digits) == 10 and digits.startswith("9"):
        digits = "0" + digits

    if not re.fullmatch(r"09\d{9}", digits):
        raise forms.ValidationError(
            "شماره موبایل باید ۱۱ رقم باشد و با ۰۹ شروع شود (مثال: ۰۹۱۲۳۴۵۶۷۸۹)."
        )
    return digits


def validate_iranian_national_id(raw: str) -> str:
    digits = "".join(ch for ch in normalize_digits(raw or "") if ch.isdigit())
    if len(digits) != 10:
        raise forms.ValidationError("کد ملی باید ۱۰ رقم باشد.")
    if digits == digits[0] * 10:
        raise forms.ValidationError("کد ملی معتبر نیست.")
    check = int(digits[9])
    s = sum(int(digits[i]) * (10 - i) for i in range(9)) % 11
    if not ((s < 2 and check == s) or (s >= 2 and check == 11 - s)):
        raise forms.ValidationError("کد ملی نامعتبر است.")
    return digits


def _is_jalali_leap(jy: int) -> bool:
    return (jy % 33) in (1, 5, 9, 13, 17, 22, 26, 30)


def _max_day_jalali(jy: int, jm: int) -> int:
    if 1 <= jm <= 6:
        return 31
    if 7 <= jm <= 11:
        return 30
    if jm == 12:
        return 30 if _is_jalali_leap(jy) else 29
    return 0


def _current_jalali_ymd() -> tuple[int, int, int]:
    now = timezone.localtime(timezone.now()).date()
    return gregorian_to_jalali(now)


class RegisterForm(UserCreationForm):

    first_name = forms.CharField(
        label="نام",
        max_length=150,
        error_messages={"required": "نام را وارد کنید."},
    )
    last_name = forms.CharField(
        label="نام خانوادگی",
        max_length=150,
        error_messages={"required": "نام خانوادگی را وارد کنید."},
    )
    national_id = forms.CharField(
        label="کد ملی",
        max_length=10,
        widget=forms.TextInput(
            attrs={
                "placeholder": "0012345678",
                "inputmode": "numeric",
                "autocomplete": "off",
                "dir": "ltr",
                "maxlength": "10",
                "id": "id_national_id",
            }
        ),
        error_messages={"required": "کد ملی را وارد کنید."},
    )
    birth_year = forms.CharField(
        label="سال",
        max_length=4,
        widget=forms.TextInput(
            attrs={
                "placeholder": "1370",
                "inputmode": "numeric",
                "dir": "ltr",
                "maxlength": "4",
                "id": "id_birth_year",
            }
        ),
        error_messages={"required": "سال تولد را وارد کنید."},
    )
    birth_month = forms.CharField(
        label="ماه",
        max_length=2,
        widget=forms.TextInput(
            attrs={
                "placeholder": "05",
                "inputmode": "numeric",
                "dir": "ltr",
                "maxlength": "2",
                "id": "id_birth_month",
            }
        ),
        error_messages={"required": "ماه تولد را وارد کنید."},
    )
    birth_day = forms.CharField(
        label="روز",
        max_length=2,
        widget=forms.TextInput(
            attrs={
                "placeholder": "15",
                "inputmode": "numeric",
                "dir": "ltr",
                "maxlength": "2",
                "id": "id_birth_day",
            }
        ),
        error_messages={"required": "روز تولد را وارد کنید."},
    )

    class Meta:
        model = User
        fields = ("mobile", "first_name", "last_name", "national_id")
        error_messages = {
            "mobile": {
                "required": "شماره موبایل را وارد کنید.",
                "unique": "این شماره موبایل قبلاً ثبت شده است.",
                "invalid": "شماره موبایل معتبر نیست.",
            },
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["mobile"].label = "شماره موبایل"
        self.fields["mobile"].error_messages.update(
            {
                "required": "شماره موبایل را وارد کنید.",
                "unique": "این شماره موبایل قبلاً ثبت شده است.",
                "invalid": "شماره موبایل معتبر نیست.",
            }
        )
        self.fields["password1"].label = "رمز عبور"
        self.fields["password1"].error_messages.update(
            {
                "required": "رمز عبور را وارد کنید.",
            }
        )
        self.fields["password2"].label = "تکرار رمز عبور"
        self.fields["password2"].error_messages.update(
            {
                "required": "تکرار رمز عبور را وارد کنید.",
            }
        )
        # پیام عدم تطابق دو رمز (پیش‌فرض UserCreationForm انگلیسی است)
        self.error_messages["password_mismatch"] = "دو رمز عبور یکسان نیستند."

    def clean_mobile(self):
        return normalize_iran_mobile(self.cleaned_data.get("mobile") or "")

    def clean_national_id(self):
        nid = validate_iranian_national_id(self.cleaned_data.get("national_id") or "")
        qs = User.objects.filter(national_id=nid)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("این کد ملی قبلاً ثبت شده است.")
        return nid

    def clean_password2(self):
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            raise forms.ValidationError(
                self.error_messages["password_mismatch"],
                code="password_mismatch",
            )
        return password2

    def clean(self):
        cleaned = super().clean()
        y_raw = normalize_digits(str(cleaned.get("birth_year") or "")).strip()
        m_raw = normalize_digits(str(cleaned.get("birth_month") or "")).strip()
        d_raw = normalize_digits(str(cleaned.get("birth_day") or "")).strip()

        if not (y_raw and m_raw and d_raw):
            return cleaned

        if not (y_raw.isdigit() and m_raw.isdigit() and d_raw.isdigit()):
            raise forms.ValidationError("سال، ماه و روز باید عددی باشند.")

        jy, jm, jd = int(y_raw), int(m_raw), int(d_raw)
        cy, cm, cd = _current_jalali_ymd()

        if jy < 1300:
            self.add_error("birth_year", "سال تولد خیلی قدیمی است.")
        if jy > cy:
            self.add_error("birth_year", f"سال تولد نمی‌تواند بعد از {cy} باشد.")

        if not (1 <= jm <= 12):
            self.add_error("birth_month", "ماه باید بین ۱ تا ۱۲ باشد.")

        max_d = _max_day_jalali(jy, jm) if 1 <= jm <= 12 else 31
        if not (1 <= jd <= max_d):
            self.add_error(
                "birth_day",
                f"روز این ماه باید بین ۱ تا {max_d} باشد." if max_d else "روز معتبر نیست.",
            )

        if not self.errors and (jy, jm, jd) > (cy, cm, cd):
            raise forms.ValidationError("تاریخ تولد نمی‌تواند در آینده باشد.")

        if not self.errors:
            age = cy - jy
            if (cm, cd) < (jm, jd):
                age -= 1
            if age < 18:
                raise forms.ValidationError("حداقل سن ثبت‌نام ۱۸ سال است.")

        if not self.errors:
            cleaned["birth_date"] = f"{jy:04d}/{jm:02d}/{jd:02d}"

        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.national_id = self.cleaned_data["national_id"]
        user.birth_date = self.cleaned_data["birth_date"]
        if commit:
            user.save()
        return user


class MobileLoginForm(forms.Form):
    mobile = forms.CharField(
        label="شماره موبایل",
        max_length=15,
        error_messages={"required": "شماره موبایل را وارد کنید."},
    )
    password = forms.CharField(
        label="رمز عبور",
        widget=forms.PasswordInput,
        error_messages={"required": "رمز عبور را وارد کنید."},
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    def clean_mobile(self):
        return normalize_iran_mobile(self.cleaned_data.get("mobile") or "")

    def clean(self):
        cleaned_data = super().clean()
        mobile = cleaned_data.get("mobile")
        password = cleaned_data.get("password")
        if mobile and password:
            self.user = authenticate(self.request, mobile=mobile, password=password)
            if self.user is None:
                raise forms.ValidationError("شماره موبایل یا رمز عبور اشتباه است.")
            if not self.user.is_active:
                raise forms.ValidationError("حساب کاربری شما غیرفعال است.")
        return cleaned_data


MIN_DEPOSIT_RIAL = 5_000_000
MIN_WITHDRAW_RIAL = 1

IRAN_CARD_BIN_PREFIXES = (
    "603799", "589210", "627648", "627961", "603770", "628023", "627760",
    "502908", "627353", "585983", "502229", "639347", "627884", "622106",
    "639194", "621986", "639346", "639607", "502806", "504706", "502938",
    "603769", "610433", "991975", "627412", "606256", "505785", "636214",
    "627488", "589463", "628157", "505416", "636949", "627381", "505801",
)


def luhn_checksum_valid(number: str) -> bool:
    if not number.isdigit():
        return False
    total = 0
    reverse_digits = number[::-1]
    for i, ch in enumerate(reverse_digits):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def normalize_iran_card_number(raw: str) -> str:
    text = normalize_digits((raw or "").strip())
    digits = "".join(ch for ch in text if ch.isdigit())
    if not digits:
        raise forms.ValidationError("شماره کارت را وارد کنید.")
    if len(digits) != 16:
        raise forms.ValidationError("شماره کارت باید دقیقاً ۱۶ رقم باشد.")
    if digits == digits[0] * 16:
        raise forms.ValidationError("شماره کارت معتبر نیست.")
    if not luhn_checksum_valid(digits):
        raise forms.ValidationError(
            "شماره کارت نامعتبر است (رقم کنترل درست نیست). لطفاً دوباره بررسی کنید."
        )
    return f"{digits[0:4]}-{digits[4:8]}-{digits[8:12]}-{digits[12:16]}"


class DepositAmountForm(forms.Form):
    amount = forms.CharField(
        label="مبلغ واریز (ریال)",
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "placeholder": "مثلاً 5,000,000",
                "inputmode": "numeric",
                "autocomplete": "off",
                "dir": "ltr",
                "class": "amount-input",
                "id": "id_amount",
            }
        ),
        error_messages={"required": "مبلغ را وارد کنید."},
    )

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
        if amount < MIN_DEPOSIT_RIAL:
            raise forms.ValidationError("حداقل مبلغ واریز ۵٬۰۰۰٬۰۰۰ ریال است.")
        return amount


class DepositProofForm(forms.Form):
    paid_date = forms.CharField(
        label="تاریخ واریز (شمسی)",
        max_length=12,
        widget=forms.TextInput(
            attrs={"placeholder": "1403/09/08", "dir": "ltr", "autocomplete": "off", "inputmode": "numeric"}
        ),
        error_messages={"required": "تاریخ واریز را وارد کنید."},
    )
    paid_time = forms.CharField(
        label="ساعت واریز",
        max_length=8,
        widget=forms.TextInput(
            attrs={"placeholder": "14:30", "dir": "ltr", "autocomplete": "off", "inputmode": "numeric"}
        ),
        error_messages={"required": "ساعت واریز را وارد کنید."},
    )
    bank_tracking = forms.CharField(
        label="شماره پیگیری بانکی",
        max_length=64,
        widget=forms.TextInput(attrs={"placeholder": "شماره پیگیری رسید بانکی", "autocomplete": "off"}),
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
            attrs={"accept": "image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"}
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
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "در صورت نیاز توضیح بنویسید (اختیاری)"}),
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
        return (self.cleaned_data.get("user_note") or "").strip()

    def clean_receipt_image(self):
        image = self.cleaned_data.get("receipt_image")
        if image and image.size > 5 * 1024 * 1024:
            raise forms.ValidationError("حجم عکس نباید بیشتر از ۵ مگابایت باشد.")
        return image


class WithdrawRequestForm(forms.Form):
    card_number = forms.CharField(
        label="شماره کارت مقصد",
        max_length=23,
        widget=forms.TextInput(
            attrs={
                "placeholder": "6037-9975-1234-5678",
                "inputmode": "numeric",
                "autocomplete": "off",
                "dir": "ltr",
                "id": "id_card_number",
                "maxlength": "19",
            }
        ),
        error_messages={"required": "شماره کارت را وارد کنید."},
        help_text="۱۶ رقم کارت بانکی ایرانی",
    )
    amount = forms.CharField(
        label="مبلغ برداشت (ریال)",
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "placeholder": "مثلاً 1,000,000",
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

    def clean_card_number(self):
        return normalize_iran_card_number(self.cleaned_data.get("card_number") or "")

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
        if amount < MIN_WITHDRAW_RIAL:
            raise forms.ValidationError("مبلغ برداشت باید بیشتر از صفر باشد.")
        if amount > self.available_balance:
            raise forms.ValidationError(
                f"مبلغ بیشتر از موجودی نقدی شماست (موجودی: {self.available_balance:,} ریال)."
            )
        return amount

    def clean_user_note(self):
        return (self.cleaned_data.get("user_note") or "").strip()
