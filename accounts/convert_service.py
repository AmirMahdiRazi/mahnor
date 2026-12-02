"""محاسبه و ثبت تبدیل نقد → طلای آب‌شده."""
from __future__ import annotations

from decimal import Decimal, ROUND_DOWN

from django.db import transaction
from django.utils import timezone

from gold.pricing import get_live_gold_18_per_gram

from .models import Wallet, WalletConvert, generate_convert_ref_code
from .site_settings import get_site_settings


def compute_convert_quote(amount_rial: int) -> dict:
    amount_rial = int(amount_rial)
    settings_obj = get_site_settings()
    fee_percent = Decimal(settings_obj.convert_fee_percent)
    min_rial = int(settings_obj.convert_min_rial)

    if amount_rial < min_rial:
        raise ValueError(f"حداقل مبلغ تبدیل {min_rial:,} ریال است.")

    rate = get_live_gold_18_per_gram()
    if not rate or int(rate) <= 0:
        raise ValueError("نرخ طلا در دسترس نیست. لطفاً چند لحظه دیگر دوباره تلاش کنید.")

    rate = int(rate)
    fee_rial = int(
        (Decimal(amount_rial) * fee_percent / Decimal("100")).to_integral_value(
            rounding=ROUND_DOWN
        )
    )
    net_rial = amount_rial - fee_rial
    if net_rial <= 0:
        raise ValueError("پس از کسر کارمزد مبلغی برای تبدیل باقی نمی‌ماند.")

    gold_grams = (Decimal(net_rial) / Decimal(rate)).quantize(
        Decimal("0.001"), rounding=ROUND_DOWN
    )
    if gold_grams <= 0:
        raise ValueError("مبلغ برای تبدیل به مقدار قابل‌توجه طلا کافی نیست.")

    return {
        "amount_rial": amount_rial,
        "fee_percent": fee_percent,
        "fee_rial": fee_rial,
        "net_rial": net_rial,
        "gold_price_per_gram": rate,
        "gold_grams": gold_grams,
        "min_rial": min_rial,
    }


def create_convert_request(*, user, amount_rial: int, user_note: str = "") -> WalletConvert:
    quote = compute_convert_quote(amount_rial)
    amount = int(quote["amount_rial"])

    with transaction.atomic():
        wallet, _ = Wallet.objects.select_for_update().get_or_create(user=user)
        if int(wallet.balance) < amount:
            raise ValueError("موجودی نقدی کافی نیست.")

        wallet.balance = int(wallet.balance) - amount
        wallet.save(update_fields=["balance", "updated_at"])

        convert = WalletConvert.objects.create(
            user=user,
            ref_code=generate_convert_ref_code(),
            status=WalletConvert.STATUS_PENDING,
            amount_rial=amount,
            fee_percent=quote["fee_percent"],
            fee_rial=quote["fee_rial"],
            net_rial=quote["net_rial"],
            gold_price_per_gram=quote["gold_price_per_gram"],
            gold_grams=quote["gold_grams"],
            user_note=(user_note or "").strip(),
            balance_held=True,
        )
    return convert


def approve_convert(
    convert: WalletConvert, *, admin_note: str = "", reviewed_by=None
) -> WalletConvert:
    with transaction.atomic():
        convert = WalletConvert.objects.select_for_update().get(pk=convert.pk)
        if convert.status != WalletConvert.STATUS_PENDING:
            raise ValueError("فقط درخواست‌های در انتظار قابل تأیید هستند.")

        wallet, _ = Wallet.objects.select_for_update().get_or_create(user=convert.user)
        wallet.melted_gold = Decimal(wallet.melted_gold) + Decimal(convert.gold_grams)
        wallet.save(update_fields=["melted_gold", "updated_at"])

        convert.status = WalletConvert.STATUS_APPROVED
        convert.reviewed_at = timezone.now()
        convert.reviewed_by = reviewed_by
        convert.balance_held = False
        if admin_note:
            convert.admin_note = admin_note.strip()
        convert.save(
            update_fields=[
                "status",
                "reviewed_at",
                "reviewed_by",
                "balance_held",
                "admin_note",
            ]
        )
    return convert


def reject_convert(
    convert: WalletConvert, *, admin_note: str = "", reviewed_by=None
) -> WalletConvert:
    with transaction.atomic():
        convert = WalletConvert.objects.select_for_update().get(pk=convert.pk)
        if convert.status != WalletConvert.STATUS_PENDING:
            raise ValueError("فقط درخواست‌های در انتظار قابل رد هستند.")

        if convert.balance_held:
            wallet, _ = Wallet.objects.select_for_update().get_or_create(user=convert.user)
            wallet.balance = int(wallet.balance) + int(convert.amount_rial)
            wallet.save(update_fields=["balance", "updated_at"])

        convert.status = WalletConvert.STATUS_REJECTED
        convert.reviewed_at = timezone.now()
        convert.reviewed_by = reviewed_by
        convert.balance_held = False
        if admin_note:
            convert.admin_note = admin_note.strip()
        convert.save(
            update_fields=[
                "status",
                "reviewed_at",
                "reviewed_by",
                "balance_held",
                "admin_note",
            ]
        )
    return convert


def cancel_convert_by_user(convert: WalletConvert, *, user) -> WalletConvert:
    """لغو توسط کاربر قبل از بررسی ادمین — مبلغ رزرو به نقد برمی‌گردد."""
    if convert.user_id != user.pk:
        raise ValueError("اجازه لغو این درخواست را ندارید.")
    return reject_convert(convert, admin_note="لغو توسط کاربر", reviewed_by=None)
