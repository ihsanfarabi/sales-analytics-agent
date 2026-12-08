"""Check the numbers in each answer sentence against the query results."""

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext

from sales_agent.execute import QueryResult

_MONTH_SPELLINGS = (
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
)
MONTH_NAMES = tuple(names.split()[0].capitalize() for names in _MONTH_SPELLINGS)
_MONTHS = {name: month for month, names in enumerate(_MONTH_SPELLINGS, start=1) for name in names.split()}
_DATE = re.compile(
    r"(?<![\w/-])(?P<iso_year>\d{4})-(?P<iso_month>\d{2})(?:-(?P<iso_day>\d{2}))?(?!\w|-\d)"
    r"|(?<![\w/])(?P<day>\d{1,2})/(?P<month>\d{1,2})/(?P<year>\d{4})(?![\w/])"
    rf"|(?<!\w)(?:(?P<word_day>\d{{1,2}})\s+)?(?P<month_name>{'|'.join(_MONTHS)})\.?\s+(?P<word_year>\d{{4}})\b",
    re.IGNORECASE,
)
_REPORT_METRIC = (
    r"(?:(?:total|jumlah|nilai)\s+)?(?:penjualan(?:\s+(?:bruto|neto))?|ppn keluaran|diskon|retur|jumlah faktur)"
)
_REPORT_PREFIX = re.compile(rf"{_REPORT_METRIC}\s+(?:pada|untuk|selama|di)\s+(?:bulan\s+)?", re.I)
_MONTH_WORD = re.compile(rf"\b(?:{'|'.join(_MONTHS)})\b", re.I)
_YEAR = re.compile(r"\b(?:tahun|pada|sejak|hingga|sampai|sepanjang|periode|awal|akhir)\s+(\d{4})\b", re.IGNORECASE)
_QUESTION_YEAR = re.compile(r"(?<![\w.,])\d{4}(?!\w|[.,]\d)")
_UNITS = {"ribu": -3, "rb": -3, "juta": -6, "jt": -6, "miliar": -9, "triliun": -12}
_AMOUNT = r"(?P<amount>(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?)"
_SIGN = r"[-−+]?"
# Rounding can shorten a number if it changes the value by at most 5%.
_MAX_ROUNDING = Decimal("0.05")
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
            # Allow an extra digit when rounding values such as 9.99 to 10.
            ctx.prec = max(len(value.as_tuple().digits), value.adjusted() + scale - quantum.as_tuple().exponent + 2)
            scaled = value.scaleb(scale)
            if scaled.quantize(quantum) == claimed and abs(scaled - claimed) <= abs(scaled) * _MAX_ROUNDING:
                return True
    return False


def _formatted_number(value) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    number = Decimal(str(value))
    if not number.is_finite():
        return None
    return format(number, ",f").translate(str.maketrans(",.", ".,"))


def scalar_sentence(result: QueryResult) -> str | None:
    """Copy a single numeric value exactly, without inferring units or adding rows."""
    if result.truncated or len(result.rows) != 1 or len(result.columns) != 1:
        return None
    value = _formatted_number(result.rows[0][0])
    return f"Hasilnya sebesar {value}." if value is not None else None


def _month_column(column: str) -> bool:
    return bool({"bulan", "month"} & set(column.casefold().split("_")))


def _month_start(value) -> date | None:
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}(?:-01)?", value):
        try:
            value = date.fromisoformat(value[:7] + "-01")
        except ValueError:
            return None
    if isinstance(value, date) and value.day == 1:
        return date(value.year, value.month, 1)
    return None


def monthly_sentences(result: QueryResult) -> list[str]:
    """Read the month and all numeric metrics from each row in table order."""
    months = [
        i
        for i, name in enumerate(result.columns)
        if _month_column(name) and all(_month_start(row[i]) for row in result.rows)
    ]
    if len(months) != 1 or len(result.columns) < 2 or not result.rows:
        return []
    index = months[0]
    metrics = [(i, name.replace("_", " ")) for i, name in enumerate(result.columns) if i != index]
    seen = set()
    sentences = []
    for row in result.rows:
        month = _month_start(row[index])
        if month in seen:
            return []
        seen.add(month)
        parts = []
        for i, name in metrics:
            value = "tidak tersedia" if row[i] is None else _formatted_number(row[i])
            if value is None or not re.fullmatch(r"[^\W\d_]+(?: [^\W\d_]+)*", name):
                return []
            parts.append(f"{name} {value}")
        sentences.append(f"Pada {MONTH_NAMES[month.month - 1]} {month.year}, {', '.join(parts)}.")
    if result.truncated:
        sentences.append("Tabel hanya memuat sebagian hasil.")
    return sentences


def _report_month(match, sentence, question):
    # Accept a single month as the reporting period for a metric. Event dates need separate evidence.
    if not match["month_name"] or match["word_day"] or not _REPORT_PREFIX.fullmatch(sentence[: match.start()]):
        return False
    if len(_MONTH_WORD.findall(question)) != 1 or re.search(
        r"\b(?:sejak|hingga|sampai|sebelum|sesudah|setelah tanggal)\b", question, re.I
    ):
        return False
    periods = [_date_parts(item) for item in _DATE.finditer(question)]
    return periods == [_date_parts(match)]


def supported(sentence: str, result: QueryResult, question: str = "") -> bool:
    """Accept a sentence if the query results or the period in the question support every number."""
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
            elif isinstance(value, str) and _month_column(column) and (month := _month_start(value)):
                dates.add((month.year, month.month, None))
            elif isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
                number = Decimal(str(value))
                if number.is_finite():
                    numbers.add(number)
                    if is_percentage:
                        percentages.add(number)
                    # An integer count, such as one invoice, cannot by itself support a claim of 100%.
                    elif is_ratio or (number.copy_abs() <= 1 and number != number.to_integral_value()):
                        ratios.add(number)
            elif isinstance(value, str) and value in sentence and re.search(r"\d", value):
                if any(ch.isalpha() for ch in value) and not any(
                    pattern.fullmatch(value) for pattern in (_MONEY, _PERCENT, _DATE, _YEAR)
                ):
                    labels.add(value)

    text = sentence
    if labels:
        # Accept digits within a complete label from the result, such as an invoice number.
        alternatives = "|".join(re.escape(label) for label in sorted(labels, key=len, reverse=True))
        text = re.sub(rf"(?<![\w-])(?:{alternatives})(?![\w-])", " ", text)
    if any(
        _date_parts(match) not in dates and not (numbers and _report_month(match, text, question))
        for match in _DATE.finditer(text)
    ):
        return False
    text = _DATE.sub(" ", text)
    years = {int(year) for year in _QUESTION_YEAR.findall(question)} | {y for y, _, _ in dates}

    # Leave unfamiliar years in the text for the numeric check against the SQL result.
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
    """Separate accepted and rejected sentences, preserving their order within each group."""
    kept: list[str] = []
    dropped: list[str] = []
    for sentence in sentences:
        (kept if supported(sentence, result, question) else dropped).append(sentence)
    return kept, dropped
