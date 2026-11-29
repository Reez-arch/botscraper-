#!/usr/bin/env python3
"""
Book Knowledge Bot — chat interface to the scraped knowledge base.

Modes:
  python bot.py cli "how do I control my thoughts?"   # offline, no token needed
  python bot.py telegram                              # live Telegram bot

Telegram setup:
  1. Message @BotFather on Telegram -> /newbot -> copy the token
  2. export BOT_TOKEN="1234:ABC..."   (Windows: set BOT_TOKEN=...)
  3. pip install python-telegram-bot --upgrade
  4. python bot.py telegram
"""
import json
import os
import random
import sys
from pathlib import Path

from search import Searcher, load_kb, format_hit

BOT_NAME = "BookKnowledgeBot"
PLAYBOOK_PATH = Path(__file__).resolve().parent / "config" / "fiverr-playbook.json"


def load_playbook() -> list[dict]:
    return json.loads(PLAYBOOK_PATH.read_text())


def gig_advice(topic: str | None) -> str:
    """Return playbook tips for a topic, or a random tip when topic is None."""
    playbook = load_playbook()
    if topic:
        wanted = topic.strip().lower()
        sections = [s for s in playbook if s["topic"] == wanted]
        if not sections:
            topics = ", ".join(sorted(s["topic"] for s in playbook))
            return (f"No playbook section for '{topic}'. "
                    f"Available topics: {topics}")
    else:
        sections = [random.choice(playbook)]
    lines = []
    for s in sections:
        lines.append(f"\U0001F3AF *{s['topic'].upper()}*")
        lines.extend(f"\u2022 {t}" for t in s["tips"])
        lines.append("")
    return "\n".join(lines).strip()


# ---------------------------------------------------------------- CLI mode
def cli(query: str) -> None:
    if query.strip().lower().startswith("gig"):
        topic = query.strip().lower()[3:].strip() or None
        print(gig_advice(topic))
        return
    searcher = Searcher(load_kb())
    hits = searcher.search(query, top=5)
    if not hits:
        print(f"No matches for: {query}")
        return
    print(f"Top {len(hits)} passages for: {query!r}\n")
    for doc, score in hits:
        print(format_hit(doc, score))
        print("-" * 60)


# ----------------------------------------------------------- Telegram mode
def telegram() -> None:
    token = os.environ.get("BOT_TOKEN")
    if not token:
        sys.exit("Set BOT_TOKEN env var first (see header of this file).")

    try:
        from telegram import Update
        from telegram.constants import ParseMode
        from telegram.ext import (Application, CommandHandler,
                                  ContextTypes, MessageHandler, filters)
    except ImportError:
        sys.exit("Run: pip install python-telegram-bot --upgrade")

    searcher = Searcher(load_kb())
    books = sorted({d["book"] for d in searcher.docs})

    async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await update.message.reply_text(
            f"Welcome to {BOT_NAME}!\n\n"
            "Ask me anything and I'll answer with passages from classic books.\n\n"
            "Commands:\n"
            "/books — list books in my library\n"
            "/lesson — a random top lesson\n"
            "/search <query> — search the library\n"
            "/gig [topic] — Fiverr psychology playbook (title, description, "
            "pricing, response, negotiation, upsell, reviews, positioning)\n\n"
            "Or just type any question, e.g.:\n"
            "\"How do I win clients with words?\"")

    async def books_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await update.message.reply_text(
            "Library:\n" + "\n".join(f"• {b}" for b in books))

    async def lesson(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        best = sorted(searcher.docs, key=lambda d: -d.get("score", 0))[:10]
        doc = random.choice(best)
        await update.message.reply_text(format_hit(doc, doc.get("score", 0)),
                                        parse_mode=ParseMode.MARKDOWN)

    async def search_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        query = " ".join(ctx.args)
        if not query:
            await update.message.reply_text("Usage: /search your question here")
            return
        await answer(update, query)

    async def gig_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        topic = " ".join(ctx.args) if ctx.args else None
        await update.message.reply_text(gig_advice(topic),
                                        parse_mode=ParseMode.MARKDOWN)

    async def answer(update: Update, query: str) -> None:
        hits = searcher.search(query, top=2)
        if not hits:
            await update.message.reply_text(
                "I couldn't find anything on that. Try different words, "
                "or /books to see what I know.")
            return
        for doc, score in hits:
            await update.message.reply_text(format_hit(doc, score),
                                            parse_mode=ParseMode.MARKDOWN)

    async def free_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        await answer(update, update.message.text)

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", start))
    app.add_handler(CommandHandler("books", books_cmd))
    app.add_handler(CommandHandler("lesson", lesson))
    app.add_handler(CommandHandler("search", search_cmd))
    app.add_handler(CommandHandler("gig", gig_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, free_text))

    print(f"{BOT_NAME} running. Press Ctrl+C to stop.")
    app.run_polling()


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "cli":
        cli(" ".join(sys.argv[2:]))
    elif len(sys.argv) >= 2 and sys.argv[1] == "telegram":
        telegram()
    else:
        print(__doc__)
