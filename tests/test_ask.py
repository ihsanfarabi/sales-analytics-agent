from datetime import date

import psycopg
import pytest

from sales_agent.ask import CANNOT, NO_DATA, ask
from sales_agent.model import Answer, FakeModel, Plan

TODAY = date(2026, 12, 3)
QUESTION = "Berapa penjualan neto bulan lalu?"
SQL = "SELECT neto FROM analytics.penjualan_neto_bulanan WHERE bulan = '2026-11-01'"
GOOD = Plan(result_shape="scalar", period=None, action="query", sql=SQL, question="", reason="")
BAD = Plan(result_shape="scalar", period=None, action="query", sql="SELECT * FROM invoices", question="", reason="")
BACK = Plan(result_shape=None, period=None, action="ask", sql="", question="Periode mana?", reason="")
TEXT = "Penjualan neto Rp21.152.050."


def test_query_path_and_step_log(load_demo, db):
    model = FakeModel([GOOD], [Answer(sentences=[TEXT, "Totalnya Rp12.345.678."])])
    with psycopg.connect(db) as conn:
        before = conn.execute("SELECT count(*) FROM app.steps").fetchone()[0]
    result = ask(model, "kafe", QUESTION, today=TODAY)
    assert (result.action, result.attempts, result.sql, result.sentences) == ("query", 1, SQL, [TEXT])
    assert result.dropped == ["Totalnya Rp12.345.678."]
    assert result.result.rows == [(21152050,)]
    with psycopg.connect(db) as conn:
        logs = conn.execute(
            "SELECT request_id, kind, payload FROM app.steps ORDER BY id OFFSET %s", (before,)
        ).fetchall()
    assert [kind for _, kind, _ in logs] == ["plan", "guard", "execute", "answer"]
    assert len({rid for rid, _, _ in logs}) == 1
    assert all(QUESTION not in str(payload) and TEXT not in str(payload) for _, _, payload in logs)


def test_step_log_failure_keeps_the_answer(load_demo, monkeypatch):
    def broken():
        raise psycopg.OperationalError("app_writer tidak bisa login")

    monkeypatch.setattr("sales_agent.ask.app_conn", broken)
    result = ask(FakeModel([GOOD], [Answer(sentences=[TEXT])]), "kafe", QUESTION, today=TODAY)
    assert (result.action, result.sentences) == ("query", [TEXT])


@pytest.mark.parametrize(
    "bad",
    [
        BAD,
        Plan(
            result_shape="scalar",
            period=None,
            action="query",
            sql="SELECT hilang FROM analytics.piutang",
            question="",
            reason="",
        ),
    ],
)
def test_retries_with_error_feedback(load_demo, bad):
    model = FakeModel([bad, GOOD], [Answer(sentences=[TEXT])])
    result = ask(model, "kafe", QUESTION, today=TODAY)
    assert result.attempts == 2 and result.sentences == [TEXT]
    assert "errors" in model.calls[1][1][-1]["content"]


def test_gives_up_after_two_retries(db):
    result = ask(FakeModel([BAD] * 3, []), "kafe", QUESTION, today=TODAY)
    assert result.action == "cannot_answer" and result.attempts == 3 and result.sentences == [CANNOT]


def test_clarification(db):
    model = FakeModel([BACK, GOOD], [Answer(sentences=[TEXT])])
    first = ask(model, "kafe", "Berapa penjualan?", today=TODAY)
    assert first.action == "ask" and first.question_back == BACK.question
    ask(model, "kafe", "Berapa penjualan?", today=TODAY, clarification="November 2026")
    assert "November 2026" in model.calls[1][1][-1]["content"]


@pytest.mark.parametrize(
    "sql",
    [SQL.replace("2026", "2024"), "SELECT sum(neto) FROM analytics.penjualan_neto_bulanan WHERE bulan='2024-01-01'"],
)
def test_empty_result_skips_answer(load_demo, sql):
    model = FakeModel([Plan(result_shape="scalar", period=None, action="query", sql=sql, question="", reason="")], [])
    result = ask(model, "kafe", QUESTION, today=TODAY)
    assert result.sentences == [NO_DATA] and result.action == "query"
    assert [method for method, _ in model.calls] == ["plan"]


def test_spans_contain_usage_and_stage_names_without_data(load_demo, monkeypatch):
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    from sales_agent import telemetry

    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(telemetry, "tracer", provider.get_tracer("test"))
    model = FakeModel([GOOD], [Answer(sentences=[TEXT])])
    ask(model, "kafe", QUESTION, today=TODAY, log=lambda *_: None)
    spans = {s.name: s for s in exporter.get_finished_spans()}
    assert set(spans) == {"ask", "plan", "guard", "execute", "answer"}
    for name in ["plan", "guard", "execute", "answer"]:
        assert spans[name].parent.span_id == spans["ask"].context.span_id
    assert "input_tokens" in spans["plan"].attributes and "cost" in spans["answer"].attributes
    assert all(QUESTION not in str(s.attributes) and TEXT not in str(s.attributes) for s in spans.values())
    provider.shutdown()


