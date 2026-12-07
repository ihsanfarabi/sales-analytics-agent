import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from sales_agent.execute import QueryResult
from sales_agent.guard import ALLOWED
from sales_agent.model import Answer, FakeModel, OpenRouterModel, Plan
from sales_agent.prompt import answer_messages, has_explicit_period, plan_messages, schema_text

TODAY = date(2026, 12, 3)
METRICS = Path(__file__).parents[1] / "sales_agent" / "metrics.md"
QUERY = {"result_shape": "scalar", "period": None, "action": "query", "sql": "SELECT 1", "question": "", "reason": ""}


@pytest.mark.parametrize(
    "today, local, previous",
    [
        (TODAY, "3 Desember 2026", "November 2026"),
        (date(2026, 1, 5), "5 Januari 2026", "Desember 2025"),
    ],
)
def test_today_is_in_prompt(db, today, local, previous):
    system = plan_messages("Berapa neto bulan lalu?", "views", today)[0]["content"]
    for value in (today.isoformat(), local, previous):
        assert value in system


@pytest.mark.parametrize("mode, other", [("views", "raw"), ("raw", "views")])
def test_schema_lists_only_allowed_relations(db, mode, other):
    schema = schema_text(mode)
    for name in ALLOWED[mode]:
        assert name in schema
    for name in ALLOWED[other] | {"sales_private.", "app.", "tenants"}:
        assert name not in schema
    if mode == "views":
        assert "no_faktur text" in schema and "bulan date" in schema
    else:
        assert "invoice_id bigint" in schema and "discount numeric" in schema
    system = plan_messages("Berapa neto bulan lalu?", mode, TODAY)[0]["content"]
    assert schema in system
    assert METRICS.read_text().strip() in system


def test_clarification_and_retry_errors(db):
    question, clarification = "Berapa penjualan?", "Neto, untuk Oktober 2026."
    errors = ["Sumber tidak diizinkan.", "Kolom tidak ditemukan."]
    system, user = plan_messages(question, "views", TODAY, clarification=clarification, errors=errors)
    assert system["role"] == "system" and user["role"] == "user"
    for value in (question, clarification, *errors):
        assert value in user["content"] and value not in system["content"]
    fresh = plan_messages("Berapa PPN bulan lalu?", "views", TODAY)
    assert all(value not in fresh[1]["content"] for value in (question, clarification, *errors))


def test_answer_messages_keep_query_values_as_data():
    result = QueryResult(
        ["tanggal", "nilai", "catatan"], [(TODAY, Decimal("9007199254740993.01"), "Catatan toko")], True
    )
    system, user = answer_messages("Berapa nilainya?", result)
    assert system["role"] == "system" and user["role"] == "user"
    assert "Catatan toko" not in system["content"]
    assert json.loads(user["content"]) == {
        "question": "Berapa nilainya?",
        "columns": result.columns,
        "rows": [["2026-12-03", "9007199254740993.01", "Catatan toko"]],
        "truncated": True,
    }


@pytest.mark.parametrize("cls", [Plan, Answer])
def test_schema_is_strict(cls):
    schema = cls.model_json_schema()
    assert set(schema["required"]) == set(schema["properties"])
    assert schema["additionalProperties"] is False


@pytest.mark.parametrize(
    "payload",
    [
        {"action": "query", "sql": "SELECT 1"},
        {**QUERY, "action": "other"},
        {**QUERY, "extra": 1},
        {**QUERY, "result_shape": None},
        {**QUERY, "action": "ask", "sql": "", "question": "Periode mana?"},
        {**QUERY, "sql": ""},
        {**QUERY, "question": "Periode mana?"},
    ],
)
def test_invalid_plan(payload):
    with pytest.raises(ValidationError):
        Plan.model_validate(payload)


@pytest.mark.parametrize(
    "method, payload, cls",
    [
        ("plan", QUERY, Plan),
        ("answer", {"sentences": ["Neto Rp250.000."]}, Answer),
    ],
)
def test_openrouter_structured_request(method, payload, cls):
    messages = [{"role": "user", "content": "Pertanyaan uji"}]

    def handle(request):
        assert str(request.url) == "https://openrouter.ai/api/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer test-key"
        body = json.loads(request.content)
        assert body["model"] == "deepseek/deepseek-v4.1-flash-1017"
        assert body["messages"] == messages
        assert body["provider"]["require_parameters"] is True
        assert body["response_format"]["type"] == "json_schema"
        contract = body["response_format"]["json_schema"]
        assert contract["strict"] is True and contract["schema"] == cls.model_json_schema()
        return httpx.Response(
            200,
            json={
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(payload)}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 22, "cost": 0.0012},
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        model = OpenRouterModel("test-key", http=http)
        result, usage = getattr(model, method)(messages)
    assert result == cls.model_validate(payload)
    assert usage == {"input_tokens": 100, "output_tokens": 22, "cost": 0.0012}


@pytest.mark.parametrize(
    "body",
    [
        {"choices": []},
        {"choices": [{"finish_reason": "length", "message": {"content": json.dumps(QUERY)}}]},
        {"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]},
    ],
)
def test_openrouter_rejects_invalid_response(body):
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json=body))) as http:
        with pytest.raises(ValueError):
            OpenRouterModel("test-key", http=http).plan([])


def test_fake_model_records_calls_and_replays_exceptions():
    plan = Plan(result_shape=None, period=None, action="ask", sql="", question="Periode mana?", reason="")
    answer = Answer(sentences=["Neto Rp250.000."])
    messages = [{"role": "user", "content": "Berapa penjualan?"}]
    model = FakeModel(plans=[RuntimeError("model gagal"), plan], answers=[answer])
    with pytest.raises(RuntimeError, match="model gagal"):
        model.plan(messages)
    usage = {"input_tokens": 0, "output_tokens": 0, "cost": 0.0}
    assert model.plan(messages) == (plan, usage)
    assert model.answer(messages) == (answer, usage)
    assert model.calls == [("plan", messages), ("plan", messages), ("answer", messages)]


@pytest.mark.parametrize("period", ["2026-09-01", "Juli 2025", "kuartal ketiga 2026", "bulan lalu", "seluruh riwayat"])
def test_explicit_period_can_trigger_planner_repair(period):
    assert has_explicit_period(period)


def test_missing_period_is_not_inferred_from_a_rank_or_invoice_number():
    assert not has_explicit_period("Tiga pelanggan teratas dengan faktur KF-2026?")
