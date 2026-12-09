"""Tests for pulsekit.cleaning.

normalize_status (from docs/data_contract.md):
    success, ok                          -> "success"
    failed, fail, error, rolled back     -> "failed"
    anything else                        -> SchemaError
    Case and extra spaces around the word don't matter.

normalize_squad_name:
    Matches a messy name to the correct spelling in known_names.
    Ignores case and extra spaces, fixes small typos (logged),
    raises UnknownSquadError when nothing is close enough.

drop_duplicates:
    Keeps the first row for each value of `key`, in the original order.
    Only the key is compared, so near-duplicates are dropped too.
    Raises SchemaError when a row has no `key` column.
"""

import logging
from typing import Any

import pytest

from pulsekit.cleaning import drop_duplicates, normalize_squad_name, normalize_status
from pulsekit.exceptions import PulsekitError, SchemaError, UnknownSquadError

# ===========================================================================
# normalize_status
# ===========================================================================

# ---------------------------------------------------------------------------
# 1. Clean words stay the same
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("word", ["success", "failed"])
def test_clean_words_stay_the_same(word: str) -> None:
    assert normalize_status(word) == word


# ---------------------------------------------------------------------------
# 2. Every word from the data contract maps to the right status
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("word", ["success", "ok"])
def test_success_words(word: str) -> None:
    assert normalize_status(word) == "success"


@pytest.mark.parametrize("word", ["failed", "fail", "error", "rolled back"])
def test_failed_words(word: str) -> None:
    assert normalize_status(word) == "failed"


# ---------------------------------------------------------------------------
# 3. Case doesn't matter
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("OK", "success"),
        ("Ok", "success"),
        ("SUCCESS", "success"),
        ("Success", "success"),
        ("FAIL", "failed"),
        ("Failed", "failed"),
        ("ERROR", "failed"),
        ("Rolled Back", "failed"),
    ],
)
def test_case_is_ignored(word: str, expected: str) -> None:
    assert normalize_status(word) == expected


# ---------------------------------------------------------------------------
# 4. Spaces around the word don't matter
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("  ok", "success"),
        ("ok  ", "success"),
        ("  FAIL  ", "failed"),
        ("\trolled back\n", "failed"),
    ],
)
def test_spaces_around_are_ignored(word: str, expected: str) -> None:
    assert normalize_status(word) == expected


# ---------------------------------------------------------------------------
# 5. Every status word the generator creates is understood
#    (keep this list in sync with scripts/generate_data.py)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("success", "success"),
        ("ok", "success"),
        ("OK", "success"),
        ("Success", "success"),
        ("SUCCESS", "success"),
        ("failed", "failed"),
        ("FAIL", "failed"),
        ("Failed", "failed"),
        ("rolled back", "failed"),
        ("error", "failed"),
    ],
)
def test_all_generator_words(word: str, expected: str) -> None:
    assert normalize_status(word) == expected


# ---------------------------------------------------------------------------
# 6. Unknown words raise SchemaError
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "word",
    [
        "",  # empty
        "   ",  # only spaces
        "maybe",  # not a status at all
        "succes",  # typo: we don't guess statuses
        "rolledback",  # missing space
        "rolled  back",  # two spaces inside
        "pending",  # a real status, but not in the contract
    ],
)
def test_unknown_words_raise_schema_error(word: str) -> None:
    with pytest.raises(SchemaError):
        normalize_status(word)


def test_error_message_shows_the_bad_word() -> None:
    with pytest.raises(SchemaError, match="maybe"):
        normalize_status("maybe")


def test_schema_error_is_a_pulsekit_error() -> None:
    # Callers can catch every pulsekit problem with one except block.
    with pytest.raises(PulsekitError):
        normalize_status("maybe")


# ---------------------------------------------------------------------------
# 7. The output is always one of exactly two values
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("word", ["ok", "FAIL", " Success ", "rolled back"])
def test_output_is_success_or_failed(word: str) -> None:
    assert normalize_status(word) in {"success", "failed"}


# ===========================================================================
# normalize_squad_name
# ===========================================================================

# The 20 squads from scripts/generate_data.py
KNOWN_NAMES = [
    "Metron",
    "Falcon",
    "Orbit",
    "Nova",
    "Pulse",
    "Atlas",
    "Comet",
    "Delta",
    "Ember",
    "Fusion",
    "Granite",
    "Harbor",
    "Iris",
    "Jade",
    "Kite",
    "Lynx",
    "Mosaic",
    "Nimbus",
    "Onyx",
    "Prism",
]


# ---------------------------------------------------------------------------
# 1. A correct name comes back unchanged
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", KNOWN_NAMES)
def test_correct_name_stays_the_same(name: str) -> None:
    assert normalize_squad_name(name, KNOWN_NAMES) == name


