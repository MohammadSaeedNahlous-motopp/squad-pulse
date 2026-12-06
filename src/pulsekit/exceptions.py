"""Errors raised by pulsekit."""


class PulsekitError(Exception):
    """Base class for all pulsekit errors."""


class InvalidDateError(PulsekitError):
    """Raised when a value can't be read as a date."""
