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
"""

import logging

import pytest

from pulsekit.cleaning import normalize_squad_name, normalize_status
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
