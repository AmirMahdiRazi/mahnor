from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from gold.pricing import get_live_gold_18_per_gram

from .convert_service import cancel_convert_by_user, create_convert_request
from .forms_convert import ConvertRequestForm
from .jalali import format_jalali_datetime, format_number
from .locks import block_if_locked
from .models import Wallet, WalletConvert
from .site_settings import get_site_settings


@login_required(login_url="accounts:account")
@require_http_methods(["GET", "POST"])
def convert_start(request):
    blocked = block_if_locked(request)
    if blocked:
        return blocked

    wallet, _ = Wallet.objects.get_or_create(user=request.user)
    balance = int(wallet.balance)
    settings_obj = get_site_settings()
    min_amount = int(settings_obj.convert_min_rial)
    fee_percent = settings_obj.convert_fee_percent
    rate = get_live_gold_18_per_gram()
    rate_ok = bool(rate and int(rate) > 0)

    if request.method == "POST":
        form = ConvertRequestForm(request.POST, available_balance=balance)
        if form.is_valid():
            try:
                convert = create_convert_request(
                    user=request.user,
                    amount_rial=form.cleaned_data["amount"],
                    user_note=form.cleaned_data.get("user_note") or "",
                )
            except ValueError as exc:
                messages.error(request, str(exc))
                return redirect("accounts:convert_start")
            except Exception as exc:
                messages.error(request, f"خطا در ثبت درخواست: {exc}")
                return redirect("accounts:convert_start")

            messages.success(
                request,
                "درخواست تبدیل ثبت شد و مبلغ از موجودی رزرو شد. "
                f"کد پیگیری: {convert.ref_code}",
            )
            return redirect("accounts:convert_detail", ref_code=convert.ref_code)
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, e)
    else:
        form = ConvertRequestForm(available_balance=balance)

    return render(
        request,
        "accounts/convert_start.html",
        {
            "wallet": wallet,
            "form": form,
            "balance_display": format_number(wallet.balance),
            "balance_raw": balance,
            "min_amount": min_amount,
            "min_amount_display": format_number(min_amount),
            "fee_percent_display": str(fee_percent).rstrip("0").rstrip(".")
            if "." in str(fee_percent)
            else str(fee_percent),
            "rate_ok": rate_ok,
            "rate_display": format_number(rate) if rate_ok else "",
        },
    )


@login_required(login_url="accounts:account")
def convert_detail(request, ref_code):
    wallet, _ = Wallet.objects.get_or_create(user=request.user)
    convert = get_object_or_404(WalletConvert, ref_code=ref_code, user=request.user)
    fee_p = convert.fee_percent
    return render(
        request,
        "accounts/convert_result.html",
        {
            "wallet": wallet,
            "convert": convert,
            "balance_display": format_number(wallet.balance),
            "amount_display": format_number(convert.amount_rial),
            "fee_display": format_number(convert.fee_rial),
            "net_display": format_number(convert.net_rial),
            "rate_display": format_number(convert.gold_price_per_gram),
            "grams_display": f"{convert.gold_grams:.3f}",
            "fee_percent_display": str(fee_p).rstrip("0").rstrip(".")
            if "." in str(fee_p)
            else str(fee_p),
            "admin_note": (convert.admin_note or "").strip(),
            "created_display": format_jalali_datetime(convert.created_at),
            "reviewed_display": format_jalali_datetime(convert.reviewed_at),
            "can_cancel": convert.status == WalletConvert.STATUS_PENDING,
        },
    )


@login_required(login_url="accounts:account")
@require_POST
def convert_cancel(request, ref_code):
    convert = get_object_or_404(WalletConvert, ref_code=ref_code, user=request.user)
    try:
        cancel_convert_by_user(convert, user=request.user)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("accounts:convert_detail", ref_code=ref_code)
    messages.success(request, "درخواست تبدیل لغو شد و مبلغ به موجودی نقدی برگشت.")
    return redirect("accounts:convert_detail", ref_code=ref_code)
