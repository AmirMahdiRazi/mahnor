from django.urls import path

from . import staff_views, views

urlpatterns = [
    path("", views.home, name="home"),
    path("product/<str:code>/", views.product_detail, name="product_detail"),
    # پنل پرسنل — کالا
    path("staff/products/", staff_views.staff_product_list, name="staff_product_list"),
    path(
        "staff/products/new/",
        staff_views.staff_product_create,
        name="staff_product_create",
    ),
    path(
        "staff/products/<int:product_id>/edit/",
        staff_views.staff_product_edit,
        name="staff_product_edit",
    ),
    # پنل پرسنل — دسته
    path("staff/categories/", staff_views.staff_category_list, name="staff_category_list"),
    path(
        "staff/categories/new/",
        staff_views.staff_category_create,
        name="staff_category_create",
    ),
    path(
        "staff/categories/<int:category_id>/edit/",
        staff_views.staff_category_edit,
        name="staff_category_edit",
    ),
]
