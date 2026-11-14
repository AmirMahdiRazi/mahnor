


from django.shortcuts import render, redirect
from django.contrib.auth import login,logout
from .forms import MobileLoginForm, RegisterForm

def login_view(request):
    # if request.user.is_authenticated:
    #     return redirect("home")

    if request.method == "POST":
        form = MobileLoginForm(
            request=request,
            data=request.POST,
        )

        if form.is_valid():
            user = form.user
            login(request, user)

            if request.POST.get("remember_me"):
                request.session.set_expiry(60 * 60 * 24 * 30)
            else:
                request.session.set_expiry(0)

            return redirect("home")
    else:
        form = MobileLoginForm(request=request)

    return render(
        request,
        "accounts/login.html",
        {"form": form},
    )


def account_view(request):

    mode = request.GET.get("mode", "login")

    if request.method == "POST":
        mode = request.POST.get("mode", "login")

        if mode == "register":
            form = RegisterForm(request.POST)

            if form.is_valid():
                print("done")
                user = form.save()
                login(request, user)
                return redirect("home")

        else:
            mode = "login"
            form = MobileLoginForm(
                request=request,
                data=request.POST
            )

            if form.is_valid():
                login(request, form.user)
                return redirect("home")

    else:
        if mode == "register":
            form = RegisterForm()
        else:
            mode = "login"
            form = MobileLoginForm(request=request)

    return render(request, "accounts/login.html", {
        "form": form,
        "mode": mode,
    })



def logout_view(request):
    if request.method == "POST":
        logout(request)

    return redirect("home")