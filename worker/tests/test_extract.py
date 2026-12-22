import hashlib
from pathlib import Path

import pytest

from tests.files import encrypted_pdf, scanned_pdf, text_image, text_pdf
from worker.pipeline.errors import PermanentError
from worker.pipeline.extract import clean, extract_image, extract_pdf, verify_file


def write(tmp_path: Path, data: bytes) -> Path:
    path = tmp_path / "original"
    path.write_bytes(data)
    return path


def extract(path: Path, max_pages: int = 500) -> list[str]:
    return extract_pdf(path, max_pages, dpi=200, language="eng", min_chars=20)


def code_of(action) -> str:  # type: ignore[no-untyped-def]
    with pytest.raises(PermanentError) as error:
        action()
    return error.value.code


def test_text_pdf_keeps_page_order(tmp_path):
    path = write(tmp_path, text_pdf(["alpha page content here ok", "beta page content here ok"]))
    pages = extract(path)
    assert "alpha" in pages[0] and "beta" in pages[1]


def test_scanned_page_is_ocred(tmp_path):
    [page] = extract(write(tmp_path, scanned_pdf("Invoice total overdue")))
    assert "invoice" in page.lower() and "overdue" in page.lower()


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
def test_images_are_ocred(tmp_path, fmt):
    [page] = extract_image(write(tmp_path, text_image("Warranty certificate", fmt)), "eng")
    assert "warranty" in page.lower()


def test_bad_files_are_permanent_errors(tmp_path):
    assert code_of(lambda: extract(write(tmp_path, b"%PDF-1.7 garbage"))) == "corrupt_file"
    assert code_of(lambda: extract(write(tmp_path, encrypted_pdf()))) == "encrypted_pdf"
    three = write(tmp_path, text_pdf(["a", "b", "c"]))
    assert code_of(lambda: extract(three, max_pages=2)) == "too_many_pages"
    broken = write(tmp_path, b"\x89PNG\r\n\x1a\nnot really")
    assert code_of(lambda: extract_image(broken, "eng")) == "corrupt_file"


def test_verify_file_checks_magic_bytes_and_checksum(tmp_path):
    data = text_pdf(["x"])
    path = write(tmp_path, data)
    digest = hashlib.sha256(data).hexdigest()
    verify_file(path, "application/pdf", digest)
    assert code_of(lambda: verify_file(path, "image/png", digest)) == "type_mismatch"
    assert code_of(lambda: verify_file(path, "application/pdf", "0" * 64)) == "checksum_mismatch"


def test_clean_removes_characters_the_database_and_search_reserve():
    assert clean("a\x00b\ue000c\ue001d") == "abcd"
