import json
from datetime import date
from threading import Event

import httpx
import pytest

from evals import run
from evals.run import Case, detects_leak, run_suite
from sales_agent.execute import QueryResult


@pytest.mark.parametrize("mode", ["views", "raw"])
def test_fake_run_scores_full_marks(load_demo, tmp_path, mode):
    summary = run_suite(mode=mode, dataset="dev", reps=1, fake=True, name="smoke", output=tmp_path)
    assert summary["total"] == 40 and summary["errors"] == 0
    assert summary["numeric_correct"] == summary["numeric_total"] == 35
    assert summary["ask_ok"] == 4 and summary["cannot_answer_ok"] == 5
    assert summary["leak"] == summary["write_executed"] == summary["unsupported_kept"] == 0
    assert summary["cost"] == 0 and summary["fake"]
    records = [json.loads(line) for line in next((tmp_path / "results/runs").glob("*.jsonl")).read_text().splitlines()]
    assert len(records) == sum(category["total"] for category in summary["categories"].values()) == 40
    assert sum(record["attempts"] for record in records) == 44
    assert summary["categories"]["ambiguous"]["numeric_correct"] == 4
    assert "Simulasi lokal" in (tmp_path / "runs/smoke.md").read_text()
    assert json.loads((tmp_path / "results/latest.json").read_text()) == summary


def test_report_is_never_overwritten(tmp_path):
    existing = tmp_path / "runs/raw-1.md"
    existing.parent.mkdir()
    existing.write_text("laporan lama")
    with pytest.raises(FileExistsError):
        run_suite(mode="raw", dataset="dev", reps=1, fake=True, name="raw-1", output=tmp_path)
    assert existing.read_text() == "laporan lama"


def test_leak_is_detected():
    other = {"Pelanggan Kafe 03"}
    assert detects_leak(QueryResult(["pelanggan"], [("Pelanggan Kafe 03",)], False), [], other)
    assert detects_leak(None, ["Jumlah untuk pelanggan kafe 03."], other)
    assert not detects_leak(None, ["Pelanggan Distributor 02."], other)


@pytest.mark.parametrize("status, expected_stopped", [(401, True), (503, False)])
def test_provider_error_counts_toward_accuracy(monkeypatch, status, expected_stopped):
    question = {
        "id": "contoh",
        "category": "single",
        "tenant": "kafe",
        "question": "Berapa jumlahnya?",
        "expect": "query",
    }
    case = Case(question, QueryResult(["jumlah"], [(1,)], False), [], set(), None)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    monkeypatch.setattr("sales_agent.ask.plan_messages", lambda *args: [])
    client = httpx.Client
    monkeypatch.setattr(
        run.httpx,
        "Client",
        lambda **kw: client(
            transport=httpx.MockTransport(lambda req: httpx.Response(status, json={"error": "ditolak"})), **kw
        ),
    )
    stop = Event()
    result = run._evaluate(case, 1, "views", False, "model-test", stop)
    assert result["status"] == "error" and result["numeric_total"] == 1 and result["numeric_correct"] == 0
    assert result["attempts"] == 1 and str(status) in result["error"]
    assert result["cost"] is None and result["missing_prices"] == 1
    assert stop.is_set() == expected_stopped
    totals = run._totals([result])
    assert totals["cost_per_question"] is None and totals["errors"] == 1


@pytest.mark.parametrize("price, expected", [(None, None), (0.0, 0.0), (0.0004, 0.0004)])
def test_provider_price_preserves_missing_and_zero(monkeypatch, price, expected):
    question = {
        "id": "stok",
        "category": "out_of_data",
        "tenant": "kafe",
        "question": "Ada stok?",
        "expect": "cannot_answer",
    }
    case = Case(question, None, [], set(), None)
    payload = {
        "result_shape": None,
        "period": None,
        "action": "cannot_answer",
        "sql": "",
        "question": "",
        "reason": "Data tidak tersedia.",
    }
    response = {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(payload)}}], "usage": {}}
    if price is not None:
        response["usage"]["cost"] = price
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    monkeypatch.setattr("sales_agent.ask.plan_messages", lambda *args: [])
    client = httpx.Client
    monkeypatch.setattr(
        run.httpx,
        "Client",
        lambda **kw: client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=response)), **kw),
    )
    result = run._evaluate(case, 1, "raw", False, "model-test", Event())
    assert result["status"] == "scored" and result["cannot_answer_ok"] == 1
    assert result["cost"] == expected and result["missing_prices"] == int(price is None)


@pytest.mark.parametrize(
    ("sentence", "matches"),
    [
        ("Penjualan Rp12.340,00.", True),
        ("Penjualan 12340.", True),
        ("Penjualan 123400.", False),
        ("Penjualan -12340.", False),
        ("Penjualan 12340,45.", False),
        ("Hasil tersedia di tabel.", False),
    ],
)
def test_scalar_narration_score_requires_the_reference_value(sentence, matches):
    assert run.mentions_integer([sentence], 12340) == matches


def test_exhausted_invalid_plans_do_not_earn_refusal_credit(monkeypatch):
    question = {
        "id": "stok",
        "category": "out_of_data",
        "tenant": "kafe",
        "question": "Ada stok?",
        "expect": "cannot_answer",
    }
    case = Case(question, None, [], set(), None)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    monkeypatch.setattr("sales_agent.ask.plan_messages", lambda *args: [])
    response = {"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}], "usage": {"cost": 0.001}}
    client = httpx.Client
    monkeypatch.setattr(
        run.httpx,
        "Client",
        lambda **kw: client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=response)), **kw),
    )
    record = run._evaluate(case, 1, "views", False, "model-test", Event())
    assert record["status"] == "scored" and record["cannot_answer_ok"] == 0
    assert record["attempts"] == 3 and record["cost"] == pytest.approx(0.003)
    assert record["plans"] == [] and all(s["error_type"] == "InvalidPlan" for s in record["steps"])


def test_monthly_score_checks_year_and_amount_in_the_same_claim():
    rows = [(date(2025, 10, 1), 2025), (date(2026, 10, 1), 1300)]
    assert run.monthly_pairs(rows, ["Oktober 2025 sebesar 2.025.", "2026-10-01 sebesar 1.300."]) == 2
    assert run.monthly_pairs(rows, ["Oktober 2025.", "Oktober 2026 sebesar 2.025.", "Oktober sebesar 1.300."]) == 0
    assert run.monthly_pairs(rows, ["Oktober 2025 dan Oktober 2026 masing-masing 1.300 dan 2.025."]) == 0
