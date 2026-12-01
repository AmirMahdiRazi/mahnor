from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0012_user_lock_and_balance_request"),
    ]

    operations = [
        migrations.AddField(
            model_name="sitesettings",
            name="gallery_phone",
            field=models.CharField(
                blank=True,
                default="021-00000000",
                max_length=32,
                verbose_name="شماره تماس گالری",
            ),
        ),
        migrations.AddField(
            model_name="sitesettings",
            name="gallery_address",
            field=models.TextField(
                blank=True, default="", verbose_name="آدرس گالری"
            ),
        ),
        migrations.AddField(
            model_name="sitesettings",
            name="about_us",
            field=models.TextField(
                blank=True, default="", verbose_name="متن درباره ما"
            ),
        ),
    ]
