#!/usr/bin/env python3
"""
Scraper: downloads public-domain books from Project Gutenberg, cleans them,
splits them into chapters, and builds a searchable knowledge base.

Output:
  data/knowledge.json  -- passages: [{book, author, chapter, text, score}]
  data/index.json      -- {skippedRecords: [...], topics: [...]}   (run report)

Usage:
  python scraper.py                # process all books in config/books.json
  python scraper.py --id 132       # process a single book
  python scraper.py --file book.txt --title "Book" --author "Name"
                                   # ingest a local text file instead of downloading
"""
import json
import re
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "config" / "books.json"
DATA = ROOT / "data"
GUTENBERG_URLS = [
    "https://www.gutenberg.org/cache/epub/{id}/pg{id}.txt",
    "https://www.gutenberg.org/files/{id}/{id}-0.txt",
    "https://www.gutenberg.org/files/{id}/{id}.txt",
]
HEADERS = {"User-Agent": "BookKnowledgeBot/1.0 (personal study tool)"}
MIN_PARAGRAPH_LEN = 120  # ignore fragments / page numbers

# Words that mark "lesson-like" content for quote ranking
KEY_WORDS = [
    "think", "thought", "mind", "success", "money", "wealth", "rich",
    "habit", "learn", "wisdom", "discipline", "action", "patient",
    "fear", "courage", "rule", "principle", "achieve", "master",
]


def fetch_book(gutenberg_id: int) -> str | None:
    for url in GUTENBERG_URLS:
        try:
            r = requests.get(url.format(id=gutenberg_id), headers=HEADERS, timeout=30)
            if r.ok and len(r.text) > 5000:
                return r.text
        except requests.RequestException as e:
            print(f"  ! {url} failed: {e}")
        time.sleep(1.5)  # be polite to the mirror
    return None


def strip_gutenberg_boilerplate(text: str) -> str:
    m = re.search(r"\*\*\* ?START OF (THE|THIS) PROJECT GUTENBERG EBOOK.*?\*\*\*", text, re.I)
    if m:
        text = text[m.end():]
    m = re.search(r"\*\*\* ?END OF (THE|THIS) PROJECT GUTENBERG EBOOK", text, re.I)
    if m:
        text = text[:m.start()]
    return text.strip()


CHAPTER_RE = re.compile(
    r"^\s*((CHAPTER|Chapter)\s+[IVXLC\d]+.*|PART\s+(ONE|TWO|THREE|I|II|III|IV|V).*)$",
    re.M,
)


def split_chapters(text: str) -> list[tuple[str, str]]:
    """Return [(chapter_title, chapter_text)]. Falls back to one big chapter."""
    marks = list(CHAPTER_RE.finditer(text))
    if len(marks) < 2:
        return [("Full text", text)]
    chapters = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        title = m.group(0).strip()[:80]
        chapters.append((title, text[m.end():end]))
    return chapters


def paragraphs(chapter_text: str) -> list[str]:
    paras = re.split(r"\n\s*\n", chapter_text)
    return [re.sub(r"\s+", " ", p).strip()
            for p in paras if len(p.strip()) >= MIN_PARAGRAPH_LEN]


def lesson_score(p: str) -> float:
    """Cheap heuristic for quotable, lesson-like paragraphs."""
    words = [w.strip(".,;:!?\"'") for w in p.lower().split()]
    hits = sum(1 for w in words if w in KEY_WORDS)
    imperative = bool(re.match(r"^(do|be|keep|never|always|learn|think|act|don't|let)\b", p, re.I))
    return hits * 2 + (3 if imperative else 0) + min(len(words) / 60, 2)


def process_book(book: dict, skipped: list) -> list[dict]:
    gid, title, author = book["gutenberg_id"], book["title"], book["author"]
    print(f"-> {title} (#{gid}) by {author}")
    raw = fetch_book(gid)
    if raw is None:
        skipped.append({"source": f"gutenberg:{gid}", "title": title,
                        "reason": "download failed or blocked"})
        return []
    text = strip_gutenberg_boilerplate(raw)
    passages = []
    for ch_title, ch_text in split_chapters(text):
        for p in paragraphs(ch_text):
            passages.append({"book": title, "author": author,
                             "chapter": ch_title, "text": p,
                             "score": round(lesson_score(p), 2)})
    print(f"   {len(passages)} passages")
    return passages


def main() -> None:
    only_id = None
    if "--id" in sys.argv:
        only_id = int(sys.argv[sys.argv.index("--id") + 1])

    books = json.loads(CONFIG.read_text())["books"]
    if only_id:
        books = [b for b in books if b["gutenberg_id"] == only_id]

    # Local-file ingestion: python scraper.py --file book.txt --title T --author A
    if "--file" in sys.argv:
        path = Path(sys.argv[sys.argv.index("--file") + 1])
        title = sys.argv[sys.argv.index("--title") + 1] if "--title" in sys.argv else path.stem
        author = sys.argv[sys.argv.index("--author") + 1] if "--author" in sys.argv else "Unknown"
        DATA.mkdir(exist_ok=True)
        text = strip_gutenberg_boilerplate(path.read_text(encoding="utf-8", errors="ignore"))
        passages = []
        for ch_title, ch_text in split_chapters(text):
            for p in paragraphs(ch_text):
                passages.append({"book": title, "author": author,
                                 "chapter": ch_title, "text": p,
                                 "score": round(lesson_score(p), 2)})
        kb_path = DATA / "knowledge.json"
        old = json.loads(kb_path.read_text()) if kb_path.exists() else []
        merged = {}
        for p in old + passages:
            merged[p["book"] + p["text"][:80]] = p
        kb_path.write_text(json.dumps(list(merged.values()), ensure_ascii=False, indent=1))
        topics = sorted({p["book"] for p in merged.values()})
        (DATA / "index.json").write_text(json.dumps(
            {"skippedRecords": [], "topics": topics}, ensure_ascii=False, indent=1))
        print(f"Ingested {len(passages)} passages from {title}. "
              f"Knowledge base now {len(merged)} passages, {len(topics)} books.")
        return

    DATA.mkdir(exist_ok=True)
    all_passages, skipped = [], []
    for book in books:
        all_passages.extend(process_book(book, skipped))

    kb_path = DATA / "knowledge.json"
    old = json.loads(kb_path.read_text()) if kb_path.exists() else []
    merged = {}
    for p in old + all_passages:
        merged[p["book"] + p["text"][:80]] = p

    kb_path.write_text(json.dumps(list(merged.values()), ensure_ascii=False, indent=1))

    # Run report: same schema as the empty index.json this project started from
    topics = sorted({p["book"] for p in merged.values()})
    (DATA / "index.json").write_text(json.dumps(
        {"skippedRecords": skipped, "topics": topics}, ensure_ascii=False, indent=1))

    print(f"\nKnowledge base: {len(merged)} passages, {len(topics)} books")
    for s in skipped:
        print(f"  SKIPPED {s['title']}: {s['reason']}")


if __name__ == "__main__":
    main()
