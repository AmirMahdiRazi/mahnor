from django.contrib.auth import login, logout
from django.shortcuts import redirect, render

from .forms import MobileLoginForm, RegisterForm


def _apply_session_expiry(request):
    if request.POST.get("remember_me"):
        request.session.set_expiry(60 * 60 * 24 * 30)
    else:
        request.session.set_expiry(0)


def _login_user(request, user, *, handle_remember=False):
    login(request, user)
    if handle_remember:
        _apply_session_expiry(request)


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
                _login_user(request, form.user, handle_remember=True)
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
