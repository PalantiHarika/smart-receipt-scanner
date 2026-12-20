"""Turns a receipt photo into a shop name, date, total and category."""
import os
import re
import shutil
from datetime import date, datetime

import cv2
import numpy as np
import pytesseract

# On Windows, Tesseract is often installed but not on the PATH.
WINDOWS_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if not shutil.which("tesseract") and os.path.exists(WINDOWS_PATH):
    pytesseract.pytesseract.tesseract_cmd = WINDOWS_PATH


# ---------- Step 1: clean the photo ----------

def straighten(gray):
    """Try small rotations and keep the one where text lines are sharpest.

    When text is level, rows of pixels are either mostly ink or mostly blank,
    so the difference between neighbouring rows is largest.
    """
    scale = 600 / max(gray.shape)
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    ink = cv2.adaptiveThreshold(small, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                                cv2.THRESH_BINARY_INV, 25, 15)

    def rotate(image, angle, border):
        h, w = image.shape
        matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
        return cv2.warpAffine(image, matrix, (w, h), flags=cv2.INTER_LINEAR,
                              borderMode=border)

    def score(angle):
        rows = rotate(ink, angle, cv2.BORDER_CONSTANT).sum(axis=1, dtype=np.float64)
        return ((rows[1:] - rows[:-1]) ** 2).sum()

    best = max(np.arange(-8, 8.5, 0.5), key=score)
    return rotate(gray, float(best), cv2.BORDER_REPLICATE)


def clean(photo: bytes):
    """Photo bytes in, sharp black-on-white image out."""
    image = cv2.imdecode(np.frombuffer(photo, np.uint8), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError("This file is not a photo we can read. Use a JPG or PNG.")

    # Tesseract works best when letters are roughly 30 pixels tall.
    scale = 1200 / image.shape[1]
    method = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA
    image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=method)

    image = straighten(image)
    image = cv2.medianBlur(image, 3)                       # remove specks
    background = cv2.medianBlur(cv2.dilate(image, np.ones((15, 15), np.uint8)), 51)
    image = cv2.divide(image, background, scale=255)       # remove shadows
    _, image = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return image


# ---------- Step 2: read the text ----------

def read_text(photo: bytes) -> str:
    # psm 6 tells Tesseract to expect one block of text, like a receipt.
    return pytesseract.image_to_string(clean(photo), config="--psm 6")


# ---------- Step 3: pick out the details ----------

AMOUNT = re.compile(r"\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?")
# Best clue first. "Grand total" beats a plain "total".
TOTAL_WORDS = [r"grand\s*total", r"(net|total)\s*(amount|payable|amt)", r"amount\s*(payable|due|paid)",
               r"bill\s*(amount|total)", r"\btotal\b"]
NOT_TOTAL = re.compile(r"sub\s*-?\s*total|total\s*(qty|quantity|items?|savings?|discount|tax|gst)|saved", re.I)


def amounts(line: str) -> list[float]:
    line = re.sub(r"(?<=\d)\s*\.\s*(?=\d{2}\b)", ".", line)   # "540 .00" becomes "540.00"
    return [float(a.replace(",", "")) for a in AMOUNT.findall(line)]


def find_total(text: str):
    lines = [line for line in text.splitlines() if line.strip()]
    for words in TOTAL_WORDS:
        for i in range(len(lines) - 1, -1, -1):               # totals sit near the bottom
            if re.search(words, lines[i], re.I) and not NOT_TOTAL.search(lines[i]):
                found = amounts(lines[i])
                if not found and i + 1 < len(lines):          # number printed on the next line
                    found = amounts(lines[i + 1])
                if found:
                    return found[-1]
    return None                                               # better to ask than to guess


DATE_PATTERNS = [
    (r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", ["%Y %m %d"]),
    (r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})\b", ["%d %m %Y", "%d %m %y"]),   # Indian order
    (r"\b(\d{1,2})[-\s/]*([A-Za-z]{3})[a-z]*[-\s/,]*(\d{4}|\d{2})\b", ["%d %b %Y", "%d %b %y"]),
]


def find_date(text: str):
    for pattern, formats in DATE_PATTERNS:
        for match in re.finditer(pattern, text):
            for fmt in formats:
                try:
                    found = datetime.strptime(" ".join(match.groups()), fmt).date()
                except ValueError:
                    continue
                if date(2000, 1, 1) <= found <= date.today():
                    return found.isoformat()
    return None


NOT_SHOP = re.compile(r"invoice|receipt|\bbill\b|gst|phone|\btel\b|mobile|welcome|date|www|\.com", re.I)


def find_shop(text: str):
    for line in text.splitlines()[:8]:
        name = re.sub(r"[^A-Za-z0-9&'. -]", "", line).strip(" .-'")
        if len(re.findall(r"[A-Za-z]", name)) >= 4 and not NOT_SHOP.search(name):
            return name.title()
    return None


CATEGORIES = {
    "Food": "restaurant cafe hotel biryani pizza bakery tiffin mandi coffee dosa meals",
    "Groceries": "mart supermarket grocery kirana fresh rice milk dal vegetables atta",
    "Health": "pharmacy medical medicals hospital clinic tablet chemist",
    "Travel": "petrol diesel fuel cab taxi railway bus parking toll",
    "Shopping": "fashion clothing garments footwear shirt electronics jeans",
}


def find_category(text: str) -> str:
    words = re.findall(r"[a-z]+", text.lower())
    scores = {name: sum(words.count(w) for w in clues.split())
              for name, clues in CATEGORIES.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else "Other"


def scan(photo: bytes) -> dict:
    text = read_text(photo)
    return {"shop": find_shop(text), "date": find_date(text), "total": find_total(text),
            "category": find_category(text), "text": text.strip()}
