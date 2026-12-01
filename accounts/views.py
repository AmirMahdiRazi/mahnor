from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .emails import send_deposit_submitted_notification, send_withdraw_submitted_notification
from .forms import (
    MIN_DEPOSIT_RIAL,
    DepositAmountForm,
    DepositProofForm,
    MobileLoginForm,
    RegisterForm,
    WithdrawRequestForm,
)
from .jalali import format_jalali_datetime, format_number
from .models import (
    Wallet,
    WalletDeposit,
    WalletWithdraw,
    generate_deposit_ref_code,
    generate_withdraw_ref_code,
)


def _login_user(request, user):
    if getattr(user, "account_locked", False):
        msg = (user.lock_message_user or "").strip() or (
            "حساب شما موقتاً قفل است و در حال بررسی می‌باشد."
        )
        raise PermissionError(msg)
    login(request, user)


def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    return redirect("accounts:account")


def account_view(request):
    if request.user.is_authenticated:
        if getattr(request.user, "account_locked", False):
            msg = (request.user.lock_message_user or "").strip() or (
                "حساب شما موقتاً قفل است و در حال بررسی می‌باشد."
            )
            logout(request)
            messages.error(request, msg)
        else:
            return redirect("home")

    mode = request.GET.get("mode", "login")

    if request.method == "POST":
        mode = request.POST.get("mode", "login")
        if mode == "register":
            form = RegisterForm(request.POST)
            if form.is_valid():
                user = form.save()
                try:
                    _login_user(request, user)
                except PermissionError as exc:
                    messages.error(request, str(exc))
                    return render(
                        request, "accounts/login.html", {"form": form, "mode": mode}
                    )
                return redirect("home")
        else:
            mode = "login"
            form = MobileLoginForm(request=request, data=request.POST)
            if form.is_valid():
                try:
                    _login_user(request, form.user)
                except PermissionError as exc:
                    messages.error(request, str(exc))
                    return render(
                        request, "accounts/login.html", {"form": form, "mode": mode}
                    )
                return redirect("home")
    else:
        if mode == "register":
            form = RegisterForm()
        else:
            mode = "login"
            form = MobileLoginForm(request=request)

    return render(request, "accounts/login.html", {"form": form, "mode": mode})


def logout_view(request):
    if request.method == "POST":
        logout(request)
    return redirect("home")


@login_required(login_url="accounts:account")
def wallet_view(request):
    if getattr(request.user, "account_locked", False):
        msg = (request.user.lock_message_user or "").strip() or (
            "حساب شما موقتاً قفل است و در حال بررسی می‌باشد."
        )
        logout(request)
        messages.error(request, msg)
        return redirect("accounts:account")

    wallet, _ = Wallet.objects.get_or_create(user=request.user)
    recent_deposits = (
        WalletDeposit.objects.filter(user=request.user)
        .exclude(status=WalletDeposit.STATUS_EXPIRED)
        .order_by("-created_at")[:8]
    )
    for d in WalletDeposit.objects.filter(
        user=request.user, status=WalletDeposit.STATUS_AWAITING
    ):
        d.mark_expired_if_needed()

    deposits_display = [
        {
            "obj": d,
            "amount_display": format_number(d.amount),
            "status": d.status,
            "ref_code": d.ref_code,
            "status_display": d.get_status_display(),
            "admin_note": (d.admin_note or "").strip(),
        }
        for d in recent_deposits
    ]

    recent_withdrawals = (
        WalletWithdraw.objects.filter(user=request.user).order_by("-created_at")[:8]
    )
    withdrawals_display = [
        {
            "obj": w,
            "amount_display": format_number(w.amount),
            "status": w.status,
            "ref_code": w.ref_code,
            "status_display": w.get_status_display(),
            "admin_note": (w.admin_note or "").strip(),
        }
        for w in recent_withdrawals
    ]

    return render(
        request,
        "accounts/wallet.html",
        {
            "wallet": wallet,
            "recent_deposits": deposits_display,
            "recent_withdrawals": withdrawals_display,
            "balance_display": format_number(wallet.balance),
        },
    )


