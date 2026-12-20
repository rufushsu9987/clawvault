"""Lightweight tokenizer for offline BM25 retrieval."""

from __future__ import annotations

import re

_TOKEN = re.compile(r"[a-z0-9][a-z0-9_\-]{1,}", re.IGNORECASE)

STOPWORDS = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "of",
    "to",
    "in",
    "on",
    "for",
    "is",
    "are",
    "be",
    "as",
    "by",
    "at",
    "from",
    "with",
    "that",
    "this",
    "it",
    "if",
    "not",
    "do",
    "does",
    "how",
    "what",
    "when",
    "who",
    "why",
    "can",
    "should",
    "must",
    "into",
    "than",
    "then",
    "also",
    "any",
    "all",
}


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for match in _TOKEN.finditer(text.lower()):
        token = match.group(0)
        if token in STOPWORDS:
            continue
        tokens.append(token)
    return tokens
