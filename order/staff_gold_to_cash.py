from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from accounts.gold_to_cash_service import approve_gold_to_cash, reject_gold_to_cash
from accounts.jalali import format_jalali_datetime, format_number
from accounts.models import WalletGoldToCash


def _g2c_counts():
    row = WalletGoldToCash.objects.aggregate(
        pending=Count("id", filter=Q(status=WalletGoldToCash.STATUS_PENDING)),
        reviewed=Count(
            "id",
            filter=Q(
                status__in=[
                    WalletGoldToCash.STATUS_APPROVED,
                    WalletGoldToCash.STATUS_REJECTED,
                ]
            ),
        ),
    )
    return {"pending": row["pending"] or 0, "reviewed": row["reviewed"] or 0}


def _search(qs, q: str):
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
def staff_gold_to_cash_list(request):
    tab = request.GET.get("tab", "pending")
    q = request.GET.get("q", "").strip()
    qs = WalletGoldToCash.objects.select_related("user").order_by("-created_at")
    if tab == "reviewed":
        qs = qs.filter(
            status__in=[
                WalletGoldToCash.STATUS_APPROVED,
                WalletGoldToCash.STATUS_REJECTED,
            ]
        )
    else:
        tab = "pending"
        qs = qs.filter(status=WalletGoldToCash.STATUS_PENDING)
    qs = _search(qs, q)
    rows = []
    for r in qs[:100]:
        rows.append(
            {
                "obj": r,
                "grams_display": f"{r.gold_grams:.3f}",
                "gross_display": format_number(r.gross_rial),
                "net_display": format_number(r.net_rial),
                "submitted_display": format_jalali_datetime(r.created_at),
            }
        )
    latest_id = rows[0]["obj"].pk if rows else 0
    ctx = {
        "rows": rows,
        "tab": tab,
        "q": q,
        "kind": "gold_to_cash",
        "counts": _g2c_counts(),
        "latest_id": latest_id,
    }
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return render(request, "order/staff/partials/gold_to_cash_results.html", ctx)
    return render(request, "order/staff/gold_to_cash_list.html", ctx)


@staff_member_required
@require_GET
def staff_gold_to_cash_poll(request):
    counts = _g2c_counts()
    latest = (
        WalletGoldToCash.objects.filter(status=WalletGoldToCash.STATUS_PENDING)
        .order_by("-created_at")
        .values_list("id", flat=True)
        .first()
    )
    return JsonResponse({"counts": counts, "latest_id": latest or 0})


@staff_member_required
def staff_gold_to_cash_detail(request, ref_code):
    row = get_object_or_404(
        WalletGoldToCash.objects.select_related("user", "reviewed_by"), ref_code=ref_code
    )
    return render(
        request,
        "order/staff/gold_to_cash_detail.html",
        {
            "row": row,
            "grams_display": f"{row.gold_grams:.3f}",
            "gross_display": format_number(row.gross_rial),
            "fee_display": format_number(row.fee_rial),
            "net_display": format_number(row.net_rial),
            "rate_display": format_number(row.gold_price_per_gram),
            "created_display": format_jalali_datetime(row.created_at),
            "reviewed_display": format_jalali_datetime(row.reviewed_at),
        },
    )


@staff_member_required
@require_POST
def staff_approve_gold_to_cash(request, ref_code):
    row = get_object_or_404(WalletGoldToCash, ref_code=ref_code)
    note = (request.POST.get("admin_note") or "").strip()
    try:
        approve_gold_to_cash(row, admin_note=note, reviewed_by=request.user)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("order:staff_gold_to_cash_detail", ref_code=ref_code)
    messages.success(
        request,
        f"تبدیل طلا→نقد {row.ref_code} تأیید شد و مبلغ خالص به کیف پول اضافه شد.",
    )
    return redirect("order:staff_gold_to_cash_list")


@staff_member_required
@require_POST
def staff_reject_gold_to_cash(request, ref_code):
    row = get_object_or_404(WalletGoldToCash, ref_code=ref_code)
    note = (request.POST.get("admin_note") or "").strip()
    try:
        reject_gold_to_cash(row, admin_note=note, reviewed_by=request.user)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("order:staff_gold_to_cash_detail", ref_code=ref_code)
    messages.success(
        request,
        f"تبدیل طلا→نقد {row.ref_code} رد شد و گرم به موجودی طلا برگشت.",
    )
    return redirect("order:staff_gold_to_cash_list")
