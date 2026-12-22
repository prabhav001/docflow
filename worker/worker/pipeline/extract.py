"""Turn a file into one string of text per page, using OCR where needed."""

import hashlib
import time
import warnings
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps, UnidentifiedImageError

from worker.pipeline.errors import PermanentError
from worker.pipeline.ocr import MAX_PIXELS, ocr_image

MAGIC = {
    "application/pdf": b"%PDF-",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
}


def verify_file(path: Path, content_type: str, sha256: str) -> None:
    """Trust neither the file extension nor anything the client declared."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        head = handle.read(8)
        digest.update(head)
        while block := handle.read(1024 * 1024):
            digest.update(block)
    magic = MAGIC.get(content_type)
    if magic is None or not head.startswith(magic):
        raise PermanentError("type_mismatch")
    if digest.hexdigest() != sha256:
        raise PermanentError("checksum_mismatch")


def clean(text: str) -> str:
    # NUL cannot be stored in Postgres; private-use characters mark search matches.
    return text.replace("\x00", "").replace("\ue000", "").replace("\ue001", "")


def _check_deadline(deadline: float | None) -> None:
    if deadline is not None and time.monotonic() > deadline:
        raise PermanentError("processing_timeout")


def _render(page: "pymupdf.Page", dpi: int) -> Image.Image:
    # Very large page boxes are rendered at a lower resolution instead of exhausting memory.
    inches = (page.rect.width / 72) * (page.rect.height / 72)
    if inches > 0:
        dpi = min(dpi, int((MAX_PIXELS / inches) ** 0.5))
    pixmap = page.get_pixmap(dpi=max(dpi, 36), colorspace=pymupdf.csGRAY, alpha=False)
    return Image.frombytes("L", (pixmap.width, pixmap.height), pixmap.samples)


def extract_pdf(
    path: Path,
    max_pages: int,
    dpi: int,
    language: str,
    min_chars: int,
    deadline: float | None = None,
) -> list[str]:
    try:
        document = pymupdf.open(path, filetype="pdf")
    except Exception as exc:
        raise PermanentError("corrupt_file") from exc
    with document:
        if document.needs_pass or document.is_encrypted:
            raise PermanentError("encrypted_pdf")
        if document.page_count == 0:
            raise PermanentError("corrupt_file")
        if document.page_count > max_pages:
            raise PermanentError("too_many_pages")
        pages: list[str] = []
        for index in range(document.page_count):
            _check_deadline(deadline)
            try:
                page = document[index]
                text = page.get_text("text", sort=True)
                if len(text.strip()) < min_chars:
                    recognised = ocr_image(_render(page, dpi), language)
                    if len(recognised.strip()) > len(text.strip()):
                        text = recognised
            except PermanentError:
                raise
            except pymupdf.FileDataError as exc:
                raise PermanentError("corrupt_file") from exc
            pages.append(clean(text))
        return pages


def extract_image(path: Path, language: str) -> list[str]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as image:
                upright = ImageOps.exif_transpose(image).convert("L")
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise PermanentError("image_too_large") from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise PermanentError("corrupt_file") from exc
    return [clean(ocr_image(upright, language))]
