![Smart Receipt Scanner](docs/banner.svg)

# Smart Receipt Scanner and Expense Tracker

**[Try the live demo](https://palantiharika.github.io/ai/demos/receipt.html)** · [Portfolio](https://palantiharika.github.io/ai/)

[Open Receipt reconciliation on GitHub Pages](https://palantiharika.github.io/smart-receipt-scanner/)

Match INR transactions to receipts by date and amount. Import a LedgerCheck statement, add your receipts and resolve ambiguous matches before exporting the report.

Upload a receipt photo. The app reads the shop, date and total, lets you check them, saves the expense and shows your spending by month and category.

**Built with:** Python, OpenCV, Tesseract OCR, FastAPI, PostgreSQL, HTML, CSS, JavaScript

The browser version uses a session-only ledger. It can load a receipt photo with Tesseract.js, accept manual entries, flag missing transactions and export reviewer decisions. The English OCR engine downloads on demand. Keep the same tab open until the review is exported. The Python server below adds persistent storage and monthly spending reports.

## Run it on Windows

1. Install [Python](https://www.python.org/downloads/). Tick **Add Python to PATH** in the installer.
2. Install Tesseract OCR. The [Tesseract documentation](https://tesseract-ocr.github.io/tessdoc/Installation.html) links to the Windows installer. Keep the default folder.
3. Open Command Prompt in this folder and run:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

4. Open http://127.0.0.1:8000

Expenses are saved in a local SQLite file at first, so you can start without setting up a database.

## Use PostgreSQL

Create a database named `receipts`, then run these in the same Command Prompt:

```
set DATABASE_URL=postgresql://postgres:yourpassword@localhost:5432/receipts
uvicorn app.main:app --reload
```

The table is created automatically. Never put your real password in a file you upload to GitHub.

## Test it

```
python -m pytest
```

To measure accuracy on real receipts, add photos to `receipts`, put the correct answers in `receipts/labels.csv`, then run `python evaluate.py`. Photos in that folder are not uploaded to GitHub.

## How it works

| Step | File | What happens |
|---|---|---|
| 1. Clean | `app/scanner.py` | Greyscale, straighten, remove specks and shadows, turn black and white |
| 2. Read | `app/scanner.py` | Tesseract turns the image into text |
| 3. Pick out details | `app/scanner.py` | Patterns find the date and total. "Grand total" beats "total", and "sub total" is ignored |
| 4. Check | `app/static/index.html` | You correct anything wrong before it is saved |
| 5. Save and report | `app/database.py` | SQL adds up spending by month and category |

## Known limits

- Reads printed English receipts. Handwritten bills won't work well.
- Blurry, crumpled or very tilted photos can give wrong results.
- The category is guessed from words on the receipt.
- Single-owner use only. Set RECEIPT_PASSWORD to enable HTTP Basic authentication for every route. Leave the server on loopback. Use HTTPS if connecting remotely.

## Monthly review

Select a month to filter expenses and category totals. The monthly chart keeps all months visible for comparison. Both GET endpoints accept an optional month, e.g. `/api/expenses?month=2024-02` and `/api/reports?month=2024-02`. Invalid months return HTTP 400. Requires Python 3.10+.

## Try reconciliation

Enter a receipt manually for 125.50 on 2026-06-02, then compare example.csv. The cafe transaction matches and the other is missing on a fresh database. Repeated date and amount pairs require review. Statement data is processed in memory. This compares positive INR debits only, without adjusting for posting delays.

## Run locally with Docker

Set RECEIPT_PASSWORD in your environment, then run:

    docker build -t receipt-scanner .
    docker run --rm -p 127.0.0.1:8000:8000 -e RECEIPT_PASSWORD -v receipts:/data receipt-scanner

Open http://localhost:8000 and sign in as owner. Without that variable the app runs without authentication.
