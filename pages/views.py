from django.shortcuts import render

from accounts.site_settings import get_site_settings


def about_view(request):
    settings_obj = get_site_settings()
    return render(
        request,
        "about/about.html",
        {
            "gallery": settings_obj,
            "gallery_phone": settings_obj.gallery_phone or "",
            "gallery_address": settings_obj.gallery_address or "",
            "about_us": settings_obj.about_us or "",
            "gallery_image": settings_obj.gallery_image,
        },
    )


def contact_view(request):
    settings_obj = get_site_settings()
    return render(
        request,
        "contact/contact.html",
        {
            "gallery": settings_obj,
            "gallery_phone": settings_obj.gallery_phone or "",
            "gallery_address": settings_obj.gallery_address or "",
            "about_us": settings_obj.about_us or "",
            "gallery_image": settings_obj.gallery_image,
        },
    )
