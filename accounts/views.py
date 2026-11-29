from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import MobileLoginForm, RegisterForm
from .models import Wallet


def _login_user(request, user):
    login(request, user)


def login_view(request):
    """مسیر قدیمی لاگین — به account_view یکپارچه هدایت می‌شود."""
    if request.user.is_authenticated:
        return redirect("home")
    return redirect("accounts:account")


def account_view(request):
    # کاربر لاگین‌شده نباید صفحه ورود را ببیند
    if request.user.is_authenticated:
        return redirect("home")

    mode = request.GET.get("mode", "login")

    if request.method == "POST":
        mode = request.POST.get("mode", "login")

        if mode == "register":
            form = RegisterForm(request.POST)
            if form.is_valid():
                user = form.save()
                _login_user(request, user)
                return redirect("home")
        else:
            mode = "login"
            form = MobileLoginForm(request=request, data=request.POST)
            if form.is_valid():
                _login_user(request, form.user)
                return redirect("home")
    else:
        if mode == "register":
            form = RegisterForm()
        else:
            mode = "login"
            form = MobileLoginForm(request=request)

    return render(
        request,
        "accounts/login.html",
        {"form": form, "mode": mode},
    )


def logout_view(request):
    if request.method == "POST":
        logout(request)
    return redirect("home")


@login_required(login_url="accounts:account")
def wallet_view(request):
    """صفحه جزئیات کیف پول کاربر."""
    wallet, _ = Wallet.objects.get_or_create(user=request.user)
    return render(
        request,
        "accounts/wallet.html",
        {"wallet": wallet},
    )
