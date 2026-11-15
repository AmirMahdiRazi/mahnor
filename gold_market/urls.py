"""
URL configuration for gold_market project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.shortcuts import render

from gold.views import latest_gold_price
from django.conf import settings
from django.conf.urls.static import static

def about_view(request):
    return render(request, "about/about.html")
def contact_view(request):
    return render(request, "contact/contact.html")
def product_view(request):
    return render(request, "product/product.html")



urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("",include("products.urls")),
    path("about-us/",about_view,name="about-us"),
    path("contact/",contact_view,name="contact"),
    path("product/",product_view,name="product"),
    path("gold/prices/", latest_gold_price, name="gold_prices"),
    path("order/", include("order.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)