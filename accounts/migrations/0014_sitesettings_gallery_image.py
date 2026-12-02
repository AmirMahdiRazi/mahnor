from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0013_sitesettings_gallery_info"),
    ]

    operations = [
        migrations.AddField(
            model_name="sitesettings",
            name="gallery_image",
            field=models.ImageField(
                blank=True,
                null=True,
                upload_to="gallery/info/%Y/%m/",
                verbose_name="تصویر گالری (صفحه تماس)",
            ),
        ),
    ]
