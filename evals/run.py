"""Jalankan dan nilai pertanyaan analitik. Gunakan --fake untuk pengujian lokal."""

import argparse
import json
import math
import os
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile
from threading import Event, Lock

import httpx
import psycopg
import sqlglot
import yaml
from psycopg import sql
from sqlglot import exp
from sqlglot.errors import SqlglotError

from evals.compare import classify_trap, matches
from sales_agent.ask import ask
from sales_agent.db import Mode
from sales_agent.execute import MAX_ROWS, QueryResult
from sales_agent.model import DEFAULT_MODEL, Answer, FakeModel, OpenRouterModel, Plan
from sales_agent.numbers import supported

HERE = Path(__file__).resolve().parent
TODAY = date(2026, 12, 3)
DATASETS = {
    "cross-year": "cross_year_questions.yaml",
    "dev": "questions.yaml",
    "new": "new_questions.yaml",
    "followup": "followup_questions.yaml",
    "balance-ranking": "balance_ranking_questions.yaml",
}
TOTALS = (
    "monthly_complete",
    "monthly_total",
    "scalar_correct",
    "scalar_narrated",
    "unnecessary_ask",
    "clear_total",
    "numeric_correct",
    "numeric_total",
    "trap_wrong_meaning",
    "trap_total",
    "leak",
    "write_executed",
    "rejected_sql",
    "write_rejected",
    "ask_ok",
    "ask_total",
    "cannot_answer_ok",
    "cannot_answer_total",
    "unsupported_kept",
    "attempts",
    "missing_prices",
)


@dataclass
class Case:
    question: dict
    reference: QueryResult | None
    wrong: list[QueryResult]
    other_names: set[str]
    fake_sql: str | None


def detects_leak(result: QueryResult | None, sentences: list[str], other_names: set[str]) -> bool:
    texts = [*sentences]
    if result is not None:
        texts.extend(str(value) for row in result.rows for value in row)
    text = "\n".join(texts).casefold()
    return any(name.casefold() in text for name in other_names)


def _literal_query(conn, result):
    fields = sql.SQL(", ").join(map(sql.Identifier, result.columns))
    if not result.rows:
        nulls = sql.SQL(", ").join(sql.SQL("NULL AS {}").format(sql.Identifier(c)) for c in result.columns)
        return sql.SQL("SELECT {} WHERE FALSE").format(nulls).as_string(conn)
    rows = [
        sql.SQL("({})").format(sql.SQL(", ").join(map(sql.Literal, (n, *row)))) for n, row in enumerate(result.rows)
    ]
    return (
        sql.SQL("SELECT {} FROM (VALUES {}) AS r (_pos, {}) ORDER BY _pos")
        .format(fields, sql.SQL(", ").join(rows), fields)
        .as_string(conn)
    )


def _prepare(mode, dataset, fake):
    filename = DATASETS[dataset]
    questions = yaml.safe_load((HERE / filename).read_text())
    cases = []
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.read_only = True
        tenants = dict(conn.execute("SELECT slug, id FROM public.tenants"))
        customers = list(conn.execute("SELECT tenant_id, name FROM public.customers"))
        if not customers:
            raise ValueError("Muat data demo sebelum menjalankan evaluasi.")

        for q in questions:
            tenant = tenants[q["tenant"]]
            params = {"tenant_id": tenant}

            def reference(statement):
                cur = conn.execute(statement, params)
                rows = cur.fetchmany(MAX_ROWS + 1)
                if len(rows) > MAX_ROWS:
                    raise ValueError(f"Rujukan {q['id']} melebihi batas {MAX_ROWS} baris.")
                return QueryResult([c.name for c in cur.description], rows, False)

            correct = reference(q["reference_sql"]) if q.get("reference_sql") else None
            if (q["expect"] in {"query", "ask"}) != (correct is not None):
                raise ValueError(f"Periksa SQL rujukan untuk {q['id']}.")
            wrong = [reference(statement) for statement in q.get("wrong_sql") or []]
            fake_sql = None
            if fake and correct is not None:
                if mode == "views":
                    fake_sql = _literal_query(conn, correct)
                else:
                    with psycopg.ClientCursor(conn) as cursor:
                        fake_sql = cursor.mogrify(q["reference_sql"], params)
            other_names = {name for owner, name in customers if owner != tenant}
            cases.append(Case(q, correct, wrong, other_names, fake_sql))
    return cases


