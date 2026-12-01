from django.urls import path

from . import views
from . import views_convert
from . import views_gold_to_cash
from . import views_wallet

app_name = "accounts"

urlpatterns = [
    path("", views.account_view, name="account"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("wallet/", views_wallet.wallet_view, name="wallet"),
    path("wallet/deposit/", views.deposit_start, name="deposit_start"),
    path(
        "wallet/deposit/<str:ref_code>/",
        views.deposit_detail,
        name="deposit_detail",
    ),
    path("wallet/withdraw/", views.withdraw_start, name="withdraw_start"),
    path(
        "wallet/withdraw/<str:ref_code>/",
        views.withdraw_detail,
        name="withdraw_detail",
    ),
    path(
        "wallet/withdraw/<str:ref_code>/cancel/",
        views.withdraw_cancel,
        name="withdraw_cancel",
    ),
    path("wallet/convert/", views_convert.convert_start, name="convert_start"),
    path(
        "wallet/convert/<str:ref_code>/",
        views_convert.convert_detail,
        name="convert_detail",
    ),
    path(
        "wallet/convert/<str:ref_code>/cancel/",
        views_convert.convert_cancel,
        name="convert_cancel",
    ),
    path(
        "wallet/gold-to-cash/",
        views_gold_to_cash.gold_to_cash_start,
        name="gold_to_cash_start",
    ),
    path(
        "wallet/gold-to-cash/<str:ref_code>/",
        views_gold_to_cash.gold_to_cash_detail,
        name="gold_to_cash_detail",
    ),
    path(
        "wallet/gold-to-cash/<str:ref_code>/cancel/",
        views_gold_to_cash.gold_to_cash_cancel,
        name="gold_to_cash_cancel",
    ),
]
