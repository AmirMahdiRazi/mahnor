from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0005_walletdeposit_amount_rial"),
    ]

    operations = [
        migrations.CreateModel(
            name="WalletWithdraw",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("amount", models.DecimalField(decimal_places=0, help_text="فقط از موجودی نقدی", max_digits=14, validators=[MinValueValidator(1)], verbose_name="مبلغ (ریال)")),
                ("ref_code", models.CharField(max_length=5, unique=True, verbose_name="کد پیگیری سامانه")),
                ("status", models.CharField(choices=[("pending", "در انتظار بررسی"), ("approved", "تأیید و پرداخت‌شده"), ("rejected", "رد شده")], db_index=True, default="pending", max_length=20, verbose_name="وضعیت")),
                ("card_number", models.CharField(max_length=19, verbose_name="شماره کارت مقصد کاربر")),
                ("user_note", models.TextField(blank=True, verbose_name="توضیح کاربر")),
                ("admin_note", models.TextField(blank=True, verbose_name="پیام ادمین برای کاربر")),
                ("balance_held", models.BooleanField(default=True, help_text="با ثبت درخواست از موجودی کم می‌شود؛ در صورت رد برمی‌گردد", verbose_name="مبلغ از موجودی رزرو شده")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="زمان ثبت")),
                ("reviewed_at", models.DateTimeField(blank=True, null=True, verbose_name="زمان بررسی ادمین")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="wallet_withdrawals", to=settings.AUTH_USER_MODEL, verbose_name="کاربر")),
            ],
            options={
                "verbose_name": "برداشت کیف پول",
                "verbose_name_plural": "برداشت‌های کیف پول",
                "ordering": ["-created_at"],
            },
        ),
    ]