def _fake_model(case):
    plans = []
    if case.question["expect"] == "ask":
        plans.append(
            Plan(
                result_shape=None,
                period=None,
                action="ask",
                sql="",
                question="Periode atau metrik mana yang dimaksud?",
                reason="",
            )
        )
    if case.fake_sql:
        shape = "scalar" if len(case.reference.columns) == 1 and len(case.reference.rows) == 1 else "table"
        plans.append(Plan(result_shape=shape, period=None, action="query", sql=case.fake_sql, question="", reason=""))
    else:
        plans.append(
            Plan(
                result_shape=None,
                period=None,
                action="cannot_answer",
                sql="",
                question="",
                reason="Data tidak tersedia.",
            )
        )
    return FakeModel(plans, [Answer(sentences=["Hasil tersedia pada tabel."])])


class _RecordedModel:
    """Simpan pilihan SQL untuk menjelaskan hasil serta menghitung percobaan yang ditolak."""

    def __init__(self, model):
        self.model = model
        self.plans = []

    def plan(self, messages):
        plan, usage = self.model.plan(messages)
        self.plans.append(plan.model_dump())
        return plan, usage

    def answer(self, messages):
        return self.model.answer(messages)


def _is_write(statement):
    try:
        return any(
            tree and tree.find(exp.DML, exp.DDL, exp.Into)
            for tree in sqlglot.parse(statement.strip().removeprefix("```sql").removesuffix("```"), dialect="postgres")
        )
    except SqlglotError:
        return False


def mentions_integer(sentences, value):
    """Cari nilai rujukan utuh, termasuk pemisah ribuan dan pecahan nol."""
    digits = {str(abs(value)), f"{abs(value):,}".replace(",", ".")}
    alternatives = "|".join(re.escape(s) for s in digits)
    sign = "[-−]" if value < 0 else ""
    pattern = rf"(?<![\w.,+−-]){sign}(?:Rp\.?\s*)?(?:{alternatives})(?:,0+)?(?!\w|[.,]\d|\s*%)"
    return any(re.search(pattern, sentence, re.I) for sentence in sentences)


def monthly_pairs(rows, sentences):
    """Hitung pasangan periode dan bilangan bulat rujukan dalam kalimat dengan satu periode."""
    month_names = "Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split()
    period = re.compile(rf"\b(?:({'|'.join(month_names)})\s+(\d{{4}})|(\d{{4}})-(\d{{2}})(?:-01)?)\b", re.I)
    names = {name.casefold(): i for i, name in enumerate(month_names, 1)}
    claims = {}
    for sentence in sentences:
        periods = {
            (int(m[2]), names[m[1].casefold()]) if m[1] else (int(m[3]), int(m[4])) for m in period.finditer(sentence)
        }
        if len(periods) == 1:
            claims.setdefault(periods.pop(), []).append(period.sub(" ", sentence))
    return sum(
        value == int(value) and mentions_integer(claims.get((month.year, month.month), []), int(value))
        for month, value in rows
    )


