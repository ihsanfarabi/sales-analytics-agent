"""Periksa angka dalam setiap kalimat jawaban terhadap hasil kueri."""

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext

from sales_agent.execute import QueryResult

_MONTHS = {
    name: month
    for month, names in enumerate(
        (
            "januari jan",
            "februari feb",
            "maret mar",
            "april apr",
            "mei",
            "juni jun",
            "juli jul",
            "agustus agu agt",
            "september sep sept",
            "oktober okt",
            "november nov",
            "desember des",
        ),
        start=1,
    )
    for name in names.split()
}
_DATE = re.compile(
    r"(?<![\w/-])(?P<iso_year>\d{4})-(?P<iso_month>\d{2})(?:-(?P<iso_day>\d{2}))?(?!\w|-\d)"
    r"|(?<![\w/])(?P<day>\d{1,2})/(?P<month>\d{1,2})/(?P<year>\d{4})(?![\w/])"
    rf"|(?<!\w)(?:(?P<word_day>\d{{1,2}})\s+)?(?P<month_name>{'|'.join(_MONTHS)})\.?\s+(?P<word_year>\d{{4}})\b",
    re.IGNORECASE,
)
_YEAR = re.compile(r"\b(?:tahun|pada|sejak|hingga|sampai|sepanjang|periode|awal|akhir)\s+(\d{4})\b", re.IGNORECASE)
_QUESTION_YEAR = re.compile(r"(?<![\w.,])\d{4}(?!\w|[.,]\d)")
_UNITS = {"ribu": -3, "rb": -3, "juta": -6, "jt": -6, "miliar": -9, "triliun": -12}
_AMOUNT = r"(?P<amount>(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?)"
_SIGN = r"[-−+]?"
_PERCENTAGE_NAMES = {"persen", "persentase", "percent", "percentage", "pct"}
_RATIO_NAMES = {"rasio", "ratio"}
_PERCENT = re.compile(rf"(?<![\w.,])(?P<sign>{_SIGN}){_AMOUNT}\s*(?:%|persen\b)", re.IGNORECASE)
_MONEY = re.compile(
    rf"(?<![\w.,])(?P<sign>{_SIGN})(?:(?:Rp|IDR)\.?\s*(?P<after_currency>{_SIGN}))?{_AMOUNT}"
    rf"(?:\s*(?P<unit>{'|'.join(_UNITS)})\b)?(?!\w|[.,]\d)",
    re.IGNORECASE,
)


def _date_parts(match: re.Match) -> tuple[int, int, int | None]:
    if match["iso_year"]:
        return int(match["iso_year"]), int(match["iso_month"]), int(match["iso_day"]) if match["iso_day"] else None
    if match["year"]:
        return int(match["year"]), int(match["month"]), int(match["day"])
    return (
        int(match["word_year"]),
        _MONTHS[match["month_name"].lower()],
        int(match["word_day"]) if match["word_day"] else None,
    )


def _matches_amount(match: re.Match, numbers: set[Decimal], scale: int) -> bool:
    sign = match["sign"]
    if after_currency := match.groupdict().get("after_currency"):
        if sign:
            return False
        sign = after_currency
    amount = match["amount"].replace(".", "").replace(",", ".")
    claimed = Decimal(sign.replace("−", "-") + amount)
    quantum = Decimal((0, (1,), claimed.as_tuple().exponent))
    with localcontext(rounding=ROUND_HALF_UP) as ctx:
        for value in numbers:
            # Sisakan satu digit untuk hasil pembulatan seperti 9,99 menjadi 10.
            ctx.prec = max(len(value.as_tuple().digits), value.adjusted() + scale - quantum.as_tuple().exponent + 2)
            if value.scaleb(scale).quantize(quantum) == claimed:
                return True
    return False


def supported(sentence: str, result: QueryResult, question: str = "") -> bool:
    """Terima kalimat jika semua angka didukung hasil kueri atau tahun dalam pertanyaan."""
    numbers, ratios, percentages = set(), set(), set()
    dates, labels = set(), set()
    for index, column in enumerate(result.columns):
        words = set(re.findall(r"[^\W_]+", column.casefold()))
        is_percentage = bool(words & _PERCENTAGE_NAMES) or "%" in column
        is_ratio = bool(words & _RATIO_NAMES)
        for row in result.rows:
            value = row[index]
            if isinstance(value, date):
                dates.update(((value.year, value.month, value.day), (value.year, value.month, None)))
            elif isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
                number = Decimal(str(value))
                if number.is_finite():
                    numbers.add(number)
                    if is_percentage:
                        percentages.add(number)
                    elif is_ratio or number.copy_abs() <= 1:
                        ratios.add(number)
            elif isinstance(value, str) and value in sentence and re.search(r"\d", value):
                if any(ch.isalpha() for ch in value) and not any(
                    pattern.fullmatch(value) for pattern in (_MONEY, _PERCENT, _DATE, _YEAR)
                ):
                    labels.add(value)

    text = sentence
    if labels:
        # Terima angka dalam label utuh yang ada di hasil, misalnya nomor faktur.
        alternatives = "|".join(re.escape(label) for label in sorted(labels, key=len, reverse=True))
        text = re.sub(rf"(?<![\w-])(?:{alternatives})(?![\w-])", " ", text)
    if any(_date_parts(match) not in dates for match in _DATE.finditer(text)):
        return False
    text = _DATE.sub(" ", text)
    years = {int(year) for year in _QUESTION_YEAR.findall(question)} | {y for y, _, _ in dates}

    # Pertahankan tahun yang belum dikenal agar tetap diperiksa sebagai angka hasil SQL.
    text = _YEAR.sub(lambda m: " " if int(m[1]) in years else m[0], text)
    for match in _PERCENT.finditer(text):
        if not (_matches_amount(match, percentages, 0) or _matches_amount(match, ratios, 2)):
            return False
    text = _PERCENT.sub(" ", text)
    for match in _MONEY.finditer(text):
        scale = _UNITS[match["unit"].lower()] if match["unit"] else 0
        if not _matches_amount(match, numbers, scale):
            return False
    return not re.search(r"\d", _MONEY.sub(" ", text))


def filter_sentences(sentences: list[str], result: QueryResult, question: str = "") -> tuple[list[str], list[str]]:
    """Pisahkan kalimat yang lolos dan yang dibuang sesuai urutan semula."""
    kept: list[str] = []
    dropped: list[str] = []
    for sentence in sentences:
        (kept if supported(sentence, result, question) else dropped).append(sentence)
    return kept, dropped