@pytest.mark.parametrize("period", ["", "bulan lalu"])
def test_missing_or_invented_period_asks_before_sql(load_demo, period):
    model = FakeModel([GOOD.model_copy(update={"period": period})], [])
    steps = []
    reply = ask(model, "kafe", "Berapa jumlah faktur posted?", today=TODAY, log=lambda kind, _: steps.append(kind))
    assert reply.action == "ask" and "periode" in reply.question_back.lower()
    assert reply.result is None and steps == ["plan"]


def test_clarified_month_is_valid_narrative_context(load_demo):
    phrase = "Penjualan neto untuk November 2026 adalah Rp21.152.050."
    model = FakeModel([GOOD.model_copy(update={"period": "November 2026"})], [Answer(sentences=[phrase])])
    reply = ask(model, "kafe", "Berapa penjualan neto?", clarification="November 2026", today=TODAY)
    assert reply.sentences == [phrase] and reply.dropped == []


def test_discarded_scalar_answer_falls_back_to_returned_value(load_demo):
    model = FakeModel([GOOD], [Answer(sentences=["Totalnya Rp12.345.678."])])
    reply = ask(model, "kafe", QUESTION, today=TODAY)
    assert reply.sentences == ["Hasilnya sebesar 21.152.050."] and reply.dropped == ["Totalnya Rp12.345.678."]


@pytest.mark.parametrize(
    ("original", "period", "clarification"),
    [
        ("Hitung faktur posted sepanjang riwayat.", "sepanjang riwayat", None),
        ("Hitung faktur posted.", "tahun lalu", "Untuk tahun lalu."),
        ("Berapa saldo piutang saat ini?", None, None),
    ],
)
def test_explicit_period_and_snapshot_can_proceed(load_demo, original, period, clarification):
    plan = Plan(result_shape="scalar", period=period, action="query", sql="SELECT 100 AS nilai", question="", reason="")
    model = FakeModel([plan], [Answer(sentences=["Hasilnya 100."])])
    reply = ask(model, "kafe", original, today=TODAY, clarification=clarification)
    assert reply.action == "query" and reply.sentences == ["Hasilnya 100."]


OPEN_BALANCE = "Berapa saldo piutang pelanggan yang masih terbuka sekarang?"
BY_CUSTOMER = "SELECT pelanggan, sum(sisa) AS saldo FROM analytics.piutang GROUP BY pelanggan"
TOTAL_BALANCE = "SELECT sum(sisa) AS saldo FROM analytics.piutang"
RANKING = "Siapa tiga pelanggan dengan penjualan bruto terbesar pada Februari 2025? Sertakan nilai."
RANK_SQL = (
    "SELECT pelanggan, sum(bruto) AS nilai FROM analytics.penjualan WHERE bulan = DATE '2025-02-01' "
    "GROUP BY pelanggan ORDER BY nilai DESC, pelanggan LIMIT 3"
)


def test_total_balance_replans_a_customer_breakdown(load_demo):
    grouped, total = (GOOD.model_copy(update={"sql": sql}) for sql in [BY_CUSTOMER, TOTAL_BALANCE])
    model = FakeModel([grouped, total], [Answer(sentences=[])])
    reply = ask(model, "kafe", OPEN_BALANCE, today=TODAY)
    assert reply.attempts == 2 and reply.sql == TOTAL_BALANCE
    assert reply.result.rows == [(123263558,)]
    assert [method for method, _ in model.calls] == ["plan", "plan", "answer"]


@pytest.mark.parametrize("in_clarification", [False, True])
def test_ranking_with_clear_month_recovers_missing_period_field(load_demo, in_clarification):
    initial = GOOD.model_copy(update={"sql": RANK_SQL, "period": "", "result_shape": "table"})
    fixed = initial.model_copy(update={"period": "Februari 2025"})
    model = FakeModel([initial, fixed], [Answer(sentences=[])])
    question = RANKING.split(" pada ")[0] + "?" if in_clarification else RANKING
    reply = ask(model, "bangunan", question, clarification="Februari 2025" if in_clarification else None, today=TODAY)
    assert reply.action == "query" and reply.question_back is None
    assert reply.sql == RANK_SQL and len(reply.result.rows) == 3
    assert "errors" in model.calls[1][1][-1]["content"]


def test_explicit_balance_breakdown_preserves_customer_rows(load_demo):
    plan = GOOD.model_copy(update={"sql": BY_CUSTOMER, "result_shape": "table"})
    model = FakeModel([plan], [Answer(sentences=[])])
    reply = ask(model, "kafe", "Berapa saldo piutang per pelanggan?", today=TODAY)
    assert reply.attempts == 1 and len(reply.result.rows) > 1
    assert sum(balance for _, balance in reply.result.rows) == 123263558


