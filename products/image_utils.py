"""
تبدیل تصویر به WebP با حفظ کیفیت قابل‌قبول و کاهش حجم.
"""
from __future__ import annotations

import io
from pathlib import Path

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

# کیفیت WebP: ۸۲ تعادل خوب حجم/کیفیت برای گالری
WEBP_QUALITY = 82
# حداکثر ضلع بلندتر — برای ویترین محصول کافی است
MAX_EDGE = 1600


def _prepare_rgb(img: Image.Image) -> Image.Image:
    """EXIF orient + تبدیل به حالت مناسب WebP."""
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA"):
        return img.convert("RGBA")
    if img.mode == "P":
        return img.convert("RGBA")
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def _resize_if_needed(img: Image.Image, max_edge: int = MAX_EDGE) -> Image.Image:
    w, h = img.size
    longest = max(w, h)
    if longest <= max_edge:
        return img
    scale = max_edge / float(longest)
    new_size = (max(1, int(w * scale)), max(1, int(h * scale)))
    return img.resize(new_size, Image.Resampling.LANCZOS)


def image_file_to_webp_content(
    uploaded_file,
    *,
    quality: int = WEBP_QUALITY,
    max_edge: int = MAX_EDGE,
    basename: str | None = None,
) -> ContentFile:
    """
    فایل آپلود‌شده را به ContentFile با پسوند .webp تبدیل می‌کند.
    """
    uploaded_file.seek(0)
    with Image.open(uploaded_file) as img:
        img = _prepare_rgb(img)
        img = _resize_if_needed(img, max_edge=max_edge)
        buf = io.BytesIO()
        save_kw: dict = {"format": "WEBP", "quality": quality, "method": 6}
        if img.mode == "RGBA":
            save_kw["lossless"] = False
        img.save(buf, **save_kw)

    data = buf.getvalue()
    name = basename or getattr(uploaded_file, "name", "image")
    stem = Path(name).stem or "image"
    # فقط کاراکترهای امن برای نام فایل
    safe_stem = "".join(c if c.isalnum() or c in "-_" else "-" for c in stem)[:80] or "image"
    return ContentFile(data, name=f"{safe_stem}.webp")


def path_to_webp(
    src_path: Path,
    dest_path: Path | None = None,
    *,
    quality: int = WEBP_QUALITY,
    max_edge: int = MAX_EDGE,
    delete_source: bool = False,
) -> Path:
    """
    فایل روی دیسک را به WebP تبدیل می‌کند.
    """
    src_path = Path(src_path)
    if dest_path is None:
        dest_path = src_path.with_suffix(".webp")
    else:
        dest_path = Path(dest_path)

    with Image.open(src_path) as img:
        img = _prepare_rgb(img)
        img = _resize_if_needed(img, max_edge=max_edge)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(dest_path, format="WEBP", quality=quality, method=6)

    if delete_source and src_path.resolve() != dest_path.resolve() and src_path.exists():
        src_path.unlink()

    return dest_path
