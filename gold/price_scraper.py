"""
اسکریپت مستقل برای تست اسکرپ قیمت (CLI).
منطق اصلی پروداکشن در gold.tasks.fetch_gold_prices است.

توجه: سایت منبع قیمت را به تومان می‌دهد؛
در پروداکشن با ضریب ۱۰ به ریال تبدیل می‌شود.
"""
import requests
from bs4 import BeautifulSoup

url = "https://gheymat.live/gold/geram18/"

products = {
    "طلا ۱۸ عیار": "/gold/geram18/",
    "سکه امامی": "/coin/emami/",
    "سکه بهار آزادی": "/coin/bahar-azadi/",
}

TOMAN_TO_RIAL = 10


def main():
    response = requests.get(
        url,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=20,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    translation = str.maketrans(
        "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
        "01234567890123456789",
    )

    for name, path in products.items():
        link = soup.find("a", href=path)
        if link is None:
            print(name, ": Link not found")
            continue

        price_span = link.select_one(
            "span.inline-flex.items-baseline.gap-1 > span"
        )
        if price_span is None:
            print(name, ": Price not found")
            continue

        price_text = price_span.get_text(strip=True)
        price_toman = int(
            price_text.translate(translation)
            .replace(",", "")
            .replace("٬", "")
        )
        price_rial = price_toman * TOMAN_TO_RIAL
        print(f"{name}: {price_toman:,} تومان  =  {price_rial:,} ریال")


if __name__ == "__main__":
    main()
