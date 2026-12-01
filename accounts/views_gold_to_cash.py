from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from gold.pricing import get_live_gold_18_per_gram

from .forms_gold_to_cash import GoldToCashRequestForm
from .gold_to_cash_service import cancel_gold_to_cash_by_user, create_gold_to_cash_request
from .jalali import format_jalali_datetime, format_number
from .locks import block_if_locked
from .models import Wallet, WalletGoldToCash
from .site_settings import get_site_settings


@login_required(login_url="accounts:account")
@require_http_methods(["GET", "POST"])
def gold_to_cash_start(request):
    blocked = block_if_locked(request)
    if blocked:
        return blocked

    wallet, _ = Wallet.objects.get_or_create(user=request.user)
    available = Decimal(wallet.melted_gold).quantize(Decimal("0.001"))
    settings_obj = get_site_settings()
    min_rial = int(settings_obj.gold_to_cash_min_rial)
    fee_percent = settings_obj.gold_to_cash_fee_percent
    rate = get_live_gold_18_per_gram()
    rate_ok = bool(rate and int(rate) > 0)
    min_grams_approx = ""
    if rate_ok and int(rate) > 0:
        from decimal import ROUND_UP

        min_g = (Decimal(min_rial) / Decimal(int(rate))).quantize(
            Decimal("0.001"), rounding=ROUND_UP
        )
        min_grams_approx = f"{min_g}"

    if request.method == "POST":
        form = GoldToCashRequestForm(request.POST, available_grams=available)
        if form.is_valid():
            try:
                row = create_gold_to_cash_request(
                    user=request.user,
                    gold_grams=form.cleaned_data["gold_grams"],
                    user_note=form.cleaned_data.get("user_note") or "",
                )
            except ValueError as exc:
                messages.error(request, str(exc))
                return redirect("accounts:gold_to_cash_start")
            except Exception as exc:
                messages.error(request, f"خطا در ثبت درخواست: {exc}")
                return redirect("accounts:gold_to_cash_start")

            messages.success(
                request,
                "درخواست تبدیل طلا به نقد ثبت شد و گرم از موجودی رزرو شد. "
                f"کد پیگیری: {row.ref_code}",
            )
            return redirect("accounts:gold_to_cash_detail", ref_code=row.ref_code)
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, e)
    else:
        form = GoldToCashRequestForm(available_grams=available)

    fee_disp = str(fee_percent).rstrip("0").rstrip(".") if "." in str(fee_percent) else str(fee_percent)

    return render(
        request,
        "accounts/gold_to_cash_start.html",
        {
            "wallet": wallet,
            "form": form,
            "balance_display": format_number(wallet.balance),
            "gold_display": f"{available}",
            "gold_raw": str(available),
            "min_amount": min_rial,
            "min_amount_display": format_number(min_rial),
            "min_grams_approx": min_grams_approx,
            "fee_percent_display": fee_disp,
            "rate_ok": rate_ok,
            "rate_display": format_number(rate) if rate_ok else "",
            "can_submit": rate_ok and available > 0,
        },
    )


@login_required(login_url="accounts:account")
def gold_to_cash_detail(request, ref_code):
    wallet, _ = Wallet.objects.get_or_create(user=request.user)
    row = get_object_or_404(WalletGoldToCash, ref_code=ref_code, user=request.user)
    fee_p = row.fee_percent
    fee_disp = str(fee_p).rstrip("0").rstrip(".") if "." in str(fee_p) else str(fee_p)
    return render(
        request,
        "accounts/gold_to_cash_result.html",
        {
            "wallet": wallet,
            "row": row,
            "balance_display": format_number(wallet.balance),
            "grams_display": f"{row.gold_grams:.3f}",
            "gross_display": format_number(row.gross_rial),
            "fee_display": format_number(row.fee_rial),
            "net_display": format_number(row.net_rial),
            "rate_display": format_number(row.gold_price_per_gram),
            "fee_percent_display": fee_disp,
            "admin_note": (row.admin_note or "").strip(),
            "created_display": format_jalali_datetime(row.created_at),
            "reviewed_display": format_jalali_datetime(row.reviewed_at),
            "can_cancel": row.status == WalletGoldToCash.STATUS_PENDING,
        },
    )


@login_required(login_url="accounts:account")
@require_POST
def gold_to_cash_cancel(request, ref_code):
    row = get_object_or_404(WalletGoldToCash, ref_code=ref_code, user=request.user)
    try:
        cancel_gold_to_cash_by_user(row, user=request.user)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("accounts:gold_to_cash_detail", ref_code=ref_code)
    messages.success(request, "درخواست لغو شد و طلای آب‌شده به موجودی برگشت.")
    return redirect("accounts:gold_to_cash_detail", ref_code=ref_code)