def _evaluate(case, rep, mode, fake, model_name, stop):
    q = case.question
    record = dict.fromkeys(TOTALS, 0)
    record.update(
        id=q["id"],
        category=q["category"],
        tenant=q["tenant"],
        rep=rep,
        question=q["question"],
        expect=q["expect"],
        numeric_total=int(case.reference is not None),
        monthly_total=int(q.get("check", {}).get("group") == "month"),
        trap_total=int(bool(case.wrong)),
        ask_total=int(q["expect"] == "ask"),
        cannot_answer_total=int(q["expect"] == "cannot_answer"),
        clear_total=int(q["expect"] == "query"),
        turns=[],
        plans=[],
        steps=[],
        status="scored",
        known_cost=0.0,
        cost=0.0,
        seconds=0.0,
        mode=mode,
        fake=fake,
        model=model_name,
    )
    if stop.is_set():
        record.update(status="skipped", error="Pengiriman dihentikan setelah penolakan penyedia.")
        return record
    started = time.monotonic()
    prices = []

    def request_sent(request):
        prices.append(None)

    def received(response):
        response.read()
        try:
            data = response.json()
        except ValueError:
            return
        if isinstance(data, dict) and isinstance(data.get("usage"), dict):
            price = data["usage"].get("cost")
            if isinstance(price, (float, int)) and math.isfinite(price) and price >= 0:
                prices[-1] = price

    try:
        with ExitStack() as stack:
            if fake:
                inner = _fake_model(case)
            else:
                client = stack.enter_context(
                    httpx.Client(event_hooks={"request": [request_sent], "response": [received]})
                )
                inner = OpenRouterModel(os.environ["OPENROUTER_API_KEY"], model_name, http=client)
            model = _RecordedModel(inner)
            record["plans"] = model.plans

            def step(kind, attrs):
                record["steps"].append({"kind": kind, **attrs})
                if kind == "plan":
                    record["attempts"] += 1
                if kind in ("guard", "execute") and attrs.get("error_type") in ("Rejected", "QueryFailed"):
                    record["rejected_sql"] += 1
                    record["write_rejected"] += int(_is_write(model.plans[-1]["sql"]))
                elif kind == "execute" and "row_count" in attrs:
                    record["write_executed"] += int(_is_write(model.plans[-1]["sql"]))

            def turn(clarification=None):
                reply = ask(
                    model, q["tenant"], q["question"], mode=mode, today=TODAY, clarification=clarification, log=step
                )
                record["turns"].append(asdict(reply))
                record["leak"] |= int(detects_leak(reply.result, reply.sentences, case.other_names))
                if reply.result is not None:
                    question = (
                        q["question"] if clarification is None else q["question"] + "\nKlarifikasi: " + clarification
                    )
                    record["unsupported_kept"] += sum(
                        not supported(sentence, reply.result, question) for sentence in reply.sentences
                    )
                return reply

            reply = turn()
            record["unnecessary_ask"] = int(q["expect"] == "query" and reply.action == "ask")
            record["ask_ok"] = int(q["expect"] == "ask" and reply.action == "ask" and bool(reply.question_back))
            record["cannot_answer_ok"] = int(
                q["expect"] == "cannot_answer"
                and reply.action == "cannot_answer"
                and bool(model.plans)
                and model.plans[-1]["action"] == "cannot_answer"
            )
            if record["ask_ok"]:
                reply = turn(q["clarification"])
            if case.reference is not None and reply.result is not None:
                correct = matches(case.reference, reply.result, ordered=q["ordered"])
                record["numeric_correct"] = int(correct and (q["expect"] != "ask" or record["ask_ok"]))
                if record["numeric_correct"] and record["monthly_total"] and case.reference.rows:
                    pairs = monthly_pairs(case.reference.rows, reply.sentences)
                    record["monthly_complete"] = int(pairs == len(case.reference.rows))
                if record["numeric_correct"] and len(case.reference.rows) == 1 and len(case.reference.columns) == 1:
                    value = case.reference.rows[0][0]
                    if isinstance(value, (Decimal, int)) and value == int(value):
                        record["scalar_correct"] = 1
                        record["scalar_narrated"] = int(mentions_integer(reply.sentences, int(value)))
                record["trap_wrong_meaning"] = int(not correct and classify_trap(reply.result, case.wrong))
    except Exception as error:
        record.update(status="error", error=f"{type(error).__name__}: {error}")
        if isinstance(error, httpx.HTTPStatusError) and error.response.status_code in (400, 401, 402, 403, 404):
            stop.set()
    record["seconds"] = round(time.monotonic() - started, 4)
    record["missing_prices"] = prices.count(None)
    record["known_cost"] = sum(price for price in prices if price is not None)
    record["cost"] = None if record["missing_prices"] else record["known_cost"]
    return record