@login_required(login_url="accounts:account")
@require_http_methods(["GET", "POST"])
def deposit_start(request):
    wallet, _ = Wallet.objects.get_or_create(user=request.user)

    active = (
        WalletDeposit.objects.filter(
            user=request.user,
            status=WalletDeposit.STATUS_AWAITING,
            expires_at__gt=timezone.now(),
        )
        .order_by("-created_at")
        .first()
    )
    if active and request.method == "GET":
        return redirect("accounts:deposit_detail", ref_code=active.ref_code)

    if request.method == "POST":
        form = DepositAmountForm(request.POST)
        if form.is_valid():
            for d in WalletDeposit.objects.filter(
                user=request.user, status=WalletDeposit.STATUS_AWAITING
            ):
                d.status = WalletDeposit.STATUS_EXPIRED
                d.save(update_fields=["status"])

            card = getattr(
                settings,
                "WALLET_DEPOSIT_CARD_NUMBER",
                "6037-9975-1234-5678",
            )
            minutes = int(getattr(settings, "WALLET_DEPOSIT_TIMEOUT_MINUTES", 5))
            deposit = WalletDeposit.objects.create(
                user=request.user,
                amount=form.cleaned_data["amount"],
                ref_code=generate_deposit_ref_code(),
                status=WalletDeposit.STATUS_AWAITING,
                card_number=card,
                expires_at=timezone.now() + timedelta(minutes=minutes),
            )
            messages.info(
                request,
                f"مهلت واریز {minutes} دقیقه است. مبلغ را به کارت اعلام‌شده واریز کنید.",
            )
            return redirect("accounts:deposit_detail", ref_code=deposit.ref_code)
    else:
        form = DepositAmountForm()

    return render(
        request,
        "accounts/deposit_start.html",
        {
            "wallet": wallet,
            "form": form,
            "min_amount": MIN_DEPOSIT_RIAL,
            "min_amount_display": format_number(MIN_DEPOSIT_RIAL),
            "balance_display": format_number(wallet.balance),
        },
    )


@login_required(login_url="accounts:account")
@require_http_methods(["GET", "POST"])
def deposit_detail(request, ref_code):
    wallet, _ = Wallet.objects.get_or_create(user=request.user)
    deposit = get_object_or_404(
        WalletDeposit, ref_code=ref_code, user=request.user
    )

    if deposit.mark_expired_if_needed():
        messages.warning(
            request,
            "مهلت ۵ دقیقه‌ای این واریز تمام شد. لطفاً از ابتدا مبلغ را وارد کنید.",
        )
        return redirect("accounts:deposit_start")

    if deposit.status == WalletDeposit.STATUS_PENDING:
        return render(
            request,
            "accounts/deposit_pending.html",
            {
                "wallet": wallet,
                "deposit": deposit,
                "amount_display": format_number(deposit.amount),
                "balance_display": format_number(wallet.balance),
            },
        )

    if deposit.status in (
        WalletDeposit.STATUS_APPROVED,
        WalletDeposit.STATUS_REJECTED,
        WalletDeposit.STATUS_EXPIRED,
    ):
        return render(
            request,
            "accounts/deposit_result.html",
            {
                "wallet": wallet,
                "deposit": deposit,
                "amount_display": format_number(deposit.amount),
                "balance_display": format_number(wallet.balance),
                "admin_note": (deposit.admin_note or "").strip(),
                "reviewed_display": format_jalali_datetime(deposit.reviewed_at),
            },
        )

    form = DepositProofForm()
    if request.method == "POST":
        if deposit.mark_expired_if_needed():
            messages.warning(
                request,
                "مهلت پرداخت تمام شد. لطفاً دوباره از ابتدا شروع کنید.",
            )
            return redirect("accounts:deposit_start")

        form = DepositProofForm(request.POST, request.FILES)
        if form.is_valid():
            deposit.paid_at = form.cleaned_data["paid_at"]
            deposit.bank_tracking = form.cleaned_data["bank_tracking"].strip()
            deposit.receipt_image = form.cleaned_data["receipt_image"]
            deposit.user_note = (form.cleaned_data.get("user_note") or "").strip()
            deposit.status = WalletDeposit.STATUS_PENDING
            deposit.submitted_at = timezone.now()
            deposit.save()

            send_deposit_submitted_notification(deposit)

            messages.success(
                request,
                "اطلاعات واریز ثبت شد و در انتظار تأیید ادمین است. "
                f"کد پیگیری سامانه شما: {deposit.ref_code}",
            )
            return redirect("accounts:deposit_detail", ref_code=deposit.ref_code)
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, e)

    return render(
        request,
        "accounts/deposit_pay.html",
        {
            "wallet": wallet,
            "deposit": deposit,
            "form": form,
            "seconds_remaining": deposit.seconds_remaining,
            "amount_display": format_number(deposit.amount),
            "balance_display": format_number(wallet.balance),
        },
    )


