from functools import lru_cache
from pathlib import Path
from threading import Lock

import pymupdf as fitz

MAX_SEARCHABLE_PAGES = 200
PDF_LOCK = Lock()


def validate_pdf(path: Path) -> None:
    with PDF_LOCK, fitz.open(path) as pdf:
        if not pdf.is_pdf or pdf.needs_pass or not pdf.page_count:
            raise ValueError("Unreadable PDF.")


@lru_cache(maxsize=32)
def parse_pdf(path: Path, modified_at: int, size: int) -> tuple[tuple[int, str], ...]:
    """Extract bounded, page-numbered excerpts from a locally stored manual."""
    excerpts = []
    with PDF_LOCK, fitz.open(path) as pdf:
        if not pdf.is_pdf or pdf.needs_pass:
            return ()
        for index in range(min(pdf.page_count, MAX_SEARCHABLE_PAGES)):
            paragraphs = pdf[index].get_text("blocks")
            for block in paragraphs[:100]:
                if block[6] != 0:
                    continue
                words = block[4][:12_000].split()
                for start in range(0, len(words), 80):
                    excerpts.append((index + 1, " ".join(words[start:start + 100])))
    return tuple(excerpts)