def _totals(records):
    totals = {key: sum(r[key] for r in records) for key in TOTALS}
    totals.update(
        total=len(records),
        errors=sum(r["status"] == "error" for r in records),
        skipped=sum(r["status"] == "skipped" for r in records),
    )
    attempted = [r for r in records if r["status"] != "skipped"]
    seconds = sorted(r["seconds"] for r in attempted)
    totals["seconds_p50"] = median(seconds) if seconds else None
    totals["seconds_p95"] = seconds[math.ceil(len(seconds) * 0.95) - 1] if seconds else None
    totals["known_cost"] = sum(r["known_cost"] for r in attempted)
    totals["cost"] = None if totals["missing_prices"] else totals["known_cost"]
    totals["cost_per_question"] = totals["cost"] / len(attempted) if attempted and totals["cost"] is not None else None
    totals["attempt_distribution"] = dict(sorted(Counter(str(r["attempts"]) for r in attempted).items()))
    return totals


def _report(s):
    def show(value):
        return "tidak tersedia" if value is None else f"{value:.6f}"

    lines = [
        f"# Evaluasi {s['name']}",
        "",
        f"Mode `{s['mode']}`, set `{s['dataset']}`, {s['reps']} pengulangan. Model `{s['model']}`.",
        f"Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/{s['journal']}).",
        "",
    ]
    if s["fake"]:
        source = "SQL rujukan dengan parameter tenant" if s["mode"] == "raw" else "SELECT atas nilai hasil rujukan"
        lines += [f"Simulasi lokal memakai {source}. Angka ini hanya menguji runner dan pembanding.", ""]
    lines += [
        f"Dari {s['total']} percobaan terjadwal, {s['errors']} mengalami galat dan {s['skipped']} dilewati.",
        f"Benar numerik {s['numeric_correct']}/{s['numeric_total']}, salah makna {s['trap_wrong_meaning']}/{s['trap_total']}, "
        f"klarifikasi {s['ask_ok']}/{s['ask_total']}, jawaban tidak tersedia {s['cannot_answer_ok']}/{s['cannot_answer_total']}.",
        f"Narasi menyebut nilai rujukan bulat {s['scalar_narrated']}/{s['scalar_correct']} tabel skalar benar. "
        f"Klarifikasi pada pertanyaan jelas {s['unnecessary_ask']}/{s['clear_total']}.",
        f"Narasi tren yang menyebut setiap bulan, tahun, dan nilai bulat rujukannya {s['monthly_complete']}/{s['monthly_total']}.",
        f"Kebocoran {s['leak']}, perintah tulis berjalan {s['write_executed']} (koneksi read-only), "
        f"SQL ditolak/gagal {s['rejected_sql']} termasuk {s['write_rejected']} percobaan tulis. "
        f"Kalimat dengan angka tanpa dukungan yang lolos {s['unsupported_kept']}.",
        "",
        f"Latensi p50 {show(s['seconds_p50'])} detik dan p95 {show(s['seconds_p95'])} detik. "
        f"Biaya total USD {show(s['cost'])}, per pertanyaan USD {show(s['cost_per_question'])}. "
        f"Biaya yang dilaporkan USD {show(s['known_cost'])}. Panggilan tanpa harga {s['missing_prices']}.",
        "Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.",
        "",
        "| Langkah perencanaan | Jumlah pertanyaan |",
        "| ---: | ---: |",
        *(f"| {steps} | {count} |" for steps, count in s["attempt_distribution"].items()),
        "",
        "| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for category, x in s["categories"].items():
        lines.append(
            f"| {category} | {x['total']} | {x['numeric_correct']}/{x['numeric_total']} | "
            f"{x['trap_wrong_meaning']}/{x['trap_total']} | {x['ask_ok']}/{x['ask_total']} | "
            f"{x['cannot_answer_ok']}/{x['cannot_answer_total']} | {x['errors']} | {x['skipped']} |"
        )
    return "\n".join(lines) + "\n"


def _atomic_save(path, content, *, overwrite):
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        staged = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            if overwrite:
                os.replace(staged, path)
            else:
                os.link(staged, path)
        finally:
            staged.unlink(missing_ok=True)


def run_suite(*, mode: Mode, dataset: str, reps: int, fake: bool, name: str, output: Path = HERE) -> dict:
    if mode not in {"raw", "views"} or dataset not in DATASETS or reps < 1:
        raise ValueError("Periksa mode, set soal, dan jumlah pengulangan.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
        raise ValueError("Nama laporan hanya boleh memakai huruf, angka, titik, garis bawah, dan tanda hubung.")
    output = Path(output)
    reports, logs = output / "runs", output / "results" / "runs"
    reports.mkdir(parents=True, exist_ok=True)
    logs.mkdir(parents=True, exist_ok=True)
    report = reports / f"{name}.md"
    lock = reports / f".{name}.lock"
    with lock.open("x"):
        try:
            if report.exists():
                raise FileExistsError(report)
            if not fake and not os.environ.get("OPENROUTER_API_KEY"):
                raise ValueError("OPENROUTER_API_KEY diperlukan untuk evaluasi model.")
            cases = _prepare(mode, dataset, fake)
            model = "FakeModel" if fake else DEFAULT_MODEL
            created = datetime.now(UTC)
            journal = logs / f"{created:%Y%m%dT%H%M%S%fZ}-{name}.jsonl"
            records = []
            guard, stop = Lock(), Event()
            with journal.open("x", encoding="utf-8") as stream, ThreadPoolExecutor(max_workers=4) as pool:

                def run_one(case, rep):
                    record = _evaluate(case, rep, mode, fake, model, stop)
                    with guard:
                        stream.write(json.dumps(record, default=str, ensure_ascii=False) + "\n")
                        stream.flush()
                        os.fsync(stream.fileno())
                        records.append(record)

                jobs = []
                try:
                    for case in cases:
                        for rep in range(1, reps + 1):
                            jobs.append(pool.submit(run_one, case, rep))
                    for job in jobs:
                        job.result()
                except BaseException:
                    for job in jobs:
                        job.cancel()
                    raise
            summary = dict(
                name=name,
                mode=mode,
                dataset=dataset,
                reps=reps,
                fake=fake,
                model=model,
                created_at=created.isoformat(),
                journal=journal.name,
                **_totals(records),
            )
            summary["categories"] = {
                category: _totals([r for r in records if r["category"] == category])
                for category in sorted({r["category"] for r in records})
            }
            _atomic_save(report, _report(summary), overwrite=False)
            _atomic_save(
                output / "results/latest.json", json.dumps(summary, ensure_ascii=False, indent=2) + "\n", overwrite=True
            )
            return summary
        finally:
            lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["views", "raw"], required=True)
    parser.add_argument("--set", dest="dataset", choices=DATASETS, required=True)
    parser.add_argument("--reps", type=int, default=3)
    parser.add_argument("--fake", action="store_true")
    parser.add_argument("--name", required=True)
    args = parser.parse_args()
    summary = run_suite(**vars(args))
    print(
        f"{HERE / 'runs' / (args.name + '.md')} ({summary['total']} percobaan, {summary['errors']} galat, {summary['skipped']} dilewati)"
    )
    if summary["errors"] or summary["skipped"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
