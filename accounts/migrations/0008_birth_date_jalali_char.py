from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0007_user_national_id_birth_date"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="birth_date",
            field=models.CharField(
                blank=True,
                help_text="فرمت YYYY/MM/DD شمسی",
                max_length=10,
                null=True,
                verbose_name="تاریخ تولد (شمسی)",
            ),
        ),
    ]
