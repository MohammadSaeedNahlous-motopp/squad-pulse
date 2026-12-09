import difflib
import logging
from typing import Any

from pulsekit.exceptions import SchemaError, UnknownSquadError

logger = logging.getLogger(__name__)


def normalize_status(word: str) -> str:
    cleaned = word.strip().lower()
    match cleaned:
        case "ok" | "success":
            return "success"
        case "fail" | "failed" | "error" | "rolled back":
            return "failed"
        case _:
            raise SchemaError(f"Unknown status word: {word!r}")


def normalize_squad_name(name: str, known_names: list[str]) -> str:
    cleaned = name.strip().lower()
    lookup = {known.strip().lower(): known for known in known_names}

    # 1. Exact match, ignoring case and spaces: "METRON" -> "Metron"
    if cleaned in lookup:
        return lookup[cleaned]

    # 2. Small typo: "Falcn" -> "Falcon"
    matches = difflib.get_close_matches(cleaned, list(lookup), n=1, cutoff=0.8)
    if matches:
        fixed = lookup[matches[0]]
        logger.warning("Fixed squad name %r to %r", name, fixed)
        return fixed

    raise UnknownSquadError(f"Unknown squad name: {name!r}")


def drop_duplicates(records: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    cleaned_list = []
    seen: set[Any] = set()
    for record in records:
        if key not in record:
            raise SchemaError(f"Row has no {key!r} column")
        first_key = record[key]
        if first_key in seen:
            continue
        seen.add(first_key)
        cleaned_list.append(record)
    return cleaned_list
