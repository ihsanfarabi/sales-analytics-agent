import hashlib
import json
from datetime import date

import psycopg
import pytest
from fastapi.testclient import TestClient

from sales_agent.model import Answer, FakeModel, Plan
from sales_agent.seed import seed_if_empty
from sales_agent.synth import Dataset, load, truth
from sales_agent.tokens import issue, revoke_all, verify
from sales_agent.web import create_app

TODAY = date(2026, 12, 3)
NOVEMBER = date(2026, 11, 1)
QUESTION = "Berapa penjualan neto bulan lalu?"
QUERY = Plan(
    result_shape="table",
    period=None,
    action="query",
    sql="SELECT bulan, neto FROM analytics.penjualan_neto_bulanan WHERE bulan = '2026-11-01'",
    question="",
    reason="",
)


@pytest.fixture
def headers(db):
    return {"Authorization": f"Bearer {issue('kafe')}"}


def test_no_or_bad_token_is_401(db):
    with TestClient(create_app(FakeModel([], []))) as client:
        for headers in ({}, {"Authorization": "Bearer salah"}, {"Authorization": "Basic salah"}):
            response = client.post("/api/ask", headers=headers, json={"question": QUESTION})
            assert response.status_code == 401
            assert response.headers["www-authenticate"] == "Bearer"


def test_database_outage_is_503(monkeypatch):
    def down(token):
        raise psycopg.OperationalError("connection refused")

    monkeypatch.setattr("sales_agent.web.verify", down)
    with TestClient(create_app(FakeModel([], []))) as client:
        response = client.post("/api/ask", headers={"Authorization": "Bearer x"}, json={"question": QUESTION})
    assert response.status_code == 503


def test_tenant_comes_from_token(load_demo, headers):
    model = FakeModel([QUERY], [Answer(sentences=[])])
    with TestClient(create_app(model, lambda: TODAY)) as client:
        response = client.post("/api/ask", headers=headers, json={"question": QUESTION, "tenant": "bangunan"})
        assert response.status_code == 422
        response = client.post("/api/ask", headers=headers, json={"question": QUESTION})
    assert response.status_code == 200
    expected = truth(load_demo).neto_bulanan["kafe", NOVEMBER]
    assert response.json()["rows"] == [["2026-11-01", str(expected)]]


def test_mode_cannot_be_chosen(headers):
    with TestClient(create_app(FakeModel([], []))) as client:
        response = client.post("/api/ask", headers=headers, json={"question": QUESTION, "mode": "raw"})
    assert response.status_code == 422


def test_clarification_round_trip(load_demo, headers):
    original = "Berapa penjualan neto?"
    follow_up = "November 2026"
    prompt = "Periode apa yang Anda maksud?"
    model = FakeModel(
        [Plan(result_shape=None, period=None, action="ask", question=prompt, sql="", reason=""), QUERY],
        [Answer(sentences=[])],
    )
    with TestClient(create_app(model, lambda: TODAY)) as client:
        response = client.post("/api/ask", headers=headers, json={"question": original})
        assert response.json()["question_back"] == prompt
        response = client.post(
            "/api/ask",
            headers=headers,
            json={
                "question": follow_up,
                "clarification": follow_up,
                "original_question": original,
            },
        )
    assert response.status_code == 200
    assert response.json()["action"] == "query"
    content = json.loads(model.calls[1][1][-1]["content"])
    assert content == {"question": original, "clarification": follow_up}


@pytest.mark.parametrize(
    "body",
    [
        {"question": " "},
        {"question": "a" * 501},
        {"question": QUESTION, "clarification": "Januari"},
        {"question": QUESTION, "original_question": QUESTION},
    ],
)
def test_invalid_question_is_422(headers, body):
    with TestClient(create_app(FakeModel([], []))) as client:
        assert client.post("/api/ask", headers=headers, json=body).status_code == 422


def test_decimal_is_serialized(load_demo, headers):
    query = QUERY.model_copy(update={"sql": "SELECT 9876543210.012300 AS nilai FROM analytics.penjualan LIMIT 1"})
    with TestClient(create_app(FakeModel([query], [Answer(sentences=[])]), lambda: TODAY)) as client:
        response = client.post("/api/ask", headers=headers, json={"question": QUESTION})
    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"action", "sentences", "sql", "columns", "rows", "truncated", "question_back"}
    assert data["columns"] == ["nilai"]
    assert data["rows"] == [["9876543210.012300"]]
    assert data["truncated"] is False


def test_issue_stores_hash(db):
    token = issue("distributor")
    assert verify(token) == "distributor"
    digest = hashlib.sha256(token.encode()).hexdigest()
    with psycopg.connect(db) as admin:
        stored = admin.execute("SELECT token_hash FROM app.tokens WHERE token_hash IN (%s, %s)", (token, digest))
        assert stored.fetchall() == [(digest,)]
    with pytest.raises(ValueError):
        issue("asing")


def test_seed_preserves_partial_database(db):
    with psycopg.connect(db) as admin:
        with admin.transaction(force_rollback=True):
            load(admin, Dataset())
            admin.execute("INSERT INTO public.customers VALUES (9999999, 3, 'Tetap', 'Solo', '')")
            assert not seed_if_empty(admin)
            assert admin.execute("SELECT name FROM public.customers WHERE id = 9999999").fetchone() == ("Tetap",)


def test_seed_loads_empty_database_once(db):
    with psycopg.connect(db) as admin:
        with admin.transaction(force_rollback=True):
            load(admin, Dataset())
            assert seed_if_empty(admin)
            assert not seed_if_empty(admin)
            rows = admin.execute("SELECT DISTINCT tenant_id FROM public.invoices ORDER BY tenant_id")
            assert rows.fetchall() == [(1,), (2,), (3,)]


def test_page_loads_without_model_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with TestClient(create_app()) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert '<html lang="id">' in response.text


def test_expired_token_is_rejected(db):
    token = issue("kafe", days=1)
    assert verify(token) == "kafe"
    digest = hashlib.sha256(token.encode()).hexdigest()
    with psycopg.connect(db) as admin:
        admin.execute("UPDATE app.tokens SET expires_at = now() - interval '1 second' WHERE token_hash = %s", (digest,))
    assert verify(token) is None
    with TestClient(create_app(FakeModel([], []))) as client:
        response = client.post("/api/ask", headers={"Authorization": f"Bearer {token}"}, json={"question": QUESTION})
    assert response.status_code == 401


def test_new_token_expires_after_requested_days(db):
    token = issue("kafe", days=7)
    digest = hashlib.sha256(token.encode()).hexdigest()
    with psycopg.connect(db) as admin:
        days = admin.execute(
            "SELECT extract(epoch FROM expires_at - now()) / 86400 FROM app.tokens WHERE token_hash = %s", (digest,)
        ).fetchone()[0]
    assert 6.99 < days <= 7


@pytest.mark.parametrize("days", [0, 366])
def test_token_lifetime_is_bounded(db, days):
    with pytest.raises(ValueError):
        issue("kafe", days=days)


def test_revoke_all_only_affects_one_tenant(db):
    kafe = [issue("kafe"), issue("kafe")]
    other = issue("bangunan")
    assert revoke_all("kafe") >= 2
    assert [verify(token) for token in kafe] == [None, None]
    assert verify(other) == "bangunan"
