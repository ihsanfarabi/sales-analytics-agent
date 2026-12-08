import logging
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date
from typing import Literal
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from sales_agent.db import Mode, app_conn
from sales_agent.execute import QueryFailed, QueryResult, is_empty, run_query
from sales_agent.guard import Rejected, check_sql
from sales_agent.model import InvalidPlan, Model
from sales_agent.numbers import filter_sentences, monthly_sentences, scalar_sentence
from sales_agent.prompt import answer_messages, has_explicit_period, plan_messages
from sales_agent.telemetry import span

logger = logging.getLogger(__name__)

MAX_RETRIES = 2
NO_DATA = "Tidak ada data untuk pertanyaan itu."
CANNOT = "Maaf, pertanyaan itu belum bisa saya jawab dari data yang ada."


@dataclass
class AskResult:
    action: Literal["query", "ask", "cannot_answer"] = "cannot_answer"
    sentences: list[str] = field(default_factory=lambda: [CANNOT])
    dropped: list[str] = field(default_factory=list)
    sql: str | None = None
    result: QueryResult | None = None
    attempts: int = 0
    question_back: str | None = None
    usage: dict = field(default_factory=lambda: {"input_tokens": 0, "output_tokens": 0, "cost": 0.0})


def ask(
    model: Model,
    slug: str,
    question: str,
    *,
    mode: Mode = "views",
    today: date,
    clarification: str | None = None,
    log: Callable[[str, dict], None] | None = None,
) -> AskResult:
    result = AskResult()
    request_id = uuid4()
    errors = []
    prompt_question = question if clarification is None else f"{question}\nKlarifikasi: {clarification}"

    @contextmanager
    def step(kind):
        attributes = {"attempt": result.attempts}
        with span(kind, attributes):
            try:
                yield attributes
            except Exception as error:
                attributes["error_type"] = type(error).__name__
                raise
            finally:
                if log is not None:
                    log(kind, attributes.copy())
                else:
                    # A logging failure must allow the answer through and preserve the original error.
                    try:
                        with app_conn() as conn:
                            conn.execute(
                                "INSERT INTO app.steps (request_id, kind, payload) VALUES (%s,%s,%s)",
                                (request_id, kind, Jsonb(attributes)),
                            )
                    except psycopg.Error:
                        logger.warning("Gagal mencatat langkah %s.", kind, exc_info=True)

    def add_usage(usage):
        for key in result.usage:
            result.usage[key] += usage[key]

    root = {"request_id": str(request_id), "mode": mode}
    with span("ask", root):
        for attempt in range(1, MAX_RETRIES + 2):
            result.attempts = attempt
            with step("plan") as attrs:
                try:
                    plan, usage = model.plan(plan_messages(question, mode, today, clarification, errors))
                except InvalidPlan as error:
                    add_usage(error.usage)
                    attrs.update(error.usage, error_type="InvalidPlan")
                    errors.append(str(error))
                    continue
                add_usage(usage)
                attrs.update(usage, action=plan.action)
            if plan.action == "cannot_answer":
                break
            question_back = plan.question
            if plan.action == "query" and plan.period is not None:
                period = plan.period.strip().casefold()
                if not period or not any(period in msg.casefold() for msg in (question, clarification or "")):
                    if has_explicit_period(prompt_question):
                        errors.append(
                            "Pengguna sudah menyebut waktu. Periksa apakah itu periode laporan yang diminta. "
                            "Jika jelas, salin ungkapan waktu persis ke period dan gunakan dalam SQL. "
                            "Jika masih ambigu, pilih ask dan tanyakan bagian yang belum jelas."
                        )
                        continue
                    question_back = "Untuk periode apa Anda ingin menghitungnya?"
            if question_back:
                result.action = "ask"
                result.question_back = question_back
                result.sentences = [question_back]
                break
            try:
                with step("guard") as attrs:
                    sql = check_sql(plan.sql, mode)
                with step("execute") as attrs:
                    data = run_query(slug, mode, sql)
                    attrs.update(row_count=len(data.rows), truncated=data.truncated)
                    if plan.result_shape == "scalar" and (
                        len(data.columns) != 1 or len(data.rows) > 1 or data.truncated
                    ):
                        attrs["shape_mismatch"] = True
                        errors.append(
                            "Pengguna meminta satu nilai. Hitung satu total dalam SQL dengan filter yang sama. "
                            "Kembalikan satu kolom tanpa memecah hasil akhir per kelompok."
                        )
                        continue
            except (Rejected, QueryFailed) as error:
                errors.append(str(error))
                continue
            result.action, result.sql, result.result = "query", sql, data
            if is_empty(data):
                result.sentences = [NO_DATA]
                break
            with step("answer") as attrs:
                if plan.result_shape == "table" and (sentences := monthly_sentences(data)):
                    result.sentences = sentences
                    attrs.update(source="monthly_rows", dropped=0)
                    break
                answer, usage = model.answer(answer_messages(prompt_question, data))
                add_usage(usage)
                kept, result.dropped = filter_sentences(answer.sentences, data, prompt_question)
                result.sentences = kept or [scalar_sentence(data) or "Lihat hasil kueri pada tabel."]
                attrs.update(usage, dropped=len(result.dropped))
            break
        root.update(result.usage, attempts=result.attempts, action=result.action)
    return result
