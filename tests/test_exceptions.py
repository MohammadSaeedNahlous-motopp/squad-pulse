import pytest

from pulsekit.exceptions import (
    InvalidDateError,
    PulsekitError,
    SchemaError,
    UnknownSquadError,
)


@pytest.mark.parametrize("error", [InvalidDateError, SchemaError, UnknownSquadError])
def test_all_errors_are_pulsekit_errors(error: type[Exception]) -> None:
    assert issubclass(error, PulsekitError)
