"""Build PDFs and images from text (needs pymupdf and pillow, both in the worker image)."""

import io
import textwrap

import pymupdf
from PIL import Image, ImageDraw, ImageFont


def text_pdf(pages: list[str]) -> bytes:
    document = pymupdf.open()
    for content in pages:
        document.new_page().insert_textbox((50, 50, 545, 800), content, fontsize=11)
    data: bytes = document.tobytes(deflate=True, no_new_id=True)
    return data


def scanned_image(content: str) -> bytes:
    """A PNG that looks like a scan: only OCR can read it."""
    lines = textwrap.wrap(content, width=48)
    image = Image.new("L", (1600, 120 + 70 * len(lines)), 250)
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=48)
    for number, line in enumerate(lines):
        draw.text((60, 60 + 70 * number), line, font=font, fill=20)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
