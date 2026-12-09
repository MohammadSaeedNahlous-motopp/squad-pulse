from typing import Any, Protocol

from pulsekit.cleaning import drop_duplicates, normalize_squad_name, normalize_status

Rows = list[dict[str, Any]]


class Transformer(Protocol):
    def apply(self, rows: Rows) -> Rows: ...


class DropDuplicates:
    def __init__(self, key: str) -> None:
        self.key = key

    def apply(self, rows: Rows) -> Rows:
        return drop_duplicates(rows, self.key)


class Pipeline:
    def __init__(self, steps: list[Transformer]) -> None:
        self.steps = steps

    def apply(self, rows: Rows) -> Rows:
        for step in self.steps:
            rows = step.apply(rows)
        return rows


class NormalizeSquadId:
    def apply(self, rows: Rows) -> Rows:
        return [{**row, "squad_id": row["squad_id"].strip().upper()} for row in rows]


class NormalizeStatus:
    def apply(self, rows: Rows) -> Rows:
        return [{**row, "status": normalize_status(row["status"])} for row in rows]


class NormalizeSquadName:
    def __init__(self, known_names: list[str]) -> None:
        self.known_names = known_names

    def apply(self, rows: Rows) -> Rows:
        return [
            {**row, "squad_name": normalize_squad_name(row["squad_name"], self.known_names)}
            for row in rows
        ]
