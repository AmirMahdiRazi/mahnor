"""تبدیل تاریخ شمسی ↔ میلادی بدون وابستگی خارجی."""
from __future__ import annotations

from datetime import date, datetime, time
from django.utils import timezone


def _div(a: int, b: int) -> int:
    return a // b


def jalali_to_gregorian(jy: int, jm: int, jd: int) -> date:
    """تبدیل سال/ماه/روز شمسی به date میلادی."""
    jy -= 979
    jm -= 1
    jd -= 1
    j_day_no = 365 * jy + _div(jy, 33) * 8 + _div((jy % 33) + 3, 4)
    for i in range(jm):
        j_day_no += 31 if i < 6 else 30
    j_day_no += jd

    g_day_no = j_day_no + 79

    gy = 1600 + 400 * _div(g_day_no, 146097)
    g_day_no = g_day_no % 146097

    leap = True
    if g_day_no >= 36525:
        g_day_no -= 1
        gy += 100 * _div(g_day_no, 36524)
        g_day_no = g_day_no % 36524
        if g_day_no >= 365:
            g_day_no += 1
        else:
            leap = False

    gy += 4 * _div(g_day_no, 1461)
    g_day_no %= 1461

    if g_day_no >= 366:
        leap = False
        g_day_no -= 1
        gy += _div(g_day_no, 365)
        g_day_no = g_day_no % 365

    gd = g_day_no + 1
    sal_a = [0, 31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 0
    for i in range(1, 13):
        v = sal_a[i]
        if gd <= v:
            gm = i
            break
        gd -= v

    return date(gy, gm, gd)


def gregorian_to_jalali(g: date) -> tuple[int, int, int]:
    """تبدیل date میلادی به (سال، ماه، روز) شمسی."""
    gy, gm, gd = g.year, g.month, g.day
    g_day_no = (
        365 * (gy - 1600)
        + _div(gy - 1600 + 3, 4)
        - _div(gy - 1600 + 99, 100)
        + _div(gy - 1600 + 399, 400)
    )
    for i in range(1, gm):
        g_day_no += [0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][i]
    if gm > 2 and ((gy % 4 == 0 and gy % 100 != 0) or (gy % 400 == 0)):
        g_day_no += 1
    g_day_no += gd - 1

    j_day_no = g_day_no - 79
    j_np = _div(j_day_no, 12053)
    j_day_no %= 12053
    jy = 979 + 33 * j_np + 4 * _div(j_day_no, 1461)
    j_day_no %= 1461
    if j_day_no >= 366:
        jy += _div(j_day_no - 1, 365)
        j_day_no = (j_day_no - 1) % 365

    jm = 0
    for i in range(1, 13):
        ml = 31 if i <= 6 else 30
        if i == 12 and j_day_no < 30:
            ml = 29 if (jy % 33) % 4 != 1 else 30
        if j_day_no < ml:
            jm = i
            jd = j_day_no + 1
            break
        j_day_no -= ml
    else:
        jm, jd = 12, j_day_no + 1

    return jy, jm, jd


def format_jalali_datetime(dt) -> str:
    """نمایش تاریخ‌زمان به صورت ۱۴۰۳/۰۹/۰۸ ۱۴:۳۰"""
    if dt is None:
        return "—"
    if timezone.is_aware(dt):
        dt = timezone.localtime(dt)
    jy, jm, jd = gregorian_to_jalali(dt.date())
    return f"{jy:04d}/{jm:02d}/{jd:02d} {dt.strftime('%H:%M')}"


def current_jalali_date_time() -> tuple[str, str]:
    """تاریخ و ساعت فعلی به صورت شمسی: ('1403/09/08', '14:30')."""
    now = timezone.localtime(timezone.now())
    jy, jm, jd = gregorian_to_jalali(now.date())
    return f"{jy:04d}/{jm:02d}/{jd:02d}", now.strftime("%H:%M")


def _to_english_digits(s: str) -> str:
    """تبدیل ارقام فارسی/عربی به انگلیسی."""
    if not s:
        return s
    trans = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    return s.translate(trans)


def parse_jalali_date_time(date_str: str, time_str: str) -> datetime:
    """
    پارس تاریخ شمسی و ساعت (پشتیبانی از ارقام فارسی).
    date_str: 1403/9/8 یا ۱۴۰۳/۰۹/۰۸
    time_str: 14:30 یا ۱۴:۳۰
    """
    date_str = _to_english_digits((date_str or "").strip()).replace("-", "/").replace(".", "/")
    time_str = _to_english_digits((time_str or "").strip())

    parts = [p for p in date_str.split("/") if p]
    if len(parts) != 3:
        raise ValueError("فرمت تاریخ باید سال/ماه/روز باشد، مثلاً 1403/09/08")

    try:
        jy, jm, jd = int(parts[0]), int(parts[1]), int(parts[2])
    except ValueError as exc:
        raise ValueError("تاریخ باید فقط عدد باشد، مثلاً 1403/09/08") from exc

    if not (1300 <= jy <= 1500 and 1 <= jm <= 12 and 1 <= jd <= 31):
        raise ValueError("تاریخ شمسی معتبر نیست")

    tparts = time_str.replace(".", ":").split(":")
    if len(tparts) < 2:
        raise ValueError("فرمت ساعت باید ساعت:دقیقه باشد، مثلاً 14:30")
    try:
        hour, minute = int(tparts[0]), int(tparts[1])
    except ValueError as exc:
        raise ValueError("ساعت باید فقط عدد باشد، مثلاً 14:30") from exc
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("ساعت معتبر نیست")

    g = jalali_to_gregorian(jy, jm, jd)
    naive = datetime.combine(g, time(hour, minute))
    if timezone.is_naive(naive):
        return timezone.make_aware(naive, timezone.get_current_timezone())
    return naive


def format_toman(amount) -> str:
    """۵۰۰٬۰۰۰ تومان"""
    try:
        return f"{int(amount):,}".replace(",", "٬") + " تومان"
    except (TypeError, ValueError):
        return str(amount)


def format_number(amount) -> str:
    """۵۰۰٬۰۰۰"""
    try:
        return f"{int(amount):,}".replace(",", "٬")
    except (TypeError, ValueError):
        return str(amount)
