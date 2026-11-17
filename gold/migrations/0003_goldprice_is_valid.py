from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("gold", "0002_alter_goldprice_options"),
    ]

    operations = [
        migrations.AddField(
            model_name="goldprice",
            name="is_valid",
            field=models.BooleanField(
                default=True,
                help_text="False یعنی این رکورد برای استفاده زنده مناسب نیست (فقط آرشیو خطا/قطع).",
                verbose_name="معتبر",
            ),
        ),
    ]
