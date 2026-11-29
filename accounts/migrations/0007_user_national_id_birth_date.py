from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0006_walletwithdraw"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="national_id",
            field=models.CharField(
                blank=True,
                help_text="۱۰ رقم کد ملی",
                max_length=10,
                null=True,
                unique=True,
                verbose_name="کد ملی",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="birth_date",
            field=models.DateField(
                blank=True,
                help_text="تاریخ میلادی ذخیره‌شده از ورودی شمسی",
                null=True,
                verbose_name="تاریخ تولد",
            ),
        ),
    ]
