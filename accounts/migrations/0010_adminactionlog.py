from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0009_sitesettings_walletconvert"),
    ]

    operations = [
        migrations.CreateModel(
            name="AdminActionLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "action",
                    models.CharField(
                        choices=[
                            ("set_password", "تغییر رمز عبور"),
                            ("set_balance", "تغییر موجودی نقدی"),
                            ("set_melted_gold", "تغییر طلای آب‌شده"),
                            ("other", "سایر"),
                        ],
                        db_index=True,
                        max_length=32,
                        verbose_name="نوع عملیات",
                    ),
                ),
                ("detail", models.TextField(blank=True, verbose_name="جزئیات")),
                ("old_value", models.CharField(blank=True, max_length=255, verbose_name="مقدار قبلی")),
                ("new_value", models.CharField(blank=True, max_length=255, verbose_name="مقدار جدید")),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True, verbose_name="زمان")),
                (
                    "actor",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="admin_actions_done",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="ادمین",
                    ),
                ),
                (
                    "target_user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="admin_actions_received",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="کاربر هدف",
                    ),
                ),
            ],
            options={
                "verbose_name": "لاگ عملیات ادمین",
                "verbose_name_plural": "لاگ‌های عملیات ادمین",
                "ordering": ["-created_at"],
            },
        ),
    ]
