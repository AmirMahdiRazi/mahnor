from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("order", "0003_order_tracking_code"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="OrderStatusLog",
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
                    "from_status",
                    models.CharField(
                        blank=True,
                        choices=[
                            ("pending", "در انتظار"),
                            ("confirmed", "تأیید شده"),
                            ("delivered", "تحویل‌داده‌شده"),
                            ("cancelled", "لغو شده"),
                        ],
                        default="",
                        max_length=20,
                        verbose_name="وضعیت قبلی",
                    ),
                ),
                (
                    "to_status",
                    models.CharField(
                        choices=[
                            ("pending", "در انتظار"),
                            ("confirmed", "تأیید شده"),
                            ("delivered", "تحویل‌داده‌شده"),
                            ("cancelled", "لغو شده"),
                        ],
                        max_length=20,
                        verbose_name="وضعیت جدید",
                    ),
                ),
                (
                    "source",
                    models.CharField(
                        choices=[
                            ("created", "ثبت سفارش"),
                            ("confirmed", "تأیید سفارش"),
                            ("cancelled_by_user", "لغو توسط مشتری"),
                            ("cancelled_by_staff", "لغو توسط پرسنل"),
                            ("delivered", "تحویل"),
                            ("other", "سایر"),
                        ],
                        default="other",
                        max_length=32,
                        verbose_name="منبع تغییر",
                    ),
                ),
                (
                    "note",
                    models.CharField(
                        blank=True, max_length=255, verbose_name="توضیح"
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(
                        auto_now_add=True, db_index=True, verbose_name="زمان"
                    ),
                ),
                (
                    "actor",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="order_status_actions",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="عامل",
                    ),
                ),
                (
                    "order",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="status_logs",
                        to="order.order",
                        verbose_name="سفارش",
                    ),
                ),
            ],
            options={
                "verbose_name": "لاگ وضعیت سفارش",
                "verbose_name_plural": "لاگ‌های وضعیت سفارش",
                "ordering": ["created_at"],
            },
        ),
    ]
