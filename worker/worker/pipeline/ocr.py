"""Tesseract OCR for images and scanned pages."""

import pytesseract
from PIL import Image

from worker.pipeline.errors import PermanentError

MAX_PIXELS = 40_000_000  # guards against decompression bombs
Image.MAX_IMAGE_PIXELS = MAX_PIXELS


def ocr_image(image: Image.Image, language: str, timeout: float = 120) -> str:
    if image.width * image.height > MAX_PIXELS:
        raise PermanentError("image_too_large")
    return str(pytesseract.image_to_string(image, lang=language, timeout=timeout))
