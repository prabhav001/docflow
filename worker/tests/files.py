"""Small documents generated on the fly, so no binary fixtures are committed."""

import io

import pymupdf
from PIL import Image, ImageDraw, ImageFont


def text_pdf(pages: list[str], **save: object) -> bytes:
    document = pymupdf.open()
    for content in pages:
        document.new_page().insert_textbox((50, 50, 550, 800), content, fontsize=12)
    return bytes(document.tobytes(**save))


def encrypted_pdf() -> bytes:
    return text_pdf(["secret"], encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="u", owner_pw="o")


def text_image(content: str, fmt: str = "PNG") -> bytes:
    image = Image.new("L", (1400, 300), 255)
    ImageDraw.Draw(image).text((40, 110), content, font=ImageFont.load_default(size=64), fill=0)
    buffer = io.BytesIO()
    image.save(buffer, format=fmt)
    return buffer.getvalue()


def scanned_pdf(content: str) -> bytes:
    """A PDF whose only content is a picture of text."""
    document = pymupdf.open()
    page = document.new_page(width=700, height=150)
    page.insert_image(page.rect, stream=text_image(content))
    return bytes(document.tobytes())
