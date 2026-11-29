import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_wallet_gold_fields"),
    ]

    operations = [
        migrations.CreateModel(
            name="WalletDeposit",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "amount",
                    models.DecimalField(
                        decimal_places=0,
                        help_text="حداقل ۵۰۰٬۰۰۰ تومان",
                        max_digits=14,
                        validators=[
                            django.core.validators.MinValueValidator(500000)
                        ],
                        verbose_name="مبلغ (تومان)",
                    ),
                ),
                (
                    "ref_code",
                    models.CharField(
                        help_text="کد ۵ رقمی برای پیگیری با پشتیبانی",
                        max_length=5,
                        unique=True,
                        verbose_name="کد پیگیری سامانه",
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("awaiting", "در انتظار پرداخت"),
                            ("pending", "در انتظار تأیید"),
                            ("approved", "تأیید شده"),
                            ("rejected", "رد شده"),
                            ("expired", "منقضی شده"),
                        ],
                        db_index=True,
                        default="awaiting",
                        max_length=20,
                        verbose_name="وضعیت",
                    ),
                ),
                (
                    "card_number",
                    models.CharField(
                        max_length=19, verbose_name="شماره کارت نمایش‌داده‌شده"
                    ),
                ),
                ("expires_at", models.DateTimeField(verbose_name="مهلت پرداخت")),
                (
                    "paid_at",
                    models.DateTimeField(
                        blank=True,
                        null=True,
                        verbose_name="تاریخ و ساعت واریز (اعلام کاربر)",
                    ),
                ),
                (
                    "bank_tracking",
                    models.CharField(
                        blank=True, max_length=64, verbose_name="شماره پیگیری بانکی"
                    ),
                ),
                (
                    "receipt_image",
                    models.ImageField(
                        blank=True,
                        null=True,
                        upload_to="wallet/deposits/%Y/%m/",
                        verbose_name="عکس رسید پرداخت",
                    ),
                ),
                (
                    "user_note",
                    models.TextField(blank=True, verbose_name="توضیح کاربر"),
                ),
                (
                    "created_at",
                    models.DateTimeField(
                        auto_now_add=True, verbose_name="زمان ایجاد"
                    ),
                ),
                (
                    "submitted_at",
                    models.DateTimeField(
                        blank=True, null=True, verbose_name="زمان ارسال رسید"
                    ),
                ),
                (
                    "reviewed_at",
                    models.DateTimeField(
                        blank=True, null=True, verbose_name="زمان بررسی ادمین"
                    ),
                ),
                (
                    "admin_note",
                    models.TextField(blank=True, verbose_name="یادداشت ادمین"),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="wallet_deposits",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="کاربر",
                    ),
                ),
            ],
            options={
                "verbose_name": "واریز کیف پول",
                "verbose_name_plural": "واریزهای کیف پول",
                "ordering": ["-created_at"],
            },
        ),
    ]
