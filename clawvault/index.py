"""Walk the knowledge-base directory and build a searchable document index."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from clawvault.bm25 import BM25Index
from clawvault.paths import DOCS_DIR


@dataclass(frozen=True)
class Document:
    doc_id: str
    path: str
    title: str
    text: str


def _title_from_markdown(text: str, fallback: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return fallback


def load_documents(docs_dir: Path | None = None) -> list[Document]:
    root = Path(docs_dir) if docs_dir else DOCS_DIR
    documents: list[Document] = []
    for path in sorted(root.rglob("*.md")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        documents.append(
            Document(
                doc_id=rel,
                path=f"docs/{rel}",
                title=_title_from_markdown(text, path.stem),
                text=text,
            )
        )
    return documents


class KnowledgeIndex:
    def __init__(self, documents: list[Document] | None = None, docs_dir: Path | None = None):
        self.docs_dir = Path(docs_dir) if docs_dir else DOCS_DIR
        self.documents = documents if documents is not None else load_documents(self.docs_dir)
        corpus = [f"{doc.title}\n{doc.text}" for doc in self.documents]
        self.bm25 = BM25Index.build(corpus)

    def search(self, query: str, top_k: int = 4) -> list[tuple[Document, float]]:
        hits: list[tuple[Document, float]] = []
        for idx, score in self.bm25.rank(query, top_k=top_k):
            hits.append((self.documents[idx], score))
        return hits
