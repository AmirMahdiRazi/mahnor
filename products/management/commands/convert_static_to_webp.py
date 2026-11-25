"""
تبدیل عکس‌های static باقی‌مانده (jpg/png) به WebP و حذف نسخهٔ قدیمی.

اجرا:
  python manage.py convert_static_to_webp
  python manage.py convert_static_to_webp --keep-original
"""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from products.image_utils import path_to_webp

EXTENSIONS = {".jpg", ".jpeg", ".png"}


class Command(BaseCommand):
    help = "Convert static gallery/login images to WebP and remove originals"

    def add_arguments(self, parser):
        parser.add_argument(
            "--keep-original",
            action="store_true",
            help="Keep jpg/png after creating webp",
        )
        parser.add_argument(
            "--quality",
            type=int,
            default=82,
            help="WebP quality 1-100 (default 82)",
        )

    def handle(self, *args, **options):
        keep = options["keep_original"]
        quality = options["quality"]
        base = Path(settings.BASE_DIR) / "static"
        roots = [
            base / "gallery" / "img",
            base / "accounts" / "images",
        ]

        converted = 0
        skipped = 0
        for root in roots:
            if not root.is_dir():
                self.stdout.write(self.style.WARNING(f"missing: {root}"))
                continue
            for path in sorted(root.rglob("*")):
                if not path.is_file():
                    continue
                if path.suffix.lower() not in EXTENSIONS:
                    continue
                dest = path.with_suffix(".webp")
                # اگر webp هم‌نام از قبل هست و جدیدتر/موجود است، فقط اصل را پاک کن
                if dest.exists() and dest.stat().st_size > 0:
                    self.stdout.write(f"already has webp: {path.name}")
                    if not keep:
                        path.unlink()
                        self.stdout.write(self.style.SUCCESS(f"  deleted original {path.name}"))
                    skipped += 1
                    continue
                try:
                    path_to_webp(
                        path,
                        dest,
                        quality=quality,
                        delete_source=not keep,
                    )
                    converted += 1
                    self.stdout.write(
                        self.style.SUCCESS(f"converted {path.name} → {dest.name}")
                    )
                except Exception as exc:
                    self.stdout.write(self.style.ERROR(f"fail {path}: {exc}"))

        self.stdout.write(
            self.style.SUCCESS(f"done. converted={converted} skipped={skipped}")
        )
