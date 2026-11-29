from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_wallet"),
    ]

    operations = [
        migrations.AddField(
            model_name="wallet",
            name="melted_gold",
            field=models.DecimalField(
                decimal_places=3,
                default=0,
                help_text="میزان طلای آب‌شده خریداری‌شده",
                max_digits=12,
                verbose_name="طلای آب‌شده (گرم)",
            ),
        ),
        migrations.AddField(
            model_name="wallet",
            name="gold_sot",
            field=models.DecimalField(
                decimal_places=3,
                default=0,
                help_text="سوت طلایی که کاربر دارد",
                max_digits=12,
                verbose_name="سوت طلا",
            ),
        ),
        migrations.AlterField(
            model_name="wallet",
            name="balance",
            field=models.DecimalField(
                decimal_places=0,
                default=0,
                help_text="پول شارژشده که هنوز خرج نشده",
                max_digits=14,
                verbose_name="موجودی نقدی (ریال)",
            ),
        ),
    ]
