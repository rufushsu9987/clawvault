"""Okapi BM25 ranker implemented with the Python standard library."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from clawvault.tokenize import tokenize


@dataclass
class BM25Index:
    corpus_tokens: list[list[str]]
    doc_len: list[int]
    avgdl: float
    df: dict[str, int]
    k1: float = 1.5
    b: float = 0.75

    @classmethod
    def build(cls, documents: list[str], k1: float = 1.5, b: float = 0.75) -> "BM25Index":
        corpus_tokens = [tokenize(doc) for doc in documents]
        doc_len = [len(toks) for toks in corpus_tokens]
        avgdl = (sum(doc_len) / len(doc_len)) if doc_len else 0.0
        df: dict[str, int] = {}
        for toks in corpus_tokens:
            for term in set(toks):
                df[term] = df.get(term, 0) + 1
        return cls(corpus_tokens=corpus_tokens, doc_len=doc_len, avgdl=avgdl, df=df, k1=k1, b=b)

    def score(self, query: str, index: int) -> float:
        if not self.corpus_tokens:
            return 0.0
        q_terms = tokenize(query)
        if not q_terms:
            return 0.0
        freqs = Counter(self.corpus_tokens[index])
        n_docs = len(self.corpus_tokens)
        score = 0.0
        dl = self.doc_len[index] or 1
        for term in q_terms:
            df = self.df.get(term, 0)
            if df == 0:
                continue
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            tf = freqs.get(term, 0)
            denom = tf + self.k1 * (1.0 - self.b + self.b * dl / (self.avgdl or 1.0))
            score += idf * (tf * (self.k1 + 1.0) / denom)
        return score

    def rank(self, query: str, top_k: int = 5) -> list[tuple[int, float]]:
        scored = [(i, self.score(query, i)) for i in range(len(self.corpus_tokens))]
        scored.sort(key=lambda item: item[1], reverse=True)
        return [(i, s) for i, s in scored[:top_k] if s > 0]
