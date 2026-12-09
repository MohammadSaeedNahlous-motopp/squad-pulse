"""Errors raised by pulsekit."""


class PulsekitError(Exception):
    """Base class for all pulsekit errors."""


class InvalidDateError(PulsekitError):
    """Raised when a value can't be read as a date."""


class SchemaError(PulsekitError):
    """Raised when a row doesn't match the data contract (missing column, wrong type)."""


class UnknownSquadError(PulsekitError):
    """Raised when a squad name can't be matched to any known squad."""
