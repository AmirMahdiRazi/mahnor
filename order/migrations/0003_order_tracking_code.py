from django.db import migrations, models
from django.db.models import Q


def backfill_tracking_codes(apps, schema_editor):
    Order = apps.get_model("order", "Order")
    import secrets

    length = 3
    modulus = 10 ** length
    used = set(
        Order.objects.exclude(tracking_code__isnull=True)
        .exclude(tracking_code="")
        .values_list("tracking_code", flat=True)
    )

    for order in Order.objects.filter(Q(tracking_code__isnull=True) | Q(tracking_code="")):
        for _ in range(200):
            code = f"{secrets.randbelow(modulus):0{length}d}"
            if code not in used:
                used.add(code)
                order.tracking_code = code
                order.save(update_fields=["tracking_code"])
                break


class Migration(migrations.Migration):

    dependencies = [
        ("order", "0002_order_delivery_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="order",
            name="tracking_code",
            field=models.CharField(
                blank=True,
                db_index=True,
                help_text="فعلاً 3 رقم؛ فیلد تا 10 رقم جا دارد.",
                max_length=10,
                null=True,
                unique=True,
                verbose_name="کد پیگیری",
            ),
        ),
        migrations.RunPython(backfill_tracking_codes, migrations.RunPython.noop),
    ]
