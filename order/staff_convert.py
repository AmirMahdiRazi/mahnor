from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from accounts.convert_service import approve_convert, reject_convert
from accounts.jalali import format_jalali_datetime, format_number
from accounts.models import WalletConvert
from accounts.permissions import owner_required
from accounts.site_settings import get_site_settings


def _convert_counts():
    row = WalletConvert.objects.aggregate(
        pending=Count("id", filter=Q(status=WalletConvert.STATUS_PENDING)),
        reviewed=Count(
            "id",
            filter=Q(
                status__in=[
                    WalletConvert.STATUS_APPROVED,
                    WalletConvert.STATUS_REJECTED,
                ]
            ),
        ),
    )
    return {"pending": row["pending"] or 0, "reviewed": row["reviewed"] or 0}


def _search_converts(qs, q: str):
    q = (q or "").strip()
    if not q:
        return qs
    return qs.filter(
        Q(ref_code__startswith=q)
        | Q(user__mobile__startswith=q)
        | Q(user__first_name__istartswith=q)
        | Q(user__last_name__istartswith=q)
    )


@staff_member_required
def staff_convert_list(request):
    tab = request.GET.get("tab", "pending")
    q = request.GET.get("q", "").strip()
    qs = WalletConvert.objects.select_related("user").order_by("-created_at")
    if tab == "reviewed":
        qs = qs.filter(
            status__in=[WalletConvert.STATUS_APPROVED, WalletConvert.STATUS_REJECTED]
        )
    else:
        tab = "pending"
        qs = qs.filter(status=WalletConvert.STATUS_PENDING)
    qs = _search_converts(qs, q)
    converts = []
    for c in qs[:100]:
        converts.append(
            {
                "obj": c,
                "amount_display": format_number(c.amount_rial),
                "grams_display": f"{c.gold_grams:.3f}",
                "submitted_display": format_jalali_datetime(c.created_at),
            }
        )
    latest_id = converts[0]["obj"].pk if converts else 0
    ctx = {
        "converts": converts,
        "tab": tab,
        "q": q,
        "kind": "convert",
        "counts": _convert_counts(),
        "latest_id": latest_id,
    }
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return render(request, "order/staff/partials/convert_results.html", ctx)
    return render(request, "order/staff/convert_list.html", ctx)


@staff_member_required
@require_GET
def staff_convert_poll(request):
    counts = _convert_counts()
    latest = (
        WalletConvert.objects.filter(status=WalletConvert.STATUS_PENDING)
        .order_by("-created_at")
        .values_list("id", flat=True)
        .first()
    )
    return JsonResponse({"counts": counts, "latest_id": latest or 0})


@staff_member_required
def staff_convert_detail(request, ref_code):
    convert = get_object_or_404(
        WalletConvert.objects.select_related("user", "reviewed_by"), ref_code=ref_code
    )
    return render(
        request,
        "order/staff/convert_detail.html",
        {
            "convert": convert,
            "amount_display": format_number(convert.amount_rial),
            "fee_display": format_number(convert.fee_rial),
            "net_display": format_number(convert.net_rial),
            "rate_display": format_number(convert.gold_price_per_gram),
            "grams_display": f"{convert.gold_grams:.3f}",
            "created_display": format_jalali_datetime(convert.created_at),
            "reviewed_display": format_jalali_datetime(convert.reviewed_at),
        },
    )


@staff_member_required
@require_POST
def staff_approve_convert(request, ref_code):
    convert = get_object_or_404(WalletConvert, ref_code=ref_code)
    note = (request.POST.get("admin_note") or "").strip()
    try:
        approve_convert(convert, admin_note=note, reviewed_by=request.user)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("order:staff_convert_detail", ref_code=ref_code)
    messages.success(
        request,
        f"تبدیل {convert.ref_code} تأیید شد و طلای آب‌شده به کیف پول اضافه شد.",
    )
    return redirect("order:staff_convert_list")


@staff_member_required
@require_POST
def staff_reject_convert(request, ref_code):
    convert = get_object_or_404(WalletConvert, ref_code=ref_code)
    note = (request.POST.get("admin_note") or "").strip()
    try:
        reject_convert(convert, admin_note=note, reviewed_by=request.user)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("order:staff_convert_detail", ref_code=ref_code)
    messages.success(
        request,
        f"تبدیل {convert.ref_code} رد شد و مبلغ به موجودی نقدی برگشت.",
    )
    return redirect("order:staff_convert_list")