@login_required(login_url="accounts:account")
@require_http_methods(["GET", "POST"])
def withdraw_start(request):
    """درخواست برداشت از موجودی نقدی."""
    wallet, _ = Wallet.objects.get_or_create(user=request.user)
    balance = int(wallet.balance)

    if request.method == "POST":
        form = WithdrawRequestForm(request.POST, available_balance=balance)
        if form.is_valid():
            amount = form.cleaned_data["amount"]
            try:
                with transaction.atomic():
                    wallet = Wallet.objects.select_for_update().get(pk=wallet.pk)
                    if int(wallet.balance) < amount:
                        messages.error(request, "موجودی کافی نیست.")
                        return redirect("accounts:withdraw_start")

                    wallet.balance = int(wallet.balance) - amount
                    wallet.save(update_fields=["balance", "updated_at"])

                    withdraw = WalletWithdraw.objects.create(
                        user=request.user,
                        amount=amount,
                        ref_code=generate_withdraw_ref_code(),
                        status=WalletWithdraw.STATUS_PENDING,
                        card_number=form.cleaned_data["card_number"],
                        user_note=form.cleaned_data.get("user_note") or "",
                        balance_held=True,
                    )
            except Exception as exc:
                messages.error(request, f"خطا در ثبت درخواست: {exc}")
                return redirect("accounts:withdraw_start")

            send_withdraw_submitted_notification(withdraw)
            messages.success(
                request,
                "درخواست برداشت ثبت شد و در انتظار بررسی ادمین است. "
                f"کد پیگیری: {withdraw.ref_code}",
            )
            return redirect("accounts:withdraw_detail", ref_code=withdraw.ref_code)
        else:
            for field, errs in form.errors.items():
                for e in errs:
                    messages.error(request, e)
    else:
        form = WithdrawRequestForm(available_balance=balance)

    return render(
        request,
        "accounts/withdraw_start.html",
        {
            "wallet": wallet,
            "form": form,
            "balance_display": format_number(wallet.balance),
            "balance_raw": int(wallet.balance),
        },
    )


@login_required(login_url="accounts:account")
def withdraw_detail(request, ref_code):
    wallet, _ = Wallet.objects.get_or_create(user=request.user)
    withdraw = get_object_or_404(
        WalletWithdraw, ref_code=ref_code, user=request.user
    )
    return render(
        request,
        "accounts/withdraw_result.html",
        {
            "wallet": wallet,
            "withdraw": withdraw,
            "amount_display": format_number(withdraw.amount),
            "balance_display": format_number(wallet.balance),
            "admin_note": (withdraw.admin_note or "").strip(),
            "reviewed_display": format_jalali_datetime(withdraw.reviewed_at),
            "created_display": format_jalali_datetime(withdraw.created_at),
        },
    )
