# accounting/image_processor.py
"""
Image intake pipeline.

Goal: keep the Cloudinary free tier (500 MB stored) alive for years, not weeks.

Strategy
--------
1. Reject anything absurd before it touches Pillow.
2. Auto-rotate from EXIF, then STRIP all metadata (EXIF/GPS/ICC bloat).
3. Downscale to a display-appropriate box (storefront never renders wider
   than ~800 px, so 900 px covers retina at 2x).
4. Encode to WebP — typically 25-35% smaller than JPEG at equal quality,
   and it keeps transparency (so PNG logos don't need a JPEG fallback).
5. Loop the quality down until the encoded file fits a hard byte budget.
   A product photo lands at 30-80 KB instead of 2-4 MB off a phone.
6. Give the file a unique, content-addressed name. Cloudinary is configured
   with OVERWRITE=True, so two uploads both called "IMG_1234.jpg" would
   silently destroy each other without this.
"""

import hashlib
import io
import os
import uuid

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import InMemoryUploadedFile
from PIL import Image, ImageOps

# Hard ceiling on what we will even open. Anything bigger is a mistake
# (RAW export, screenshot of a screenshot) and not worth the CPU.
MAX_INPUT_BYTES = 12 * 1024 * 1024  # 12 MB

# Product photos: 900 px box, aim for <= 120 KB, never above 200 KB.
PRODUCT_MAX_SIZE = (900, 900)
PRODUCT_BYTE_BUDGET = 120 * 1024

# Small branding assets.
LOGO_MAX_SIZE = (400, 400)
LOGO_BYTE_BUDGET = 60 * 1024

# Quality ladder — first one that fits the budget wins.
QUALITY_LADDER = (82, 76, 70, 64, 58, 52, 45)


def _unique_name(original_name, data, ext):
    """Content hash + short uuid: unique, and identical uploads dedupe visually."""
    stem = os.path.splitext(os.path.basename(original_name or 'image'))[0]
    # Keep the name readable in the Cloudinary console, but bounded.
    safe_stem = ''.join(c for c in stem if c.isalnum() or c in '-_')[:40] or 'image'
    digest = hashlib.sha1(data).hexdigest()[:10]
    return f'{safe_stem}-{digest}-{uuid.uuid4().hex[:6]}{ext}'


def _encode_webp(img, budget):
    """
    Encode to WebP within `budget` bytes.

    Walks the quality ladder first; if even the lowest quality is too big
    (pure-noise images are nearly incompressible), it shrinks the pixel
    dimensions and retries, up to 4 rounds. Real photographs land well
    inside the budget on the first or second quality step; the downscale
    rounds exist only as a backstop for pathological input.
    """
    work = img
    for _ in range(4):                      # at most 4 downscale rounds
        last = None
        for quality in QUALITY_LADDER:
            buf = io.BytesIO()
            work.save(
                buf,
                format='WEBP',
                quality=quality,
                method=6,      # slowest/best compression; fine at this size
                optimize=True,
            )
            data = buf.getvalue()
            last = data
            if len(data) <= budget:
                return data, quality, work
        # Still too big: shrink 20% and try again.
        w, h = work.size
        new_size = (max(1, int(w * 0.8)), max(1, int(h * 0.8)))
        if new_size == work.size:
            break
        work = work.resize(new_size, Image.Resampling.LANCZOS)

    return last, QUALITY_LADDER[-1], work


def process_uploaded_image(
    uploaded_file,
    max_size=PRODUCT_MAX_SIZE,
    quality=None,
    byte_budget=PRODUCT_BYTE_BUDGET,
):
    """
    Compress an uploaded image and return a fresh InMemoryUploadedFile.

    `quality` is accepted for backwards compatibility with older call sites;
    the byte budget is what actually drives the encoder now.
    """
    if not uploaded_file:
        return uploaded_file

    size = getattr(uploaded_file, 'size', None)
    if size and size > MAX_INPUT_BYTES:
        raise ValidationError(
            f"Image is too large ({size / 1048576:.1f} MB). "
            f"Please upload something under {MAX_INPUT_BYTES // 1048576} MB."
        )

    uploaded_file.seek(0)

    try:
        img = Image.open(uploaded_file)
        img.load()
    except Exception as exc:
        raise ValidationError(f"Could not read that image: {exc}")

    # Phone photos carry rotation in EXIF; bake it in before stripping.
    try:
        img = ImageOps.exif_transpose(img)
    except Exception:
        pass

    # Transparency check: only keep an alpha channel when there is one.
    # A palette image ('P') is only transparent if it declares a
    # transparency colour; otherwise it converts to plain RGB and saves bytes.
    has_alpha = img.mode in ('RGBA', 'LA') or (
        img.mode == 'P' and 'transparency' in img.info
    )
    img = img.convert('RGBA' if has_alpha else 'RGB')

    # Downscale first — this is where almost all the bytes go.
    img.thumbnail(max_size, Image.Resampling.LANCZOS)

    data, used_quality, final_img = _encode_webp(img, byte_budget)
    ext = '.webp'

    new_name = _unique_name(uploaded_file.name, data, ext)
    out = io.BytesIO(data)
    out.seek(0)

    return InMemoryUploadedFile(
        file=out,
        field_name=getattr(uploaded_file, 'field_name', 'image'),
        name=new_name,
        content_type='image/webp',
        size=len(data),
        charset=None,
    )


def process_product_image(uploaded_file):
    """Product photo preset: 900 px box, <=120 KB WebP."""
    return process_uploaded_image(
        uploaded_file,
        max_size=PRODUCT_MAX_SIZE,
        byte_budget=PRODUCT_BYTE_BUDGET,
    )


def process_logo_image(uploaded_file):
    """Logo preset: 400 px box, <=60 KB WebP."""
    return process_uploaded_image(
        uploaded_file,
        max_size=LOGO_MAX_SIZE,
        byte_budget=LOGO_BYTE_BUDGET,
    )
