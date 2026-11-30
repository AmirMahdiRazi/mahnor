from decimal import Decimal

from django.conf import settings
from django.db import migrations, models
import django.core.validators
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0008_birth_date_jalali_char"),
    ]

    operations = [
        migrations.CreateModel(
            name="SiteSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "convert_fee_percent",
                    models.DecimalField(
                        decimal_places=2,
                        default=Decimal("3.00"),
                        max_digits=5,
                        validators=[django.core.validators.MinValueValidator(0)],
                        verbose_name="کارمزد تبدیل نقد→طلا (%)",
                    ),
                ),
                (
                    "convert_min_rial",
                    models.PositiveIntegerField(
                        default=2000000,
                        verbose_name="حداقل مبلغ تبدیل (ریال)",
                    ),
                ),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="آخرین تغییر")),
            ],
            options={
                "verbose_name": "تنظیمات سایت",
                "verbose_name_plural": "تنظیمات سایت",
            },
        ),
        migrations.CreateModel(
            name="WalletConvert",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "ref_code",
                    models.CharField(max_length=5, unique=True, verbose_name="کد پیگیری"),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "در انتظار بررسی"),
                            ("approved", "تأیید شده"),
                            ("rejected", "رد شده"),
                        ],
                        db_index=True,
                        default="pending",
                        max_length=20,
                        verbose_name="وضعیت",
                    ),
                ),
                (
                    "amount_rial",
                    models.DecimalField(
                        decimal_places=0,
                        max_digits=14,
                        validators=[django.core.validators.MinValueValidator(1)],
                        verbose_name="مبلغ درخواستی (ریال)",
                    ),
                ),
                (
                    "fee_percent",
                    models.DecimalField(
                        decimal_places=2,
                        max_digits=5,
                        verbose_name="درصد کارمزد در لحظه ثبت",
                    ),
                ),
                (
                    "fee_rial",
                    models.DecimalField(
                        decimal_places=0,
                        max_digits=14,
                        verbose_name="مبلغ کارمزد (ریال)",
                    ),
                ),
                (
                    "net_rial",
                    models.DecimalField(
                        decimal_places=0,
                        max_digits=14,
                        verbose_name="مبلغ خالص پس از کارمزد (ریال)",
                    ),
                ),
                (
                    "gold_price_per_gram",
                    models.PositiveIntegerField(
                        verbose_name="نرخ هر گرم طلای آب‌شده در لحظه ثبت",
                    ),
                ),
                (
                    "gold_grams",
                    models.DecimalField(
                        decimal_places=3,
                        max_digits=12,
                        verbose_name="گرم طلای آب‌شده",
                    ),
                ),
                (
                    "user_note",
                    models.TextField(blank=True, verbose_name="توضیح کاربر"),
                ),
                (
                    "admin_note",
                    models.TextField(blank=True, verbose_name="پیام ادمین برای کاربر"),
                ),
                (
                    "balance_held",
                    models.BooleanField(
                        default=True,
                        verbose_name="مبلغ از موجودی رزرو شده",
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(auto_now_add=True, verbose_name="زمان ثبت"),
                ),
                (
                    "reviewed_at",
                    models.DateTimeField(blank=True, null=True, verbose_name="زمان بررسی ادمین"),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="wallet_converts",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="کاربر",
                    ),
                ),
            ],
            options={
                "verbose_name": "تبدیل نقد به طلا",
                "verbose_name_plural": "تبدیل‌های نقد به طلا",
                "ordering": ["-created_at"],
            },
        ),
    ]
