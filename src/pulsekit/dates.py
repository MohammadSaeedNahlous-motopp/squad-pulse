import re
from datetime import UTC, date, datetime

from dateutil import parser

from pulsekit.exceptions import InvalidDateError


def parse_date(val: str | int | float | date) -> datetime:
    # Handle empty strings
    if isinstance(val, str) and not val.strip():
        raise InvalidDateError("Empty spaces are not allowed!")

    # Handle not allowed values
    if isinstance(val, bool | None | list | dict | set | tuple):
        raise InvalidDateError("Bool, None, list, set, tuple, and dict values are not allowed!")

    # Handle datetime
    if isinstance(val, datetime):
        return _to_utc(val)

    # Handle date
    if isinstance(val, date):
        return datetime(val.year, val.month, val.day, tzinfo=UTC)

    # Handle Unix timestamps
    if isinstance(val, int | float) or val.isdigit():
        return _from_unix(val)

    # Handle date strings
    try:
        return _from_string(val)
    except ValueError as err:
        raise InvalidDateError(f"Value error: {val!r}") from err


def _from_unix(unix_val: str | int | float) -> datetime:
    float_val = float(unix_val)

    # Milliseconds check
    if float_val > 9999999999:
        float_val = float_val / 1000

    return datetime.fromtimestamp(float_val, UTC)


def _from_string(text: str) -> datetime:
    stripped_val = text.strip()

    # Figure out if it's year first or day first
    year_first = re.match(r"^\d{4}[-/.]", stripped_val)
    day_first = not year_first

    # Parse twice with two different defaults
    first = parser.parse(stripped_val, dayfirst=day_first, default=datetime(2000, 1, 1))
    second = parser.parse(stripped_val, dayfirst=day_first, default=datetime(2001, 2, 2))

    # If they differ, a part of the date was missing
    if first != second:
        raise InvalidDateError(f"Incomplete date: {text!r}")

    return _to_utc(first)


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)
