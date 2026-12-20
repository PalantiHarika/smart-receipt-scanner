"""The web server. Start it with: uvicorn app.main:app --reload"""
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles

from app import database, scanner

app = FastAPI(title="Smart Receipt Scanner")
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
        shop = str(expense["shop"]).strip()
        bought_on = date.fromisoformat(expense["date"])
        total = round(float(expense["total"]), 2)
        category = str(expense["category"]).strip()
    except (KeyError, TypeError, ValueError):
        raise HTTPException(400, "Enter a shop, a date and a total.")
    if not shop or not category or not 0 < total < 10_000_000:
        raise HTTPException(400, "Enter a shop name and a total above zero.")
    return {"id": database.add(shop, bought_on.isoformat(), total, category)}


@app.get("/api/expenses")
def expenses():
    return database.everything()


@app.delete("/api/expenses/{expense_id}")
def delete(expense_id: int):
    database.remove(expense_id)
    return {"deleted": expense_id}


@app.get("/api/reports")
def reports():
    return {"months": database.by_month(), "categories": database.by_category()}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
