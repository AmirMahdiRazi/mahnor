from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("order", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="order",
            name="delivered_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="زمان تحویل"),
        ),
        migrations.AddField(
            model_name="order",
            name="delivered_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="delivered_orders",
                to=settings.AUTH_USER_MODEL,
                verbose_name="تحویل‌دهنده",
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="pickup_code",
            field=models.CharField(
                blank=True,
                db_index=True,
                help_text="کد ۶ رقمی یکتا برای تحویل حضوری",
                max_length=6,
                null=True,
                unique=True,
                verbose_name="کد تحویل",
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="pickup_code_attempts",
            field=models.PositiveSmallIntegerField(default=0, verbose_name="تلاش‌های ناموفق کد"),
        ),
        migrations.AddField(
            model_name="order",
            name="pickup_code_locked_until",
            field=models.DateTimeField(blank=True, null=True, verbose_name="قفل ورود کد تا"),
        ),
        migrations.AlterField(
            model_name="order",
            name="status",
            field=models.CharField(
                choices=[
                    ("pending", "در انتظار"),
                    ("confirmed", "تأیید شده"),
                    ("delivered", "تحویل‌داده‌شده"),
                    ("cancelled", "لغو شده"),
                ],
                default="pending",
                max_length=20,
                verbose_name="وضعیت",
            ),
        ),
    ]
