from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from accounts.convert_service import approve_convert, reject_convert
from accounts.jalali import format_jalali_datetime, format_number
from accounts.models import WalletConvert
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
        WalletConvert.objects.select_related("user"), ref_code=ref_code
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
        approve_convert(convert, admin_note=note)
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
        reject_convert(convert, admin_note=note)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("order:staff_convert_detail", ref_code=ref_code)
    messages.success(
        request,
        f"تبدیل {convert.ref_code} رد شد و مبلغ به موجودی نقدی برگشت.",
    )
    return redirect("order:staff_convert_list")


@staff_member_required
def staff_site_settings(request):
    obj = get_site_settings()
    if request.method == "POST":
        try:
            fee = request.POST.get("convert_fee_percent", "").strip().replace(",", ".")
            mn = (
                request.POST.get("convert_min_rial", "")
                .strip()
                .replace(",", "")
                .replace("٬", "")
            )
            g2c_fee = (
                request.POST.get("gold_to_cash_fee_percent", "")
                .strip()
                .replace(",", ".")
            )
            g2c_min = (
                request.POST.get("gold_to_cash_min_rial", "")
                .strip()
                .replace(",", "")
                .replace("٬", "")
            )
            obj.convert_fee_percent = fee
            obj.convert_min_rial = int(mn)
            obj.gold_to_cash_fee_percent = g2c_fee
            obj.gold_to_cash_min_rial = int(g2c_min)
            obj.full_clean()
            obj.save()
            messages.success(request, "تنظیمات ذخیره شد.")
            return redirect("order:staff_site_settings")
        except Exception as exc:
            messages.error(request, f"خطا در ذخیره: {exc}")
    return render(
        request,
        "order/staff/site_settings.html",
        {
            "settings_obj": obj,
            "fee_display": str(obj.convert_fee_percent),
            "min_display": format_number(obj.convert_min_rial),
            "g2c_fee_display": str(obj.gold_to_cash_fee_percent),
            "g2c_min_display": format_number(obj.gold_to_cash_min_rial),
        },
    )
