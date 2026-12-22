"""Saves expenses and runs the report queries.

Uses PostgreSQL when DATABASE_URL is set, for example
postgresql://postgres:yourpassword@localhost:5432/receipts
Without it, a local SQLite file is used so you can start straight away.
"""
import os
import sqlite3
from contextlib import contextmanager

URL = os.getenv("DATABASE_URL", "")
POSTGRES = URL.startswith("postgres")


@contextmanager
def connect():
    if POSTGRES:
        import psycopg
        connection = psycopg.connect(URL)
    else:
        connection = sqlite3.connect("receipts.db")
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def run(sql: str, values=()) -> list[dict]:
    """Values are always passed separately, which prevents SQL injection."""
    if POSTGRES:
        sql = sql.replace("?", "%s")
    with connect() as connection:
        cursor = connection.cursor()
        cursor.execute(sql, values)
        if cursor.description is None:
            return []
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]


def create_table():
    key = "SERIAL PRIMARY KEY" if POSTGRES else "INTEGER PRIMARY KEY AUTOINCREMENT"
    run(f"""CREATE TABLE IF NOT EXISTS expenses (
                id {key},
                shop TEXT NOT NULL,
                bought_on DATE NOT NULL,
                total NUMERIC(10, 2) NOT NULL CHECK (total > 0),
                category TEXT NOT NULL)""")


def add(shop, bought_on, total, category) -> int:
    return run("INSERT INTO expenses (shop, bought_on, total, category) "
               "VALUES (?, ?, ?, ?) RETURNING id", (shop, bought_on, total, category))[0]["id"]


def remove(expense_id: int):
    run("DELETE FROM expenses WHERE id = ?", (expense_id,))


def period(month):
    if month is None:
        return "", ()
    from calendar import monthrange
    last = monthrange(month.year, month.month)[1]
    return " WHERE bought_on BETWEEN ? AND ? ", (month.isoformat(), month.replace(day=last).isoformat())


def everything(month=None):
    clause, params = period(month)
    return run("SELECT id, shop, bought_on, total, category FROM expenses "
               + clause + "ORDER BY bought_on DESC, id DESC", params)


def by_month():
    return run("""SELECT SUBSTR(CAST(bought_on AS TEXT), 1, 7) AS name,
                         SUM(total) AS total, COUNT(*) AS receipts
                  FROM expenses GROUP BY 1 ORDER BY 1 DESC""")


def by_category(month=None):
    clause, params = period(month)
    return run("""SELECT category AS name, SUM(total) AS total, COUNT(*) AS receipts
                  FROM expenses """ + clause + "GROUP BY category ORDER BY 2 DESC", params)