def test_repeated_shape_mismatch_never_becomes_an_answer(load_demo):
    model = FakeModel([GOOD.model_copy(update={"sql": BY_CUSTOMER})] * 3, [])
    reply = ask(model, "kafe", OPEN_BALANCE, today=TODAY)
    assert reply.action == "cannot_answer" and reply.attempts == 3 and reply.result is None
    assert all(method == "plan" for method, _ in model.calls)


def test_period_in_question_does_not_supply_missing_metric(load_demo):
    back = BACK.model_copy(update={"question": "Pilih penjualan bruto atau neto?"})
    model = FakeModel([back], [])
    reply = ask(model, "kafe", "Siapa pelanggan teratas menurut penjualan pada Maret 2025?", today=TODAY)
    assert reply.question_back == back.question and reply.attempts == 1


def test_period_in_question_does_not_authorize_unscoped_ranking_sql(load_demo):
    unscoped = GOOD.model_copy(
        update={"sql": "SELECT * FROM analytics.penjualan", "period": "", "result_shape": "table"}
    )
    model = FakeModel([unscoped] * 3, [])
    stages = []
    reply = ask(model, "kafe", RANKING, today=TODAY, log=lambda kind, _: stages.append(kind))
    assert reply.action == "cannot_answer" and stages == ["plan"] * 3


@pytest.mark.parametrize(
    ("recover", "invalid_response"), [(True, "schema"), (False, "schema"), (True, "length"), (True, "missing")]
)
def test_invalid_plan_retries_before_sql_and_counts_paid_calls(load_demo, recover, invalid_response):
    import json

    import httpx

    from sales_agent.model import OpenRouterModel

    invalid = GOOD.model_dump() | {"question": "Keluaran tidak valid"}
    payloads = [invalid, GOOD.model_dump(), {"sentences": [TEXT]}] if recover else [invalid] * 3
    requests = []

    def respond(request):
        requests.append(json.loads(request.content))
        choice = {"finish_reason": "stop", "message": {"content": json.dumps(payloads[len(requests) - 1])}}
        if len(requests) == 1 and invalid_response == "length":
            choice = {"finish_reason": "length", "message": {"content": '{"action": "query"'}}
        if len(requests) == 1 and invalid_response == "missing":
            choice = {"finish_reason": "stop", "message": {}}
        return httpx.Response(
            200,
            json={"choices": [choice], "usage": {"prompt_tokens": 11, "completion_tokens": 4, "cost": 0.001}},
        )

    stages = []
    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        reply = ask(
            OpenRouterModel("test", http=http),
            "kafe",
            QUESTION,
            today=TODAY,
            log=lambda kind, attrs: stages.append((kind, attrs)),
        )
    assert reply.action == ("query" if recover else "cannot_answer")
    assert reply.attempts == (2 if recover else 3)
    assert reply.usage == {"input_tokens": 33, "output_tokens": 12, "cost": pytest.approx(0.003)}
    assert [kind for kind, _ in stages] == (["plan", "plan", "guard", "execute", "answer"] if recover else ["plan"] * 3)
    assert "errors" in json.loads(requests[1]["messages"][-1]["content"])
    assert "Keluaran tidak valid" not in str(stages)
    if recover:
        assert reply.sentences == [TEXT]


def test_cross_year_trend_binds_each_month_to_its_own_row(load_demo):
    sql = (
        "SELECT * FROM (VALUES (DATE '2025-12-01', 1234.50), (DATE '2026-01-01', -20.75)) "
        "AS t(bulan, penjualan_neto) ORDER BY bulan"
    )
    plan = GOOD.model_copy(update={"result_shape": "table", "sql": sql})
    model = FakeModel([plan], [Answer(sentences=["Penjualan bulan pertama -20,75.", "Bulan berikutnya 1.234,50."])])
    reply = ask(model, "kafe", "Berapa penjualan neto tiap bulan dari Desember 2025 sampai Januari 2026?", today=TODAY)
    assert len(reply.sentences) == 2
    assert "Desember 2025" in reply.sentences[0] and "1.234,50" in reply.sentences[0]
    assert "Januari 2026" in reply.sentences[1] and "-20,75" in reply.sentences[1]


@pytest.mark.parametrize("finish, refusal", [("content_filter", None), ("stop", "Permintaan ditolak")])
def test_provider_refusal_is_not_retried(db, finish, refusal):
    import httpx

    from sales_agent.model import OpenRouterModel

    calls = []

    def refuse(request):
        calls.append(request)
        choice = {"finish_reason": finish, "message": {"content": None, "refusal": refusal}}
        return httpx.Response(200, json={"choices": [choice]})

    with httpx.Client(transport=httpx.MockTransport(refuse)) as http:
        with pytest.raises(ValueError, match="OpenRouter"):
            ask(OpenRouterModel("test", http=http), "kafe", QUESTION, today=TODAY, log=lambda *_: None)
    assert len(calls) == 1
