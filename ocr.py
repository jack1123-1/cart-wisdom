# ocr.py
from __future__ import annotations
import re
from typing import Any

CATEGORIES: dict[str, set[str]] = {
    "perishables":            {"milk", "egg", "cheese", "yogurt", "butter", "cream"},
    "dry-foods":              {"rice", "pasta", "flour", "sugar", "cereal", "bean", "oat"},
    "beverages":              {"water", "juice", "soda", "coffee", "tea", "cola", "drink"},
    "household-cleaning":     {"soap", "cleaner", "detergent", "towel", "tissue", "bag"},
    "fruits-vegetables":      {"apple", "banana", "orange", "carrot", "potato", "onion", "lettuce", "tomato"},
    "bakery":                 {"bread", "bagel", "croissant", "cookie", "donut", "muffin"},
    "meat":                   {"beef", "chicken", "pork", "bacon", "turkey", "sausage"},
    "health-beauty":          {"toothpaste", "shampoo", "deodorant", "sanitizer"},
    "deli":                   {"deli", "ham", "salad"},
    "baby":                   {"baby", "diaper", "formula", "wipe"},
    "liquor-wine-cigarettes": {"wine", "beer", "cigarette", "alcohol"},
}

STOPWORDS = {
    "TOTAL","CASH","CHANGE","SUBTOTAL","TAX","DISCOUNT","DUE",
    "GIVEN","REDEMPTION","AMT","VISA","DEBIT","EFT","SAVED",
}

_PRICE_RE = re.compile(r"\d+[.,]\d{2}")
_WORD_RE  = re.compile(r"^[A-Za-z]{3,}$")


def _categorise(name: str) -> str:
    n = name.lower()
    for cat, kws in CATEGORIES.items():
        if any(kw in n for kw in kws):
            return cat
    return "other"


def scan_receipt(image_path: str) -> list[dict[str, Any]]:
    try:
        import cv2, pytesseract
    except ImportError:
        raise RuntimeError(
            "Install opencv-python-headless and pytesseract to use receipt scanning."
        )

    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Could not load image: {image_path}")

    gray   = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    thresh = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
    )
    raw = pytesseract.image_to_string(thresh, config="--psm 6")
    return _parse(raw)


def _parse(text: str) -> list[dict[str, Any]]:
    items = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = _PRICE_RE.search(line)
        if not m:
            continue
        price  = float(m.group().replace(",", "."))
        tokens = [
            w for w in line[:m.start()].split()
            if _WORD_RE.match(w) and w.upper() not in STOPWORDS
        ]
        if not tokens:
            continue
        name = " ".join(tokens).title()
        items.append({"name": name, "price": price, "category": _categorise(name)})
    return items
