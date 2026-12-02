import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0014_sitesettings_gallery_image"),
    ]

    operations = [
        migrations.AddField(
            model_name="walletdeposit",
            name="reviewed_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="reviewed_deposits",
                to=settings.AUTH_USER_MODEL,
                verbose_name="بررسی‌کننده",
            ),
        ),
        migrations.AddField(
            model_name="walletwithdraw",
            name="reviewed_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="reviewed_withdrawals",
                to=settings.AUTH_USER_MODEL,
                verbose_name="بررسی‌کننده",
            ),
        ),
        migrations.AddField(
            model_name="walletconvert",
            name="reviewed_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="reviewed_converts",
                to=settings.AUTH_USER_MODEL,
                verbose_name="بررسی‌کننده",
            ),
        ),
        migrations.AddField(
            model_name="walletgoldtocash",
            name="reviewed_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="reviewed_gold_to_cash",
                to=settings.AUTH_USER_MODEL,
                verbose_name="بررسی‌کننده",
            ),
        ),
    ]
