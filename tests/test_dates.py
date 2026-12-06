"""Tests for pulsekit.dates.parse_date, written first (TDD).

Choices these tests make (change them if you decide differently, and write an ADR):
- Every result is a timezone-aware datetime in UTC.
- A time with no timezone is treated as UTC.
- Slash and dash dates are day/month/year (Dutch style): "04/12/2026" is 4 December.
- A plain date (no time) becomes midnight UTC.
- Future dates are allowed here; the quality checks decide about them later.
"""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from pulsekit.dates import parse_date
from pulsekit.exceptions import InvalidDateError, PulsekitError

UTC = UTC


# ---------- Text dates ----------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        # ISO
        ("2026-12-04", datetime(2026, 12, 4, tzinfo=UTC)),
        ("2026-12-04T14:03:00", datetime(2026, 12, 4, 14, 3, tzinfo=UTC)),
        ("2026-12-04T14:03:00Z", datetime(2026, 12, 4, 14, 3, tzinfo=UTC)),
        ("2026-12-04T14:03:00+01:00", datetime(2026, 12, 4, 13, 3, tzinfo=UTC)),
        # Day/month/year
        ("04/12/2026", datetime(2026, 12, 4, tzinfo=UTC)),
        ("04-12-2026", datetime(2026, 12, 4, tzinfo=UTC)),
        ("04/12/2026 14:03", datetime(2026, 12, 4, 14, 3, tzinfo=UTC)),
        # Month names
        ("Dec 4 2026", datetime(2026, 12, 4, tzinfo=UTC)),
        ("Dec 4 2026 14:03", datetime(2026, 12, 4, 14, 3, tzinfo=UTC)),
        ("4 December 2026", datetime(2026, 12, 4, tzinfo=UTC)),
    ],
)
def test_parses_supported_text_formats(value: str, expected: datetime) -> None:
    assert parse_date(value) == expected


# ---------- Messy text that should still work ----------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("  2026-12-04  ", datetime(2026, 12, 4, tzinfo=UTC)),
        ("\t04/12/2026\n", datetime(2026, 12, 4, tzinfo=UTC)),
        ("dec 4 2026", datetime(2026, 12, 4, tzinfo=UTC)),
        ("DEC 4 2026", datetime(2026, 12, 4, tzinfo=UTC)),
        ("Dec   4   2026", datetime(2026, 12, 4, tzinfo=UTC)),
    ],
)
def test_handles_messy_text(value: str, expected: datetime) -> None:
    assert parse_date(value) == expected


# ---------- Unix timestamps ----------

TS_SECONDS = 1764856980  # 2025-12-04 14:03:00 UTC
TS_EXPECTED = datetime(2025, 12, 4, 14, 3, tzinfo=UTC)


@pytest.mark.parametrize(
    "value",
    [
        TS_SECONDS,  # int, seconds
        float(TS_SECONDS),  # float, seconds
        TS_SECONDS * 1000,  # int, milliseconds (13 digits)
        str(TS_SECONDS),  # text, seconds
        str(TS_SECONDS * 1000),  # text, milliseconds
    ],
)
def test_parses_unix_timestamps(value: int | float | str) -> None:
    assert parse_date(value) == TS_EXPECTED


# ---------- Already a date ----------


def test_naive_datetime_is_treated_as_utc() -> None:
    assert parse_date(datetime(2026, 12, 4, 14, 3)) == datetime(2026, 12, 4, 14, 3, tzinfo=UTC)


def test_aware_datetime_is_converted_to_utc() -> None:
    amsterdam_winter = timezone(timedelta(hours=1))
    value = datetime(2026, 12, 4, 15, 3, tzinfo=amsterdam_winter)
    assert parse_date(value) == datetime(2026, 12, 4, 14, 3, tzinfo=UTC)


def test_date_becomes_midnight_utc() -> None:
    assert parse_date(date(2026, 12, 4)) == datetime(2026, 12, 4, tzinfo=UTC)


# ---------- Result shape ----------


@pytest.mark.parametrize("value", ["2026-12-04", "04/12/2026", TS_SECONDS, date(2026, 12, 4)])
def test_result_is_always_timezone_aware_utc(value: str | int | float | date) -> None:
    result = parse_date(value)
    assert isinstance(result, datetime)
    assert result.tzinfo is not None
    assert result.utcoffset() == timedelta(0)


def test_future_dates_are_allowed() -> None:
    assert parse_date("2099-01-01") == datetime(2099, 1, 1, tzinfo=UTC)


# ---------- Invalid input ----------


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "   ",
        "tomorrow",
        "N/A",
        "2026-13-45",  # month 13
        "31/02/2026",  # 31 February
        "2026/12",  # incomplete
        True,  # bool is a subclass of int: must still be rejected
        [2026, 12, 4],
        {"year": 2026},
    ],
)
def test_rejects_invalid_input(value: object) -> None:
    with pytest.raises(InvalidDateError):
        parse_date(value)  # type: ignore[arg-type]


def test_error_message_contains_the_bad_value() -> None:
    with pytest.raises(InvalidDateError, match="tomorrow"):
        parse_date("tomorrow")


def test_invalid_date_error_is_a_pulsekit_error() -> None:
    assert issubclass(InvalidDateError, PulsekitError)
