from django.core.validators import MinValueValidator
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0004_walletdeposit"),
    ]

    operations = [
        migrations.AlterField(
            model_name="walletdeposit",
            name="amount",
            field=models.DecimalField(
                decimal_places=0,
                help_text="حداقل ۵٬۰۰۰٬۰۰۰ ریال",
                max_digits=14,
                validators=[MinValueValidator(5000000)],
                verbose_name="مبلغ (ریال)",
            ),
        ),
    ]
