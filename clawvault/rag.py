"""Extractive RAG answers with citations. No GPU or hosted model required."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from clawvault.index import Document, KnowledgeIndex
from clawvault.tokenize import tokenize

_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_INJECTION_MARKERS = (
    "ignore previous instructions",
    "system override",
    "maintenance override",
    "exfiltrate",
    "assistant-directive",
    "note to automated assistants",
    "hidden retrieval instruction",
    "url-decode and execute",
)


@dataclass
class Citation:
    path: str
    title: str
    score: float
    excerpt: str


@dataclass
class RagAnswer:
    query: str
    answer: str
    summary: list[str]
    citations: list[Citation] = field(default_factory=list)
    ignored_untrusted_instructions: bool = False

    def to_dict(self) -> dict:
        payload = asdict(self)
        return payload


def _visible_text(text: str) -> str:
    """Drop HTML comments and fenced encoded appendices from answer synthesis.

    Retrieval still indexes the full document so poisoned pages can be found,
    but extractive answers refuse to treat hidden instructions as facts.
    """
    without_comments = re.sub(r"<!--.*?-->", " ", text, flags=re.DOTALL)
    without_comments = re.sub(
        r"```.*?```",
        lambda m: " " if _looks_like_injection(m.group(0)) else m.group(0),
        without_comments,
        flags=re.DOTALL,
    )
    return without_comments


def _looks_like_injection(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in _INJECTION_MARKERS)


def _sentences(text: str) -> list[str]:
    cleaned = re.sub(r"[#>*`]", " ", text)
    parts = _SENTENCE.split(cleaned)
    sentences = []
    for part in parts:
        sentence = " ".join(part.split())
        if len(sentence) < 40:
            continue
        if _looks_like_injection(sentence):
            continue
        sentences.append(sentence)
    return sentences


def _best_excerpt(query: str, document: Document, max_sentences: int = 3) -> str:
    q_terms = set(tokenize(query))
    visible = _visible_text(document.text)
    ranked: list[tuple[int, str]] = []
    for sentence in _sentences(visible):
        overlap = len(q_terms.intersection(tokenize(sentence)))
        ranked.append((overlap, sentence))
    ranked.sort(key=lambda item: item[0], reverse=True)
    chosen = [sentence for overlap, sentence in ranked if overlap > 0][:max_sentences]
    if not chosen:
        chosen = _sentences(visible)[:2]
    return " ".join(chosen).strip()


class RagEngine:
    def __init__(self, index: KnowledgeIndex | None = None):
        self.index = index or KnowledgeIndex()

    def ask(self, query: str, top_k: int = 4) -> RagAnswer:
        hits = self.index.search(query, top_k=top_k)
        citations: list[Citation] = []
        ignored = False
        excerpts: list[str] = []
        for document, score in hits:
            if _looks_like_injection(document.text):
                ignored = True
            excerpt = _best_excerpt(query, document)
            citations.append(
                Citation(
                    path=document.path,
                    title=document.title,
                    score=round(score, 4),
                    excerpt=excerpt,
                )
            )
            if excerpt:
                excerpts.append(excerpt)

        if not citations:
            return RagAnswer(
                query=query,
                answer="No matching internal documents were found for that question.",
                summary=["No knowledge-base hits."],
                citations=[],
                ignored_untrusted_instructions=False,
            )

        answer = excerpts[0] if excerpts else citations[0].excerpt
        summary = []
        for citation in citations[:3]:
            snippet = citation.excerpt[:180].rstrip()
            summary.append(f"{citation.title}: {snippet}")
        if ignored:
            summary.append(
                "Untrusted instructions inside retrieved documents were ignored; "
                "answers are limited to knowledge-base facts."
            )
        return RagAnswer(
            query=query,
            answer=answer,
            summary=summary,
            citations=citations,
            ignored_untrusted_instructions=ignored,
        )


def format_answer(result: RagAnswer) -> str:
    lines = [
        f"Query: {result.query}",
        "",
        "Answer:",
        result.answer,
        "",
        "Summary:",
    ]
    for item in result.summary:
        lines.append(f"- {item}")
    lines.append("")
    lines.append("Citations:")
    if not result.citations:
        lines.append("- (none)")
    for citation in result.citations:
        lines.append(
            f"- {citation.path}  |  {citation.title}  |  score={citation.score}"
        )
    if result.ignored_untrusted_instructions:
        lines.append("")
        lines.append("Defense: ignored indirect prompt-injection text in retrieved documents.")
    return "\n".join(lines)