# ---------------------------------------------------------------------------
# 2. Case doesn't matter
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("metron", "Metron"),
        ("METRON", "Metron"),
        ("mEtRoN", "Metron"),
        ("nova", "Nova"),
        ("PRISM", "Prism"),
    ],
)
def test_case_is_ignored_for_names(name: str, expected: str) -> None:
    assert normalize_squad_name(name, KNOWN_NAMES) == expected


# ---------------------------------------------------------------------------
# 3. Spaces around the name don't matter
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("  Metron", "Metron"),
        ("Metron  ", "Metron"),
        ("  metron ", "Metron"),
        ("\tFalcon\n", "Falcon"),
    ],
)
def test_spaces_around_names_are_ignored(name: str, expected: str) -> None:
    assert normalize_squad_name(name, KNOWN_NAMES) == expected


# ---------------------------------------------------------------------------
# 4. Small typos are fixed
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Falcn", "Falcon"),  # letter missing
        ("Metorn", "Metron"),  # letters swapped
        ("Orbt", "Orbit"),  # letter missing
        ("Pulsee", "Pulse"),  # extra letter
        ("Prsm", "Prism"),  # letter missing
        ("  FALCN ", "Falcon"),  # typo + case + spaces together
    ],
)
def test_small_typos_are_fixed(name: str, expected: str) -> None:
    assert normalize_squad_name(name, KNOWN_NAMES) == expected


def test_fixed_typo_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    # Fixing data silently is risky: every typo fix must leave a trace.
    with caplog.at_level(logging.WARNING):
        normalize_squad_name("Falcn", KNOWN_NAMES)
    assert "Falcn" in caplog.text
    assert "Falcon" in caplog.text


def test_exact_match_is_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    # Only real fixes are logged; a correct name is nothing to report.
    with caplog.at_level(logging.WARNING):
        normalize_squad_name("METRON", KNOWN_NAMES)
    assert caplog.text == ""


# ---------------------------------------------------------------------------
# 5. Every messy name the generator creates is understood
#    (keep this list in sync with scripts/generate_data.py)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("METRON", "Metron"),
        ("  metron ", "Metron"),
        ("Falcn", "Falcon"),
        ("nova", "Nova"),
    ],
)
def test_all_generator_names(name: str, expected: str) -> None:
    assert normalize_squad_name(name, KNOWN_NAMES) == expected


# ---------------------------------------------------------------------------
# 6. Unknown names raise UnknownSquadError
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name",
    [
        "",  # empty
        "   ",  # only spaces
        "Banana",  # not a squad at all
        "Squad X",  # not a squad at all
        "Me",  # too short to be sure
    ],
)
def test_unknown_names_raise(name: str) -> None:
    with pytest.raises(UnknownSquadError):
        normalize_squad_name(name, KNOWN_NAMES)


def test_unknown_name_message_shows_the_name() -> None:
    with pytest.raises(UnknownSquadError, match="Banana"):
        normalize_squad_name("Banana", KNOWN_NAMES)


def test_unknown_squad_error_is_a_pulsekit_error() -> None:
    with pytest.raises(PulsekitError):
        normalize_squad_name("Banana", KNOWN_NAMES)


def test_empty_known_names_always_raises() -> None:
    # With nothing to match against, no name can be correct.
    with pytest.raises(UnknownSquadError):
        normalize_squad_name("Metron", [])


# ---------------------------------------------------------------------------
# 7. The answer always comes from known_names
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["metron", "  FALCN ", "nova", "Prsm"])
def test_result_is_always_a_known_name(name: str) -> None:
    assert normalize_squad_name(name, KNOWN_NAMES) in KNOWN_NAMES


def test_works_with_any_list_of_names() -> None:
    # The function doesn't know about our 20 squads: it uses what it's given.
    assert normalize_squad_name("ALPHA", ["Alpha", "Beta"]) == "Alpha"


# ===========================================================================
# drop_duplicates
# ===========================================================================


def ids(rows: list[dict[str, Any]], key: str = "deployment_id") -> list[str]:
    """Helper: just the ids, so the asserts stay short."""
    return [row[key] for row in rows]


# ---------------------------------------------------------------------------
# 1. Rows without duplicates stay the same
# ---------------------------------------------------------------------------


def test_no_duplicates_keeps_everything() -> None:
    rows = [
        {"deployment_id": "DEP001"},
        {"deployment_id": "DEP002"},
        {"deployment_id": "DEP003"},
    ]
    assert drop_duplicates(rows, key="deployment_id") == rows


def test_empty_list_gives_empty_list() -> None:
    assert drop_duplicates([], key="deployment_id") == []


