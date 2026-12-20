"""Measures accuracy on your own receipts.

1. Put photos in the receipts folder.
2. Add one line per photo to receipts/labels.csv with the correct answers:
   file,shop,date,total
   bill1.jpg,Ratnadeep,2026-12-01,540.00
3. Run: python evaluate.py
"""
import csv
from pathlib import Path

from app.scanner import scan

folder = Path("receipts")
with open(folder / "labels.csv", newline="", encoding="utf-8-sig") as file:
    rows = list(csv.DictReader(file))
if not rows:
    raise SystemExit("Add your receipts to receipts/labels.csv first.")

right = {"shop": 0, "date": 0, "total": 0}
for row in rows:
    got = scan((folder / row["file"]).read_bytes())
    checks = {
        "shop": (got["shop"] or "").lower() == row["shop"].strip().lower(),
        "date": got["date"] == row["date"].strip(),
        "total": got["total"] is not None and abs(got["total"] - float(row["total"])) < 0.01,
    }
    for name, ok in checks.items():
        right[name] += ok
        if not ok:
            print(f"{row['file']}: {name} should be {row[name]}, got {got[name]}")

print(f"\nTested on {len(rows)} receipts")
for name, count in right.items():
    print(f"{name}: {count}/{len(rows)} correct ({100 * count / len(rows):.0f}%)")
