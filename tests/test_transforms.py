"""Tests for pulsekit.transforms.

Two layers:
    1. Each step on its own: does it clean the right column, and only that?
    2. The Pipeline: does it run the steps, in the given order?
"""

import pytest

from pulsekit.exceptions import SchemaError, UnknownSquadError
from pulsekit.transforms import (
    DropDuplicates,
    NormalizeSquadId,
    NormalizeSquadName,
    NormalizeStatus,
    Pipeline,
    Rows,
)

# ===========================================================================
# Test data
# ===========================================================================

# Messy deployments, like the ones in deployments.json
MESSY_DEPLOYMENTS: Rows = [
    {"deployment_id": "DEP001", "squad_id": "SQ001", "status": "success"},  # clean
    {"deployment_id": "DEP002", "squad_id": " sq002 ", "status": "FAIL"},  # messy id + status
    {"deployment_id": "DEP003", "squad_id": "sq003", "status": "ok"},  # lowercase id
    {"deployment_id": "DEP001", "squad_id": "SQ001", "status": "success"},  # exact duplicate
    {"deployment_id": "DEP004", "squad_id": "SQ001", "status": "rolled back"},
    {"deployment_id": "DEP002", "squad_id": "sq002", "status": "failed"},  # near-duplicate
    {"deployment_id": "DEP005", "squad_id": "SQ004  ", "status": "Success"},  # trailing spaces
    {"deployment_id": "DEP006", "squad_id": "SQ002", "status": "error"},
]

# Messy squads, like the ones in squads.csv
MESSY_SQUADS: Rows = [
    {"squad_id": "SQ001", "squad_name": "Metron", "tribe": "Payments"},  # clean
    {"squad_id": "SQ002", "squad_name": "Falcon", "tribe": "Payments"},  # clean
    {"squad_id": "SQ004", "squad_name": "Nova", "tribe": "Lending"},  # clean
    {"squad_id": "SQ001", "squad_name": "METRON", "tribe": "Payments"},  # duplicate, uppercase
    {"squad_id": "SQ001", "squad_name": "  metron ", "tribe": "Payments"},  # duplicate, spaces
    {"squad_id": "SQ002", "squad_name": "Falcn", "tribe": "Payments"},  # duplicate, typo
    {"squad_id": "sq004", "squad_name": "nova", "tribe": "Lending"},  # messy id + lowercase
]

KNOWN_NAMES = ["Metron", "Falcon", "Nova"]


# ===========================================================================
# 1. DropDuplicates
# ===========================================================================


def test_drop_duplicates_compares_keys_exactly() -> None:
    expected = [
        {"squad_id": "SQ001", "squad_name": "Metron", "tribe": "Payments"},
        {"squad_id": "SQ002", "squad_name": "Falcon", "tribe": "Payments"},
        {"squad_id": "SQ004", "squad_name": "Nova", "tribe": "Lending"},
        {"squad_id": "sq004", "squad_name": "nova", "tribe": "Lending"},  # not the same key
    ]
    assert DropDuplicates(key="squad_id").apply(MESSY_SQUADS) == expected


def test_drop_duplicates_on_deployments() -> None:
    result = DropDuplicates(key="deployment_id").apply(MESSY_DEPLOYMENTS)
    ids = [row["deployment_id"] for row in result]
    assert ids == ["DEP001", "DEP002", "DEP003", "DEP004", "DEP005", "DEP006"]


def test_drop_duplicates_keeps_the_first_row() -> None:
    result = DropDuplicates(key="deployment_id").apply(MESSY_DEPLOYMENTS)
    dep002 = [row for row in result if row["deployment_id"] == "DEP002"]
    assert dep002 == [{"deployment_id": "DEP002", "squad_id": " sq002 ", "status": "FAIL"}]


# ===========================================================================
# 2. NormalizeSquadId
# ===========================================================================


def test_normalize_squad_id_only_changes_squad_id() -> None:
    rows: Rows = [
        {"squad_id": "   SQ001   ", "squad_name": "METRON", "tribe": "Payments"},
        {"squad_id": "sq001", "squad_name": "  metron ", "tribe": "Payments"},
    ]
    expected = [
        {"squad_id": "SQ001", "squad_name": "METRON", "tribe": "Payments"},
        {"squad_id": "SQ001", "squad_name": "  metron ", "tribe": "Payments"},
    ]
    assert NormalizeSquadId().apply(rows) == expected


def test_normalize_squad_id_on_deployments() -> None:
    result = NormalizeSquadId().apply(MESSY_DEPLOYMENTS)
    squad_ids = {row["squad_id"] for row in result}
    assert squad_ids == {"SQ001", "SQ002", "SQ003", "SQ004"}


# ===========================================================================
# 3. NormalizeStatus
# ===========================================================================


def test_normalize_status_only_changes_status() -> None:
    rows: Rows = [{"deployment_id": "DEP001", "squad_id": " sq001 ", "status": "FAIL"}]
    expected = [{"deployment_id": "DEP001", "squad_id": " sq001 ", "status": "failed"}]
    assert NormalizeStatus().apply(rows) == expected


def test_normalize_status_on_deployments() -> None:
    result = NormalizeStatus().apply(MESSY_DEPLOYMENTS)
    statuses = [row["status"] for row in result]
    assert statuses == [
        "success",  # success
        "failed",  # FAIL
        "success",  # ok
        "success",  # success
        "failed",  # rolled back
        "failed",  # failed
        "success",  # Success
        "failed",  # error
    ]


