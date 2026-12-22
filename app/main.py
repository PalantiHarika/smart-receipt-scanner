"""The web server. Start it with: uvicorn app.main:app --reload"""
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles

from app import database, scanner

import os
import secrets
from base64 import b64encode
from fastapi.responses import PlainTextResponse
from app.reconcile import compare

app = FastAPI(title="Smart Receipt Scanner")


@app.middleware("http")
async def protect(request, call_next):
    password = os.getenv("RECEIPT_PASSWORD")
    if password:
        expected = b"Basic " + b64encode(("owner:" + password).encode())
        if not secrets.compare_digest(request.headers.get("authorization", "").encode(), expected):
            return PlainTextResponse("Sign in", 401, headers={"WWW-Authenticate": 'Basic realm="Expenses"'})
    if request.method not in {"HEAD", "GET", "OPTIONS"}:
        if request.headers.get("sec-fetch-site") == "cross-site":
            return PlainTextResponse("Cross-site submission blocked", 403)
    return await call_next(request)


@app.post("/api/reconcile")
def reconcile(statement: UploadFile):
    data = statement.file.read(262145)
    if len(data) > 262144:
        raise HTTPException(413, "Use a statement under 256 KiB.")
    try:
        return compare(data.decode("utf-8-sig"), database.everything())
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(400, str(exc))

database.create_table()
LIMIT = 10 * 1024 * 1024


@app.post("/api/scan")
def scan(photo: UploadFile):
    """Read a photo. Nothing is saved until the user has checked the details."""
    data = photo.file.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise HTTPException(413, "This photo is over 10 MB. Try a smaller one.")
    try:
        return scanner.scan(data)
    except ValueError as problem:
        raise HTTPException(400, str(problem))


@app.post("/api/expenses", status_code=201)
def save(expense: dict):
    try:
        if not all(isinstance(expense[k], str) for k in ("shop", "category", "date")) or isinstance(expense["total"], bool):
            raise ValueError
        shop = expense["shop"].strip()
        bought_on = date.fromisoformat(expense["date"])
        total = round(float(expense["total"]), 2)
        category = str(expense["category"]).strip()
    except (KeyError, TypeError, ValueError):
        raise HTTPException(400, "Enter a shop, a date and a total.")
    if not shop or not category or not 0 < total < 10_000_000:
        raise HTTPException(400, "Enter a shop name and a total above zero.")
    return {"id": database.add(shop, bought_on.isoformat(), total, category)}


@app.get("/api/expenses")
def expenses(month: str | None = None):
    return database.everything(parse_month(month))


def parse_month(value):
    if value is None:
        return None
    try:
        first = date.fromisoformat(value + "-01")
        if first.isoformat()[:7] == value:
            return first
    except ValueError:
        pass
    raise HTTPException(400, "Use a valid month in YYYY-MM format.")


@app.delete("/api/expenses/{expense_id}")
def delete(expense_id: int):
    database.remove(expense_id)
    return {"deleted": expense_id}


@app.get("/api/reports")
def reports(month: str | None = None):
    return {"months": database.by_month(), "categories": database.by_category(parse_month(month))}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
