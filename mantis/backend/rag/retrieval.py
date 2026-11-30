import logging
import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from models import Document
from rag.parser import parse_pdf
from storage import uploaded_path

STOP_WORDS = set("are can could did does for from have how that the this was what when where which will with would you your".split())


def keywords(text: str) -> set[str]:
    return {word for word in re.findall(r"[^\W_]+", text.casefold()) if len(word) > 2 and word not in STOP_WORDS}


@dataclass(frozen=True)
class Excerpt:
    name: str
    page: int
    text: str
    file_path: str

    def __str__(self) -> str:
        return f"{self.name}, page {self.page}\n{self.text}"


def search_documents(db: Session, query: str, product_id: int, n_results: int = 4) -> list[Excerpt]:
    terms = keywords(query)
    if not terms:
        return []

    candidates = []
    manuals = db.query(Document).filter_by(product_id=product_id, file_type="pdf").order_by(Document.id)
    for manual in manuals:
        path = uploaded_path(manual.file_path)
        if not path:
            continue
        try:
            stat = path.stat()
            for page, text in parse_pdf(path, stat.st_mtime_ns, stat.st_size):
                score = len(terms & keywords(text))
                if score:
                    candidates.append((score, Excerpt(manual.file_name, page, text, manual.file_path)))
        except (OSError, RuntimeError, ValueError):
            logging.warning("Could not read support manual %s", manual.id)

    candidates.sort(key=lambda candidate: candidate[0], reverse=True)
    return [excerpt for _, excerpt in candidates[:n_results]]
