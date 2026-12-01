from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0011_gold_to_cash"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="account_locked",
            field=models.BooleanField(db_index=True, default=False, verbose_name="حساب قفل است"),
        ),
        migrations.AddField(
            model_name="user",
            name="lock_message_user",
            field=models.TextField(
                blank=True,
                help_text="متنی که کاربر عادی هنگام ورود/استفاده می‌بیند",
                verbose_name="پیام قفل برای کاربر",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="lock_message_owner",
            field=models.TextField(
                blank=True,
                help_text="علت و اقدام پیشنهادی برای صاحب گالری",
                verbose_name="توضیح قفل برای صاحب گالری",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="locked_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="زمان قفل"),
        ),
        migrations.AddField(
            model_name="user",
            name="locked_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="users_locked",
                to=settings.AUTH_USER_MODEL,
                verbose_name="قفل‌کننده",
            ),
        ),
        migrations.CreateModel(
            name="BalanceChangeRequest",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("current_balance", models.DecimalField(decimal_places=0, max_digits=14, verbose_name="موجودی فعلی در لحظه درخواست")),
                ("proposed_balance", models.DecimalField(decimal_places=0, max_digits=14, verbose_name="موجودی پیشنهادی")),
                ("reason", models.TextField(verbose_name="دلیل برای صاحب گالری")),
                ("owner_note", models.TextField(blank=True, verbose_name="پیام صاحب گالری")),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "در انتظار صاحب گالری"),
                            ("approved", "تأیید و اعمال شد"),
                            ("rejected", "رد شد"),
                        ],
                        db_index=True,
                        default="pending",
                        max_length=20,
                        verbose_name="وضعیت",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="زمان ثبت")),
                ("reviewed_at", models.DateTimeField(blank=True, null=True, verbose_name="زمان بررسی")),
                (
                    "requested_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="balance_requests_made",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="درخواست‌دهنده",
                    ),
                ),
                (
                    "reviewed_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="balance_requests_reviewed",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="بررسی‌کننده",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="balance_change_requests",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="کاربر هدف",
                    ),
                ),
            ],
            options={
                "verbose_name": "درخواست تغییر موجودی",
                "verbose_name_plural": "درخواست‌های تغییر موجودی",
                "ordering": ["-created_at"],
            },
        ),
    ]
