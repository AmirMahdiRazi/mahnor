
import logging
import requests

from bs4 import BeautifulSoup
from celery import shared_task

from .models import GoldPrice

from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger(__name__)



def update_gold_cache(record):
    start = timezone.localtime().replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    baseline = (
        GoldPrice.objects.filter(created_at__lt=start)
        .order_by("-created_at", "-pk")
        .first()
    )

    if baseline is None:
        baseline = (
            GoldPrice.objects.filter(created_at__gte=start)
            .exclude(pk=record.pk)
            .order_by("created_at", "pk")
            .first()
        )

    def calculate_change(current, previous):
        if previous in (None, 0):
            return None

        return round((current - previous) * 100 / previous, 3)

    def pack(field):
        current = getattr(record, field)
        earlier = getattr(baseline, field) if baseline else None

        return {
            "value": current,
            "change": calculate_change(current, earlier),
        }

    data = {
        "gold_18": pack("gold_18"),
        "coin_emami": pack("coin_emami"),
        "coin_azadi": pack("coin_azadi"),
        "updated_at": record.created_at.isoformat(),
    }

    cache.set("latest_gold_price", data, timeout=45)



@shared_task(
    autoretry_for=(
        requests.exceptions.Timeout,
        requests.exceptions.ConnectionError,
    ),
    retry_kwargs={"max_retries": 3},
    retry_backoff=10,
    retry_backoff_max=60,
    retry_jitter=True,
)
def fetch_gold_prices():

    try:
        url = "https://gheymat.live/gold/geram18/"

        products = {
            "gold_18": "/gold/geram18/",
            "coin_emami": "/coin/emami/",
            "coin_azadi": "/coin/bahar-azadi/",
        }

        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=20
        )

        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        translation = str.maketrans(
            "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
            "01234567890123456789"
        )

        prices = {}

        for field, path in products.items():

            link = soup.find("a", href=path)

            if link is None:
                raise ValueError(f"Link not found: {path}")

            price_span = link.select_one(
                "span.inline-flex.items-baseline.gap-1 > span"
            )

            if price_span is None:
                raise ValueError(f"Price not found: {field}")

            price_text = price_span.get_text(strip=True)

            price = int(
                price_text.translate(translation)
                .replace(",", "")
                .replace("٬", "")
            )

            prices[field] = price

        record = GoldPrice.objects.create(**prices)

        update_gold_cache(record)

        logger.info("Gold prices saved successfully: %s", prices)

        return "Gold prices saved successfully"

    except requests.exceptions.RequestException:
        logger.exception("Error connecting to gold price website")
        raise

    except ValueError:
        logger.exception("Error extracting gold prices")
        raise

    except Exception:
        logger.exception("Unexpected error in gold price task")
        raise


