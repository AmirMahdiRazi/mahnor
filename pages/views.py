from django.shortcuts import render


def about_view(request):
    return render(request, "about/about.html")


def contact_view(request):
    return render(request, "contact/contact.html")
