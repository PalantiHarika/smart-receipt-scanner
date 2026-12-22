"""Read-only reconciliation, never store the bank statement."""
import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from io import StringIO


def key(day, total):
    value = Decimal(str(total))
    if not value.is_finite() or not 0 < value < 10000000 or value != value.quantize(Decimal(".01")):
        raise ValueError("Expected a positive amount with at most two decimal places.")
    return date.fromisoformat(str(day)), value


def compare(text, expenses):
    reader = csv.DictReader(StringIO(text))
    if reader.fieldnames != ["reference", "date", "amount"]:
        raise ValueError("Expected reference,date,amount headers.")
    candidates = defaultdict(list)
    for row in expenses:
        candidates[key(row["bought_on"], row["total"])].append(row["id"])
    seen, groups, rows = set(), defaultdict(int), []
    for row in reader:
        ref = row["reference"].strip()
        if not ref or ref in seen or None in row:
            raise ValueError(f"Row {reader.line_num} needs a unique reference and three fields.")
        seen.add(ref)
        try:
            pair = key(row["date"], row["amount"])
        except (ValueError, InvalidOperation, TypeError):
            raise ValueError(f"Invalid date or amount on row {reader.line_num}.") from None
        groups[pair] += 1
        rows.append((ref, pair))
    if not rows:
        raise ValueError("No statement rows found.")
    result = []
    for ref, pair in rows:
        ids = candidates[pair]
        status = "missing" if not ids else "matched" if len(ids) == groups[pair] == 1 else "review"
        result.append(dict(reference=ref, status=status, expense_ids=ids))
    return result
