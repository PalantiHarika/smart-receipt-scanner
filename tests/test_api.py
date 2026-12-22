from fastapi.testclient import TestClient


def test_month_filter(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from app import database
    monkeypatch.setattr(database, "POSTGRES", False)
    from app.main import app
    database.create_table()
    with TestClient(app) as client:
        for day in ("2024-02-01", "2024-02-29", "2024-03-01"):
            data = dict(shop="Test", date=day, category="Food", total="10.25")
            assert client.post("/api/expenses", json=data).status_code == 201
        assert len(client.get("/api/expenses?month=2024-02").json()) == 2
        report = client.get("/api/reports?month=2024-02").json()
        assert len(report["months"]) == 2
        assert report["categories"] == [dict(name="Food", receipts=2, total=20.5)]
        assert len(client.get("/api/expenses").json()) == 3
        assert client.get("/api/reports?month=2024-13").status_code == 400
        assert client.get("/api/expenses?month=2023-02").json() == []


        monkeypatch.setenv("RECEIPT_PASSWORD", "test-only")
        assert client.get("/api/expenses").status_code == 401
        client.auth = ("owner", "test-only")
        statement = "reference,date,amount\na,2024-02-01,10.25\nb,2024-02-02,2"
        def upload(text):
            return client.post("/api/reconcile", files={"statement": ("a.csv", text)})
        assert [r["status"] for r in upload(statement).json()] == ["matched", "missing"]
        assert upload(statement+"\nc,2024-02-01,10.25").json()[0]["status"] == "review"
        assert upload(statement+"\na,2024-02-01,10.25").status_code == 400
        assert upload("bad").status_code == 400
        assert upload(statement+"\nz,2024-02-01,NaN").status_code == 400
