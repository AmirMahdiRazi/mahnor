"""URL configuration for gold_market project."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from gold.views import latest_gold_price

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", include(("products.urls", "products"), namespace="products")),
    path("", include("pages.urls")),
    path("gold/prices/", latest_gold_price, name="gold_prices"),
    path("order/", include("order.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
