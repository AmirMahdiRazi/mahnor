# این قطعه را داخل urls.py اصلی پروژه یا urls.py اپ اضافه کن

from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("product/<str:code>/", views.product_detail, name="product_detail"),
]
