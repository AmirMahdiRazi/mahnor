from decimal import Decimal

import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0010_adminactionlog"),
    ]

    operations = [
        migrations.AddField(
            model_name="sitesettings",
            name="gold_to_cash_fee_percent",
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal("5.00"),
                max_digits=5,
                validators=[django.core.validators.MinValueValidator(0)],
                verbose_name="کارمزد تبدیل طلا→نقد (%)",
            ),
        ),
        migrations.AddField(
            model_name="sitesettings",
            name="gold_to_cash_min_rial",
            field=models.PositiveIntegerField(
                default=2000000,
                verbose_name="حداقل ارزش تبدیل طلا→نقد (ریال)",
            ),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="convert_min_rial",
            field=models.PositiveIntegerField(
                default=2000000,
                verbose_name="حداقل مبلغ تبدیل نقد→طلا (ریال)",
            ),
        ),
        migrations.CreateModel(
            name="WalletGoldToCash",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ref_code", models.CharField(max_length=5, unique=True, verbose_name="کد پیگیری")),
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
                    "gold_grams",
                    models.DecimalField(
                        decimal_places=3,
                        max_digits=12,
                        validators=[django.core.validators.MinValueValidator(Decimal("0.001"))],
                        verbose_name="گرم طلای آب‌شده",
                    ),
                ),
                (
                    "gold_price_per_gram",
                    models.PositiveIntegerField(verbose_name="نرخ هر گرم در لحظه ثبت"),
                ),
                (
                    "gross_rial",
                    models.DecimalField(
                        decimal_places=0,
                        max_digits=14,
                        validators=[django.core.validators.MinValueValidator(1)],
                        verbose_name="ارزش ناخالص (ریال)",
                    ),
                ),
                (
                    "fee_percent",
                    models.DecimalField(
                        decimal_places=2, max_digits=5, verbose_name="درصد کارمزد در لحظه ثبت"
                    ),
                ),
                (
                    "fee_rial",
                    models.DecimalField(
                        decimal_places=0, max_digits=14, verbose_name="مبلغ کارمزد (ریال)"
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
                ("user_note", models.TextField(blank=True, verbose_name="توضیح کاربر")),
                ("admin_note", models.TextField(blank=True, verbose_name="پیام ادمین برای کاربر")),
                (
                    "gold_held",
                    models.BooleanField(default=True, verbose_name="گرم از موجودی رزرو شده"),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="زمان ثبت")),
                (
                    "reviewed_at",
                    models.DateTimeField(blank=True, null=True, verbose_name="زمان بررسی ادمین"),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="wallet_gold_to_cash",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="کاربر",
                    ),
                ),
            ],
            options={
                "verbose_name": "تبدیل طلا به نقد",
                "verbose_name_plural": "تبدیل‌های طلا به نقد",
                "ordering": ["-created_at"],
            },
        ),
    ]
