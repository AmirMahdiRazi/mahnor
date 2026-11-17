from django.urls import path

from . import views

urlpatterns = [
    path("about-us/", views.about_view, name="about-us"),
    path("contact/", views.contact_view, name="contact"),
]
