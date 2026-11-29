# Book Knowledge Bot

A bot that scrapes knowledge from books by famous authors (public-domain
classics from Project Gutenberg) and answers your questions with passages
from them.

```
book-knowledge-bot/
├── config/books.json     # which books to scrape (edit to add more)
├── scraper.py            # downloads books -> data/knowledge.json
├── search.py             # TF-IDF search engine (zero dependencies)
├── bot.py                # CLI mode + Telegram bot mode
└── data/
    ├── knowledge.json    # the knowledge base (seeded with samples)
    └── index.json        # run report {skippedRecords, topics}
```

## Quick start (no Telegram token needed)

```bash
cd book-knowledge-bot
python3 bot.py cli "how do I control my thoughts?"
python3 bot.py cli "know yourself and your enemy"
```

## Scrape the full books

```bash
pip install requests
python3 scraper.py            # all books in config/books.json
python3 scraper.py --id 132   # just The Art of War
```

This replaces the seed samples with thousands of real passages and writes a
run report to `data/index.json` (same `{skippedRecords, topics}` schema as
your original index.json — skipped books land in `skippedRecords`).

Got a book as a local text file (e.g. Gutenberg blocked you, or you have
your own `.txt`)? Ingest it directly:

```bash
python3 scraper.py --file mybook.txt --title "Book Title" --author "Author"
```

## Go live on Telegram

1. Message **@BotFather** on Telegram → `/newbot` → copy the token.
2. ```bash
   export BOT_TOKEN="123456:ABC-your-token"      # Windows: set BOT_TOKEN=...
   pip install python-telegram-bot --upgrade
   python3 bot.py telegram
   ```
3. In Telegram: `/books`, `/lesson`, `/search <query>`, or just ask
   questions in plain text.

## Add more books

Edit `config/books.json` and add a Gutenberg ID (find it at
gutenberg.org — the number in the book's URL). Any public-domain classic
works. Modern copyrighted books (e.g. *Think and Grow Rich*) are **not** on
Project Gutenberg — for those, place the `.txt`/PDF content yourself and
extend `fetch_book()` to read local files.
