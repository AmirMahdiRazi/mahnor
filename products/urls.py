from django.urls import path

from . import staff_views, views

app_name = "products"

urlpatterns = [
    path("", views.home, name="home"),
    path("product/<str:code>/", views.product_detail, name="product_detail"),
    # پنل پرسنل — مدیریت کالا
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
]
