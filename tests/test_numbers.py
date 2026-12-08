from datetime import date
from decimal import Decimal

import pytest

from sales_agent.execute import QueryResult
from sales_agent.numbers import filter_sentences, monthly_sentences, scalar_sentence, supported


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


@pytest.mark.parametrize("column", ["persen_diskon", "persentase", "discount_percent", "pct", "Percentage"])
def test_percentage_points_are_already_scaled(column):
    result = QueryResult([column], [(Decimal("12.5"),), (Decimal("0.125"),)], False)
    assert supported("Diskon 12,5%.", result)
    assert supported("Diskon 0,125 persen.", result)
    assert not supported("Diskon 1.250%.", result)
    assert not supported("Diskon 1.250 persen.", result)


@pytest.mark.parametrize("column", ["rasio_diskon", "sales_ratio"])
def test_ratio_column_converts_to_percent_above_one(column):
    result = QueryResult([column], [(Decimal("1.25"),)], False)
    assert supported("Penjualan 125%.", result)
    assert not supported("Penjualan 1,25%.", result)


def test_generic_fraction_can_supply_percent():
    result = QueryResult(["nilai"], [(Decimal("0.125"),)], False)
    assert supported("Diskon 12,5%.", result)


def test_unrelated_large_number_cannot_supply_percent():
    result = QueryResult(["neto", "persen_diskon"], [(100, Decimal("0.125"))], False)
    assert not supported("Diskon 10.000%.", result)
    assert not supported("Diskon 12,5%.", result)


def test_integer_one_cannot_supply_percent():
    result = QueryResult(["jumlah_faktur", "neto"], [(1, Decimal("1500000"))], False)
    assert not supported("Penjualan naik 100%.", result)


def test_rounding_cannot_shift_value_more_than_five_percent():
    result = QueryResult(["neto"], [(Decimal("1500000"),)], False)
    assert supported("Penjualan neto Rp1,5 juta.", result)
    assert not supported("Penjualan neto sekitar Rp2 juta.", result)


def test_returned_identifiers_only_support_the_complete_label():
    result = QueryResult(["pelanggan", "faktur", "neto"], [("Pelanggan Kafe 09", "KF-0127", 100000)], False)
    assert supported("Pelanggan Kafe 09 mencatat Rp100.000 pada faktur KF-0127.", result)
    assert not supported("Pelanggan Kafe 08 mencatat Rp100.000.", result)
    assert not supported("Ada 9 pelanggan dan 127 faktur.", result)
    assert not supported("Pelanggan Kafe 09 mencatat Rp101.000.", result)
    assert not supported("Faktur XKF-0127 milik pelanggan lain.", result)
    assert not supported("Faktur KF-0127A milik pelanggan lain.", result)


def test_text_that_only_formats_a_number_does_not_supply_a_numeric_claim():
    result = QueryResult(["kode"], [("09",), ("Rp100.000",), ("1 juta",)], False)
    assert not supported("Ada 09 faktur.", result)
    assert not supported("Totalnya Rp100.000.", result)
    assert not supported("Sekitar 1 juta.", result)


def test_month_of_report_can_qualify_a_returned_value():
    result = QueryResult(["ppn"], [(2386984,)], False)
    question = "Berapa PPN keluaran untuk Juni 2026?"
    assert supported("PPN keluaran untuk Juni 2026 adalah Rp2.386.984.", result, question)
    assert not supported("PPN keluaran untuk Juni 2026 adalah Rp2.386.985.", result, question)
    assert not supported("PPN keluaran untuk Juli 2026 adalah Rp2.386.984.", result, question)
    assert not supported("Faktur jatuh tempo pada 2 Juni 2026.", result, question)
    assert not supported("Faktur jatuh tempo pada Juni 2026.", result, question)
    assert not supported("PPN keluaran untuk Juni 2026 adalah Rp2026.", result, question)
    assert not supported(
        "PPN keluaran untuk Juni 2026 adalah Rp2.386.984.", result, "Bandingkan Juni 2026 dan Juli 2026."
    )


def test_scalar_fallback_preserves_precision_and_sign():
    result = QueryResult(["nilai"], [(Decimal("-1234567.0450"),)], False)
    sentence = scalar_sentence(result)
    assert sentence == "Hasilnya sebesar -1.234.567,0450." and supported(sentence, result)


@pytest.mark.parametrize(
    "result",
    [
        QueryResult(["nilai"], [(1,), (2,)], False),
        QueryResult(["nilai"], [(1,)], True),
        QueryResult(["nilai", "unit"], [(3, 1)], False),
        QueryResult(["label"], [("123",)], False),
    ],
)
def test_scalar_fallback_requires_one_complete_numeric_cell(result):
    assert scalar_sentence(result) is None


def test_monthly_rows_support_reordered_columns_multiple_metrics_and_missing_values():
    data = QueryResult(
        ["jumlah_faktur", "bulan", "nilai_retur"], [(0, "2025-12", None), (7, "2026-01", Decimal("-90.20"))], True
    )
    text = monthly_sentences(data)
    assert text == [
        "Pada Desember 2025, jumlah faktur 0, nilai retur tidak tersedia.",
        "Pada Januari 2026, jumlah faktur 7, nilai retur -90,20.",
        "Tabel hanya memuat sebagian hasil.",
    ]
    assert all(supported(sentence, data) for sentence in text)


@pytest.mark.parametrize(
    "data",
    [
        QueryResult(["tanggal", "nilai"], [(date(2025, 12, 1), 10)], False),
        QueryResult(["bulan", "nilai"], [(date(2025, 12, 15), 10)], False),
        QueryResult(["bulan", "nilai"], [("2025-13", 10)], False),
        QueryResult(["bulan", "nilai"], [(date(2025, 12, 1), 10)] * 2, False),
        QueryResult(["bulan", "pelanggan"], [(date(2025, 12, 1), "Pelanggan Kafe 01")], False),
    ],
)
def test_other_result_shapes_keep_normal_narration(data):
    assert monthly_sentences(data) == []
