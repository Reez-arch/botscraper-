#!/usr/bin/env python3
"""Lightweight TF-IDF search over the knowledge base. No dependencies."""
import json
import math
import re
from collections import Counter
from pathlib import Path

KB_PATH = Path(__file__).resolve().parent / "data" / "knowledge.json"

TOKEN_RE = re.compile(r"[a-z']+")


def load_kb() -> list[dict]:
    return json.loads(KB_PATH.read_text())


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


_SUFFIXES = ["ationally", "ational", "ations", "ation", "ities", "ements", "ements",
             "ments", "ment", "ness", "ings", "ing", "ies", "edly", "ed", "es", "ly", "s"]


def _stem(word: str) -> str:
    for suf in _SUFFIXES:
        if word.endswith(suf) and len(word) - len(suf) >= 4:
            return word[:-len(suf)]
    return word


class Searcher:
    def __init__(self, kb: list[dict]):
        self.docs = kb
        self.doc_tokens = [[_stem(t) for t in tokenize(d["text"])] for d in kb]
        self.doc_counts = [Counter(t) for t in self.doc_tokens]
        n = len(kb) or 1
        df = Counter()
        for counts in self.doc_counts:
            df.update(counts.keys())
        self.idf = {t: math.log((n + 1) / (c + 1)) + 1 for t, c in df.items()}

    @staticmethod
    def _matches(doc_term: str, query_term: str) -> bool:
        """Stems are pre-applied; match exact or shared prefix (>=4 chars)."""
        if doc_term == query_term:
            return True
        short, long = sorted((doc_term, query_term), key=len)
        return len(short) >= 4 and long.startswith(short)

    def search(self, query: str, top: int = 5) -> list[tuple[dict, float]]:
        q = Counter(_stem(t) for t in tokenize(query))
        if not q:
            return []
        scored = []
        for doc, counts in zip(self.docs, self.doc_counts):
            score = 0.0
            for term, qcount in q.items():
                for t, c in counts.items():
                    if self._matches(t, term):
                        tf = c / (len(counts) or 1)
                        score += tf * self.idf[t] * min(qcount, 3)
            # small boost for lesson-like paragraphs
            score += doc.get("score", 0) / 50
            if score > 0:
                scored.append((doc, round(score, 4)))
        scored.sort(key=lambda x: -x[1])
        return scored[:top]


def format_hit(doc: dict, score: float) -> str:
    snippet = doc["text"][:600] + ("..." if len(doc["text"]) > 600 else "")
    return (f"\U0001F4D6 *{doc['book']}* — {doc['author']}\n"
            f"\U0001F4C4 {doc['chapter']}\n\n{snippet}\n"
            f"\U0001F3AF relevance: {score}")