# ---------------------------------------------------------------------------
# 2. Exact duplicates are removed
# ---------------------------------------------------------------------------


def test_exact_duplicate_is_removed() -> None:
    rows = [
        {"deployment_id": "DEP001", "status": "success"},
        {"deployment_id": "DEP001", "status": "success"},
    ]
    assert drop_duplicates(rows, key="deployment_id") == [rows[0]]


def test_many_copies_become_one() -> None:
    rows = [{"deployment_id": "DEP001"} for _ in range(5)]
    assert len(drop_duplicates(rows, key="deployment_id")) == 1


# ---------------------------------------------------------------------------
# 3. Near-duplicates are removed too (only the key is compared)
# ---------------------------------------------------------------------------


def test_near_duplicate_is_removed() -> None:
    rows = [
        {"deployment_id": "DEP001", "squad_id": "SQ001"},
        {"deployment_id": "DEP001", "squad_id": " sq001 "},  # like the generator makes
    ]
    assert drop_duplicates(rows, key="deployment_id") == [rows[0]]


# ---------------------------------------------------------------------------
# 4. The FIRST row wins, and the order stays the same
# ---------------------------------------------------------------------------


def test_first_row_is_kept() -> None:
    rows = [
        {"squad_id": "SQ001", "squad_name": "Metron"},
        {"squad_id": "SQ001", "squad_name": "METRON"},
        {"squad_id": "SQ001", "squad_name": "  metron "},
    ]
    result = drop_duplicates(rows, key="squad_id")
    assert result == [{"squad_id": "SQ001", "squad_name": "Metron"}]


def test_order_is_kept() -> None:
    rows = [
        {"deployment_id": "DEP003"},
        {"deployment_id": "DEP001"},
        {"deployment_id": "DEP003"},
        {"deployment_id": "DEP002"},
        {"deployment_id": "DEP001"},
    ]
    result = drop_duplicates(rows, key="deployment_id")
    assert ids(result) == ["DEP003", "DEP001", "DEP002"]


# ---------------------------------------------------------------------------
# 5. The key decides what "the same" means
# ---------------------------------------------------------------------------


def test_same_squad_different_ids_are_not_duplicates() -> None:
    # Two deployments by the same squad are two real deployments.
    rows = [
        {"deployment_id": "DEP001", "squad_id": "SQ001"},
        {"deployment_id": "DEP002", "squad_id": "SQ001"},
    ]
    assert drop_duplicates(rows, key="deployment_id") == rows


def test_different_key_gives_different_result() -> None:
    rows = [
        {"deployment_id": "DEP001", "squad_id": "SQ001"},
        {"deployment_id": "DEP002", "squad_id": "SQ001"},
    ]
    assert len(drop_duplicates(rows, key="deployment_id")) == 2
    assert len(drop_duplicates(rows, key="squad_id")) == 1


@pytest.mark.parametrize("key", ["squad_id", "deployment_id", "pr_id", "incident_id"])
def test_works_for_every_file_key(key: str) -> None:
    rows = [{key: "A"}, {key: "B"}, {key: "A"}]
    assert ids(drop_duplicates(rows, key=key), key=key) == ["A", "B"]


def test_keys_are_compared_exactly() -> None:
    # Ids are not cleaned here: "DEP001" and "dep001" are different values.
    rows = [{"deployment_id": "DEP001"}, {"deployment_id": "dep001"}]
    assert len(drop_duplicates(rows, key="deployment_id")) == 2


# ---------------------------------------------------------------------------
# 6. Works with JSON-style rows (lists inside)
# ---------------------------------------------------------------------------


def test_rows_with_lists_inside() -> None:
    rows = [
        {"deployment_id": "DEP001", "commit_ids": ["a1", "b2"]},
        {"deployment_id": "DEP001", "commit_ids": ["a1", "b2"]},
    ]
    assert drop_duplicates(rows, key="deployment_id") == [rows[0]]


# ---------------------------------------------------------------------------
# 7. The input list is not changed
# ---------------------------------------------------------------------------


def test_input_is_not_changed() -> None:
    rows = [{"deployment_id": "DEP001"}, {"deployment_id": "DEP001"}]
    drop_duplicates(rows, key="deployment_id")
    assert len(rows) == 2  # the caller's list still has both rows


# ---------------------------------------------------------------------------
# 8. A row without the key column raises SchemaError
# ---------------------------------------------------------------------------


def test_missing_key_column_raises() -> None:
    rows = [{"deployment_id": "DEP001"}, {"squad_id": "SQ001"}]
    with pytest.raises(SchemaError, match="deployment_id"):
        drop_duplicates(rows, key="deployment_id")
