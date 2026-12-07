from datetime import date
from decimal import Decimal

import pytest

from sales_agent.execute import QueryResult
from sales_agent.numbers import filter_sentences, supported


@pytest.fixture
def result():
    return QueryResult(
        ["neto", "rasio", "tanggal"],
        [(Decimal("1234567"), Decimal("0.125"), date(2026, 11, 3))],
        False,
    )


@pytest.mark.parametrize(
    "sentence",
    [
        "Penjualan neto Rp1.234.567.",
        "sekitar 1,2 juta",
        "sekitar 1,23 juta",
        "12,5%",
        "13 persen",
        "Penjualan meningkat.",
        "Pada 3 November 2026.",
        "Tanggal 03/11/2026 dan 2026-11-03.",
        "Pada November 2026.",
        "Pada tahun 2026.",
    ],
)
def test_supported(result, sentence):
    assert supported(sentence, result)


@pytest.mark.parametrize(
    "sentence",
    [
        "Rp1.300.000",
        "1,3 juta",
        "1,20 juta",
        "12 persen",
        "Total 57 faktur.",
        "Neto Rp1.234.567 dari 2 produk.",
        "Pada tahun 2024.",
        "Pada 11 Maret 2026.",
        "Tanggal 2026-11-04.",
        "Neto -Rp1.234.567.",
    ],
)
def test_unsupported(result, sentence):
    assert not supported(sentence, result)


def test_question_can_supply_only_the_year(result):
    question = "Berapa penjualan tahun 2024 untuk 30 produk?"
    assert supported("Penjualan tahun 2024 sekitar 1,2 juta.", result, question)
    assert not supported("Ada 30 produk.", result, question)
    assert not supported("Total Rp2024.", result, question)
    assert not supported("Pada 3 November 2024.", result, question)


def test_negative_rounding():
    result = QueryResult(["neto"], [(Decimal("-1250000"),)], False)
    assert supported("Neto -Rp1,3 juta.", result)
    assert supported("Neto Rp-1.250.000.", result)
    assert not supported("Neto Rp1,3 juta.", result)


def test_filter_preserves_order_and_question(result):
    sentences = ["Penjualan tahun 2024.", "Total 9.", "Penjualan neto Rp1.234.567.", "Total 8."]
    assert filter_sentences(sentences, result, "Berapa penjualan tahun 2024?") == (
        [sentences[0], sentences[2]],
        [sentences[1], sentences[3]],
    )