def _parse_percent(raw: str, field_errors: dict, key: str):
    text = (raw or "").strip().replace(",", ".").replace("٬", "")
    if not text:
        field_errors[key] = "این فیلد را پر کنید."
        return None
    try:
        val = Decimal(text)
    except (InvalidOperation, ValueError):
        field_errors[key] = "عدد معتبر وارد کنید."
        return None
    if val < 0:
        field_errors[key] = "کارمزد نمی‌تواند منفی باشد."
        return None
    if val > 100:
        field_errors[key] = "کارمزد نمی‌تواند بیشتر از ۱۰۰٪ باشد."
        return None
    return val


def _parse_min_rial(raw: str, field_errors: dict, key: str):
    text = (raw or "").strip().replace(",", "").replace("٬", "").replace(" ", "")
    if not text:
        field_errors[key] = "این فیلد را پر کنید."
        return None
    if not text.isdigit():
        field_errors[key] = "فقط عدد صحیح وارد کنید."
        return None
    val = int(text)
    if val < 0:
        field_errors[key] = "حداقل نمی‌تواند منفی باشد."
        return None
    return val


@owner_required
def staff_site_settings(request):
    """تنظیمات کارمزد و حداقل — فقط صاحب گالری."""
    obj = get_site_settings()
    field_errors = {}
    fee_display = str(obj.convert_fee_percent)
    min_raw = str(obj.convert_min_rial)
    g2c_fee_display = str(obj.gold_to_cash_fee_percent)
    g2c_min_raw = str(obj.gold_to_cash_min_rial)

    if request.method == "POST":
        fee_display = request.POST.get("convert_fee_percent", fee_display)
        min_raw = request.POST.get("convert_min_rial", min_raw)
        g2c_fee_display = request.POST.get("gold_to_cash_fee_percent", g2c_fee_display)
        g2c_min_raw = request.POST.get("gold_to_cash_min_rial", g2c_min_raw)

        fee = _parse_percent(fee_display, field_errors, "convert_fee_percent")
        mn = _parse_min_rial(min_raw, field_errors, "convert_min_rial")
        g2c_fee = _parse_percent(g2c_fee_display, field_errors, "gold_to_cash_fee_percent")
        g2c_min = _parse_min_rial(g2c_min_raw, field_errors, "gold_to_cash_min_rial")

        if not field_errors:
            obj.convert_fee_percent = fee
            obj.convert_min_rial = mn
            obj.gold_to_cash_fee_percent = g2c_fee
            obj.gold_to_cash_min_rial = g2c_min
            obj.save(
                update_fields=[
                    "convert_fee_percent",
                    "convert_min_rial",
                    "gold_to_cash_fee_percent",
                    "gold_to_cash_min_rial",
                    "updated_at",
                ]
            )
            messages.success(request, "تنظیمات کارمزد ذخیره شد.")
            return redirect("order:staff_site_settings")

    return render(
        request,
        "order/staff/site_settings.html",
        {
            "settings_obj": obj,
            "fee_display": fee_display,
            "min_display": min_raw,
            "g2c_fee_display": g2c_fee_display,
            "g2c_min_display": g2c_min_raw,
            "field_errors": field_errors,
            "is_owner": True,
        },
    )


@owner_required
def staff_gallery_info(request):
    """شماره تماس، آدرس، درباره ما و تصویر — فقط صاحب گالری."""
    obj = get_site_settings()
    gallery_phone = obj.gallery_phone or ""
    gallery_address = obj.gallery_address or ""
    about_us = obj.about_us or ""

    if request.method == "POST":
        gallery_phone = (request.POST.get("gallery_phone") or "").strip()
        gallery_address = (request.POST.get("gallery_address") or "").strip()
        about_us = (request.POST.get("about_us") or "").strip()
        obj.gallery_phone = gallery_phone
        obj.gallery_address = gallery_address
        obj.about_us = about_us

        clear_image = request.POST.get("clear_gallery_image") == "1"
        uploaded = request.FILES.get("gallery_image")
        if clear_image and obj.gallery_image:
            obj.gallery_image.delete(save=False)
            obj.gallery_image = None
        elif uploaded:
            obj.gallery_image = uploaded

        obj.save()
        messages.success(request, "اطلاعات گالری ذخیره شد.")
        return redirect("order:staff_gallery_info")

    return render(
        request,
        "order/staff/gallery_info.html",
        {
            "gallery_phone": gallery_phone,
            "gallery_address": gallery_address,
            "about_us": about_us,
            "gallery_image": obj.gallery_image,
            "is_owner": True,
        },
    )
