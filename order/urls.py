from django.urls import path

from . import (
    staff_admin_manage,
    staff_alerts,
    staff_convert,
    staff_gold_to_cash,
    staff_reports,
    staff_user_manage,
    staff_views,
    views,
)

app_name = "order"

urlpatterns = [
    path("cart/", views.cart_view, name="cart"),
    path("cart/add/", views.add_to_cart, name="add_to_cart"),
    path("cart/remove/<int:item_id>/", views.remove_from_cart, name="remove_from_cart"),
    path("cart/clear/", views.clear_cart, name="clear_cart"),
    path("cart/checkout/", views.create_order, name="create_order"),

    path("staff/alerts/", staff_alerts.staff_alerts_poll, name="staff_alerts_poll"),

    path("staff/deposits/", staff_views.staff_deposit_list, name="staff_deposit_list"),
    path("staff/deposits/poll/", staff_views.staff_deposit_poll, name="staff_deposit_poll"),
    path(
        "staff/deposits/<str:ref_code>/",
        staff_views.staff_deposit_detail,
        name="staff_deposit_detail",
    ),
    path(
        "staff/deposits/<str:ref_code>/approve/",
        staff_views.staff_approve_deposit,
        name="staff_approve_deposit",
    ),
    path(
        "staff/deposits/<str:ref_code>/reject/",
        staff_views.staff_reject_deposit,
        name="staff_reject_deposit",
    ),

    path("staff/withdrawals/poll/", staff_views.staff_withdraw_poll, name="staff_withdraw_poll"),
    path(
        "staff/withdrawals/<str:ref_code>/",
        staff_views.staff_withdraw_detail,
        name="staff_withdraw_detail",
    ),
    path(
        "staff/withdrawals/<str:ref_code>/approve/",
        staff_views.staff_approve_withdraw,
        name="staff_approve_withdraw",
    ),
    path(
        "staff/withdrawals/<str:ref_code>/reject/",
        staff_views.staff_reject_withdraw,
        name="staff_reject_withdraw",
    ),

    path("staff/converts/", staff_convert.staff_convert_list, name="staff_convert_list"),
    path("staff/converts/poll/", staff_convert.staff_convert_poll, name="staff_convert_poll"),
    path(
        "staff/converts/<str:ref_code>/",
        staff_convert.staff_convert_detail,
        name="staff_convert_detail",
    ),
    path(
        "staff/converts/<str:ref_code>/approve/",
        staff_convert.staff_approve_convert,
        name="staff_approve_convert",
    ),
    path(
        "staff/converts/<str:ref_code>/reject/",
        staff_convert.staff_reject_convert,
        name="staff_reject_convert",
    ),

    path(
        "staff/gold-to-cash/",
        staff_gold_to_cash.staff_gold_to_cash_list,
        name="staff_gold_to_cash_list",
    ),
    path(
        "staff/gold-to-cash/poll/",
        staff_gold_to_cash.staff_gold_to_cash_poll,
        name="staff_gold_to_cash_poll",
    ),
    path(
        "staff/gold-to-cash/<str:ref_code>/",
        staff_gold_to_cash.staff_gold_to_cash_detail,
        name="staff_gold_to_cash_detail",
    ),
    path(
        "staff/gold-to-cash/<str:ref_code>/approve/",
        staff_gold_to_cash.staff_approve_gold_to_cash,
        name="staff_approve_gold_to_cash",
    ),
    path(
        "staff/gold-to-cash/<str:ref_code>/reject/",
        staff_gold_to_cash.staff_reject_gold_to_cash,
        name="staff_reject_gold_to_cash",
    ),

    path("staff/settings/", staff_convert.staff_site_settings, name="staff_site_settings"),
    path("staff/gallery-info/", staff_convert.staff_gallery_info, name="staff_gallery_info"),

    path("staff/users/", staff_views.staff_user_list, name="staff_user_list"),
    path("staff/users/<int:user_id>/", staff_user_manage.staff_user_detail, name="staff_user_detail"),
    path(
        "staff/users/<int:user_id>/password/",
        staff_user_manage.staff_user_set_password,
        name="staff_user_set_password",
    ),
    path(
        "staff/users/<int:user_id>/balance/",
        staff_user_manage.staff_user_set_balance,
        name="staff_user_set_balance",
    ),
    path(
        "staff/users/<int:user_id>/request-balance/",
        staff_user_manage.staff_user_request_balance,
        name="staff_user_request_balance",
    ),
    path(
        "staff/users/<int:user_id>/lock/",
        staff_user_manage.staff_user_lock,
        name="staff_user_lock",
    ),
    path(
        "staff/users/<int:user_id>/unlock/",
        staff_user_manage.staff_user_unlock,
        name="staff_user_unlock",
    ),

    path("staff/admins/", staff_admin_manage.staff_admin_list, name="staff_admin_list"),
    path("staff/admins/create/", staff_admin_manage.staff_admin_create, name="staff_admin_create"),
    path(
        "staff/admins/<int:user_id>/toggle/",
        staff_admin_manage.staff_admin_toggle_active,
        name="staff_admin_toggle",
    ),
    path(
        "staff/balance-requests/",
        staff_admin_manage.staff_balance_requests,
        name="staff_balance_requests",
    ),
    path(
        "staff/balance-requests/<int:req_id>/approve/",
        staff_admin_manage.staff_balance_request_approve,
        name="staff_balance_request_approve",
    ),
    path(
        "staff/balance-requests/<int:req_id>/reject/",
        staff_admin_manage.staff_balance_request_reject,
        name="staff_balance_request_reject",
    ),

    path("staff/reports/", staff_reports.staff_reports, name="staff_reports"),

    path("staff/", staff_views.staff_order_list, name="staff_order_list"),
    path("staff/poll/", staff_views.staff_order_poll, name="staff_order_poll"),
    path("staff/<str:tracking_code>/", staff_views.staff_order_detail, name="staff_order_detail"),
    path(
        "staff/<str:tracking_code>/confirm/",
        staff_views.staff_confirm_order,
        name="staff_confirm_order",
    ),
    path(
        "staff/<str:tracking_code>/deliver/",
        staff_views.staff_deliver_order,
        name="staff_deliver_order",
    ),
    path(
        "staff/<str:tracking_code>/cancel/",
        staff_views.staff_cancel_order,
        name="staff_cancel_order",
    ),

    path("", views.order_list, name="order_list"),
    path("<int:order_id>/", views.order_detail, name="order_detail"),
    path("<int:order_id>/cancel/", views.cancel_order, name="cancel_order"),
]
