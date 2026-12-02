"""محاسبه و ثبت تبدیل طلای آب‌شده → نقد."""
from __future__ import annotations

from decimal import Decimal, ROUND_DOWN

from django.db import transaction
from django.utils import timezone

from gold.pricing import get_live_gold_18_per_gram

from .models import Wallet, WalletGoldToCash, generate_gold_to_cash_ref_code
from .site_settings import get_site_settings


def compute_gold_to_cash_quote(gold_grams: Decimal) -> dict:
    grams = Decimal(gold_grams).quantize(Decimal("0.001"), rounding=ROUND_DOWN)
    if grams <= 0:
        raise ValueError("مقدار طلا باید بیشتر از صفر باشد.")

    settings_obj = get_site_settings()
    fee_percent = Decimal(settings_obj.gold_to_cash_fee_percent)
    min_rial = int(settings_obj.gold_to_cash_min_rial)

    rate = get_live_gold_18_per_gram()
    if not rate or int(rate) <= 0:
        raise ValueError("نرخ طلا در دسترس نیست. لطفاً چند لحظه دیگر دوباره تلاش کنید.")

    rate = int(rate)
    gross_rial = int(
        (grams * Decimal(rate)).to_integral_value(rounding=ROUND_DOWN)
    )
    if gross_rial < min_rial:
        raise ValueError(
            f"حداقل ارزش تبدیل {min_rial:,} ریال است "
            f"(ارزش فعلی درخواست: {gross_rial:,} ریال)."
        )

    fee_rial = int(
        (Decimal(gross_rial) * fee_percent / Decimal("100")).to_integral_value(
            rounding=ROUND_DOWN
        )
    )
    net_rial = gross_rial - fee_rial
    if net_rial <= 0:
        raise ValueError("پس از کسر کارمزد مبلغی برای واریز به کیف باقی نمی‌ماند.")

    return {
        "gold_grams": grams,
        "gold_price_per_gram": rate,
        "gross_rial": gross_rial,
        "fee_percent": fee_percent,
        "fee_rial": fee_rial,
        "net_rial": net_rial,
        "min_rial": min_rial,
    }


def create_gold_to_cash_request(
    *,
    user,
    gold_grams: Decimal,
    user_note: str = "",
) -> WalletGoldToCash:
    quote = compute_gold_to_cash_quote(gold_grams)
    grams = quote["gold_grams"]

    with transaction.atomic():
        wallet, _ = Wallet.objects.select_for_update().get_or_create(user=user)
        available = Decimal(wallet.melted_gold).quantize(Decimal("0.001"))
        if available < grams:
            raise ValueError(
                f"موجودی طلای آب‌شده کافی نیست (موجودی: {available} گرم)."
            )

        wallet.melted_gold = available - grams
        wallet.save(update_fields=["melted_gold", "updated_at"])

        row = WalletGoldToCash.objects.create(
            user=user,
            ref_code=generate_gold_to_cash_ref_code(),
            status=WalletGoldToCash.STATUS_PENDING,
            gold_grams=grams,
            gold_price_per_gram=quote["gold_price_per_gram"],
            gross_rial=quote["gross_rial"],
            fee_percent=quote["fee_percent"],
            fee_rial=quote["fee_rial"],
            net_rial=quote["net_rial"],
            user_note=(user_note or "").strip(),
            gold_held=True,
        )
    return row


def approve_gold_to_cash(
    row: WalletGoldToCash, *, admin_note: str = "", reviewed_by=None
) -> WalletGoldToCash:
    with transaction.atomic():
        row = WalletGoldToCash.objects.select_for_update().get(pk=row.pk)
        if row.status != WalletGoldToCash.STATUS_PENDING:
            raise ValueError("فقط درخواست‌های در انتظار قابل تأیید هستند.")

        wallet, _ = Wallet.objects.select_for_update().get_or_create(user=row.user)
        wallet.balance = int(wallet.balance) + int(row.net_rial)
        wallet.save(update_fields=["balance", "updated_at"])

        row.status = WalletGoldToCash.STATUS_APPROVED
        row.reviewed_at = timezone.now()
        row.reviewed_by = reviewed_by
        row.gold_held = False
        if admin_note:
            row.admin_note = admin_note.strip()
        row.save(
            update_fields=[
                "status",
                "reviewed_at",
                "reviewed_by",
                "gold_held",
                "admin_note",
            ]
        )
    return row


def reject_gold_to_cash(
    row: WalletGoldToCash, *, admin_note: str = "", reviewed_by=None
) -> WalletGoldToCash:
    with transaction.atomic():
        row = WalletGoldToCash.objects.select_for_update().get(pk=row.pk)
        if row.status != WalletGoldToCash.STATUS_PENDING:
            raise ValueError("فقط درخواست‌های در انتظار قابل رد هستند.")

        if row.gold_held:
            wallet, _ = Wallet.objects.select_for_update().get_or_create(user=row.user)
            wallet.melted_gold = Decimal(wallet.melted_gold) + Decimal(row.gold_grams)
            wallet.save(update_fields=["melted_gold", "updated_at"])

        row.status = WalletGoldToCash.STATUS_REJECTED
        row.reviewed_at = timezone.now()
        row.reviewed_by = reviewed_by
        row.gold_held = False
        if admin_note:
            row.admin_note = admin_note.strip()
        row.save(
            update_fields=[
                "status",
                "reviewed_at",
                "reviewed_by",
                "gold_held",
                "admin_note",
            ]
        )
    return row


def cancel_gold_to_cash_by_user(row: WalletGoldToCash, *, user) -> WalletGoldToCash:
    if row.user_id != user.pk:
        raise ValueError("اجازه لغو این درخواست را ندارید.")
    return reject_gold_to_cash(row, admin_note="لغو توسط کاربر", reviewed_by=None)