def test_normalize_status_unknown_word_raises() -> None:
    rows: Rows = [{"deployment_id": "DEP001", "status": "maybe"}]
    with pytest.raises(SchemaError):
        NormalizeStatus().apply(rows)


# ===========================================================================
# 4. NormalizeSquadName
# ===========================================================================


def test_normalize_squad_name_only_changes_squad_name() -> None:
    rows: Rows = [{"squad_id": "sq004", "squad_name": "nova", "tribe": "Lending"}]
    expected = [{"squad_id": "sq004", "squad_name": "Nova", "tribe": "Lending"}]
    assert NormalizeSquadName(KNOWN_NAMES).apply(rows) == expected


def test_normalize_squad_name_on_squads() -> None:
    result = NormalizeSquadName(KNOWN_NAMES).apply(MESSY_SQUADS)
    names = [row["squad_name"] for row in result]
    assert names == ["Metron", "Falcon", "Nova", "Metron", "Metron", "Falcon", "Nova"]


def test_normalize_squad_name_uses_the_names_it_was_given() -> None:
    rows: Rows = [{"squad_name": "ALPHA"}]
    assert NormalizeSquadName(["Alpha", "Beta"]).apply(rows) == [{"squad_name": "Alpha"}]


def test_normalize_squad_name_unknown_name_raises() -> None:
    rows: Rows = [{"squad_name": "Banana"}]
    with pytest.raises(UnknownSquadError):
        NormalizeSquadName(KNOWN_NAMES).apply(rows)


# ===========================================================================
# 5. Every step leaves the input untouched
# ===========================================================================


@pytest.mark.parametrize(
    "step",
    [
        DropDuplicates(key="squad_id"),
        NormalizeSquadId(),
        NormalizeSquadName(KNOWN_NAMES),
    ],
)
def test_steps_do_not_change_the_input(
    step: DropDuplicates | NormalizeSquadId | NormalizeSquadName,
) -> None:
    rows: Rows = [
        {"squad_id": " sq001 ", "squad_name": "METRON"},
        {"squad_id": " sq001 ", "squad_name": "METRON"},
    ]
    step.apply(rows)
    assert rows == [
        {"squad_id": " sq001 ", "squad_name": "METRON"},
        {"squad_id": " sq001 ", "squad_name": "METRON"},
    ]


def test_normalize_status_does_not_change_the_input() -> None:
    rows: Rows = [{"status": "FAIL"}]
    NormalizeStatus().apply(rows)
    assert rows == [{"status": "FAIL"}]


# ===========================================================================
# 6. Pipeline
# ===========================================================================


def test_empty_pipeline_changes_nothing() -> None:
    assert Pipeline([]).apply(MESSY_SQUADS) == MESSY_SQUADS


def test_pipeline_with_one_step_is_the_same_as_the_step() -> None:
    step = DropDuplicates(key="deployment_id")
    assert Pipeline([step]).apply(MESSY_DEPLOYMENTS) == step.apply(MESSY_DEPLOYMENTS)


def test_order_of_steps_matters() -> None:
    clean_then_dedupe = Pipeline([NormalizeSquadId(), DropDuplicates(key="squad_id")])
    dedupe_then_clean = Pipeline([DropDuplicates(key="squad_id"), NormalizeSquadId()])

    assert len(clean_then_dedupe.apply(MESSY_SQUADS)) == 3  # right order
    assert len(dedupe_then_clean.apply(MESSY_SQUADS)) == 4  # "sq004" slips through


def test_full_squads_pipeline() -> None:
    pipeline = Pipeline(
        [
            NormalizeSquadId(),
            DropDuplicates(key="squad_id"),
            NormalizeSquadName(KNOWN_NAMES),
        ]
    )
    assert pipeline.apply(MESSY_SQUADS) == [
        {"squad_id": "SQ001", "squad_name": "Metron", "tribe": "Payments"},
        {"squad_id": "SQ002", "squad_name": "Falcon", "tribe": "Payments"},
        {"squad_id": "SQ004", "squad_name": "Nova", "tribe": "Lending"},
    ]


def test_full_deployments_pipeline() -> None:
    pipeline = Pipeline(
        [
            DropDuplicates(key="deployment_id"),
            NormalizeSquadId(),
            NormalizeStatus(),
        ]
    )
    assert pipeline.apply(MESSY_DEPLOYMENTS) == [
        {"deployment_id": "DEP001", "squad_id": "SQ001", "status": "success"},
        {"deployment_id": "DEP002", "squad_id": "SQ002", "status": "failed"},
        {"deployment_id": "DEP003", "squad_id": "SQ003", "status": "success"},
        {"deployment_id": "DEP004", "squad_id": "SQ001", "status": "failed"},
        {"deployment_id": "DEP005", "squad_id": "SQ004", "status": "success"},
        {"deployment_id": "DEP006", "squad_id": "SQ002", "status": "failed"},
    ]


def test_pipeline_can_be_a_step_in_another_pipeline() -> None:
    # A Pipeline has apply(rows) -> rows too, so it fits the Transformer shape.
    clean_ids = Pipeline([NormalizeSquadId()])
    outer = Pipeline([clean_ids, DropDuplicates(key="squad_id")])
    assert len(outer.apply(MESSY_SQUADS)) == 3
