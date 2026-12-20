import pytest

from app.scanner import clean, find_category, find_date, find_shop, find_total


@pytest.mark.parametrize("text, expected", [
    ("Sub Total 500.00\nGST 25.00\nGrand Total 525.00", 525.0),
    ("Total Qty 4\nTOTAL Rs. 1,250.50\nCash 2000.00", 1250.5),
    ("TOTAL\n99.00", 99.0),
    ("Net Amount: 540 .00", 540.0),
    ("Total 1,20,000.00\nTotal Savings 50.00", 120000.0),
    ("Thank you, visit again", None),
])
def test_total(text, expected):
    assert find_total(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("Date: 05/11/2025 14:20", "2025-11-05"),
    ("05-11-25", "2025-11-05"),
    ("2025-11-05", "2025-11-05"),
    ("5 Nov 2025", "2025-11-05"),
    ("Date: 45/13/2025", None),
])
def test_date(text, expected):
    assert find_date(text) == expected


def test_shop_skips_headings():
    assert find_shop("TAX INVOICE\n** FRESH MART **\nGuntur") == "Fresh Mart"


def test_category():
    assert find_category("City Pharmacy tablet") == "Health"
    assert find_category("xyz") == "Other"


def test_bad_file():
    with pytest.raises(ValueError):
        clean(b"not a photo")
