"""Compare SQL results with reference values, including duplicates and relationships across columns."""

from collections import Counter
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from sales_agent.execute import QueryResult


def _normalize(value, sample, percentage):
    if isinstance(value, bool):
        return ("bool", value)
    if isinstance(sample, date):
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, str):
            try:
                return date.fromisoformat(value)
            except ValueError:
                return value
    if isinstance(sample, (int, float, Decimal)) and isinstance(value, (int, float, Decimal, str)):
        try:
            number = Decimal(str(value))
            return number.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP) if percentage else number
        except InvalidOperation:
            return value
    if isinstance(value, dict):
        return ("json", frozenset((k, _normalize(v, None, False)) for k, v in value.items()))
    if isinstance(value, (list, tuple)):
        return ("array", tuple(_normalize(item, None, False) for item in value))
    return value


def matches(reference: QueryResult, got: QueryResult, ordered: bool) -> bool:
    """Find answer columns that match all reference rows, preserving row order when required."""
    if reference.truncated or got.truncated or len(reference.rows) != len(got.rows):
        return False
    if len(reference.columns) > len(got.columns):
        return False
    if not reference.rows:
        return True

    signature = tuple if ordered else Counter
    choices = []
    for i, name in enumerate(reference.columns):
        values = [row[i] for row in reference.rows]
        sample = next((value for value in values if value is not None), None)
        # Reference column aliases determine the units. The answer can use any aliases.
        percentage = bool({"persen", "persentase", "percent", "percentage", "pct"} & set(name.lower().split("_")))
        expected = tuple(_normalize(value, sample, percentage) for value in values)
        key = signature(expected)
        candidates = []
        for j in range(len(got.columns)):
            actual = tuple(_normalize(row[j], sample, percentage) for row in got.rows)
            if signature(actual) == key:
                candidates.append((j, actual))
        if not candidates:
            return False
        choices.append((expected, candidates))

    # Start with the column with the fewest matches. Check the values together after each
    # addition to prevent values from different rows from being swapped.
    choices.sort(key=lambda choice: len(choice[1]))
    expected_keys = [signature(zip(*(col for col, _ in choices[:n]))) for n in range(1, len(choices) + 1)]

    def complete(selected, used):
        n = len(selected)
        if n == len(choices):
            return True
        for index, actual in choices[n][1]:
            if index in used:
                continue
            columns = (*selected, actual)
            if signature(zip(*columns)) == expected_keys[n] and complete(columns, used | {index}):
                return True
        return False

    return complete((), set())


def classify_trap(got: QueryResult, wrong: list[QueryResult]) -> bool:
    """Check whether the answer matches any of the incorrect interpretations."""
    return any(matches(candidate, got, ordered=False) for candidate in wrong)
