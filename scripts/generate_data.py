"""Generate fake raw data for the Squad Pulse lab.

Run from the project's main folder:
    python scripts/generate_data.py
"""

import copy
import csv
import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

SEED = 42  # same seed = same data every run
OUTPUT_DIR = Path("data/raw")

TRIBES = ["Payments", "Lending", "Savings", "Data Platform"]

SQUAD_NAMES = [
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

START = datetime(2026, 9, 14, tzinfo=UTC)  # a Monday
WEEKS = 12
DEPLOYMENTS_PER_SQUAD = 100  # 20 squads x 100 = 2,000
FAILURE_RATE = 0.15  # about 15% of deployments fail


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def random_time() -> datetime:
    """Pick a random moment inside the 12-week period."""
    total_seconds = WEEKS * 7 * 24 * 60 * 60
    return START + timedelta(seconds=random.randint(0, total_seconds - 1))


def make_commit_id() -> str:
    """Make a short fake commit id, like 'a3f9c01b2e'."""
    return f"{random.getrandbits(40):010x}"


# ---------------------------------------------------------------------------
# File 1: squads.csv
# ---------------------------------------------------------------------------


def make_squads() -> list[dict[str, str]]:
    """Create one row per squad, with an id, a name and a tribe."""
    squads = []
    for number, name in enumerate(SQUAD_NAMES, start=1):
        squads.append(
            {
                "squad_id": f"SQ{number:03d}",  # SQ001, SQ002, ...
                "squad_name": name,
                "tribe": random.choice(TRIBES),
            }
        )
    return squads


# ---------------------------------------------------------------------------
# File 2: deployments.json
# ---------------------------------------------------------------------------


def make_deployments(squads: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Create about 100 deployments per squad, sorted by time."""
    deployments: list[dict[str, Any]] = []
    for squad in squads:
        for _ in range(DEPLOYMENTS_PER_SQUAD):
            deployments.append(
                {
                    "squad_id": squad["squad_id"],
                    "deployed_at": random_time(),
                    "commit_ids": [make_commit_id() for _ in range(random.randint(1, 5))],
                    "status": "failed" if random.random() < FAILURE_RATE else "success",
                }
            )

    # Earliest deployment gets DEP00001, the next DEP00002, and so on.
    deployments.sort(key=lambda d: d["deployed_at"])
    for number, deployment in enumerate(deployments, start=1):
        deployment["deployment_id"] = f"DEP{number:05d}"
        deployment["deployed_at"] = deployment["deployed_at"].isoformat()
    return deployments


# ---------------------------------------------------------------------------
# File 3: pull_requests.csv
# ---------------------------------------------------------------------------


def make_pull_requests(deployments: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Create one merged pull request for every commit in every deployment.

    The order in time is always: first commit -> merged -> deployed.
    """
    pull_requests = []
    for deployment in deployments:
        deployed_at = datetime.fromisoformat(deployment["deployed_at"])
        for commit_id in deployment["commit_ids"]:
            # Merged between 10 minutes and 1 day before the deployment.
            merged_at = deployed_at - timedelta(minutes=random.randint(10, 24 * 60))
            # Work started between 1 hour and 5 days before the merge.
            first_commit_at = merged_at - timedelta(hours=random.randint(1, 5 * 24))
            pull_requests.append(
                {
                    "pr_id": "",  # filled in below, after sorting
                    "squad_id": deployment["squad_id"],
                    "first_commit_at": first_commit_at.isoformat(),
                    "merged_at": merged_at.isoformat(),
                    "commit_id": commit_id,
                }
            )

    # Earliest merge gets PR00001, the next PR00002, and so on.
    pull_requests.sort(key=lambda pr: pr["merged_at"])
    for number, pull_request in enumerate(pull_requests, start=1):
        pull_request["pr_id"] = f"PR{number:05d}"
    return pull_requests


# ---------------------------------------------------------------------------
# File 4: incidents.csv
# ---------------------------------------------------------------------------

INCIDENTS_FROM_FAILED = 120  # most incidents come from failed deployments
INCIDENTS_FROM_SUCCESS = 30  # some "successful" deployments still break things


def make_incidents(deployments: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Create about 150 production incidents, each caused by a deployment.

    The order in time is always: deployed -> incident started -> resolved.
    """
    failed = [d for d in deployments if d["status"] == "failed"]
    succeeded = [d for d in deployments if d["status"] == "success"]
    causes = random.sample(failed, INCIDENTS_FROM_FAILED) + random.sample(
        succeeded, INCIDENTS_FROM_SUCCESS
    )

    incidents = []
    for deployment in causes:
        deployed_at = datetime.fromisoformat(deployment["deployed_at"])
        # The problem shows up between 5 minutes and 6 hours after deploying.
        started_at = deployed_at + timedelta(minutes=random.randint(5, 6 * 60))
        # Fixing it takes between 15 minutes and 1 day.
        resolved_at = started_at + timedelta(minutes=random.randint(15, 24 * 60))
        incidents.append(
            {
                "incident_id": "",  # filled in below, after sorting
                "squad_id": deployment["squad_id"],
                "deployment_id": deployment["deployment_id"],
                "started_at": started_at.isoformat(),
                "resolved_at": resolved_at.isoformat(),
            }
        )

    # Earliest incident gets INC0001, the next INC0002, and so on.
    incidents.sort(key=lambda i: i["started_at"])
    for number, incident in enumerate(incidents, start=1):
        incident["incident_id"] = f"INC{number:04d}"
    return incidents


# ---------------------------------------------------------------------------
# Making the data messy (on purpose!)
# ---------------------------------------------------------------------------
# Each kind of mess hits only a small share of rows, so in total about
# 5-10% of rows have a problem. pulsekit's job is to clean all of it.

MESS_RATE = 0.02  # each kind of mess hits about 2% of rows


def chance(rate: float = MESS_RATE) -> bool:
    """Return True for roughly `rate` of the calls (0.02 = 2%)."""
    return random.random() < rate


def messy_date(value: str) -> str:
    """Rewrite a clean ISO date in one of the other supported formats."""
    moment = datetime.fromisoformat(value)
    formats = [
        moment.strftime("%Y-%m-%d"),  # 2026-12-04 (date only)
        moment.strftime("%d/%m/%Y"),  # 04/12/2026 (day first!)
        f"{moment:%b} {moment.day} {moment:%Y %H:%M}",  # Dec 4 2026 14:03
        str(int(moment.timestamp())),  # 1796393000 (Unix timestamp)
    ]
    return random.choice(formats)


def mess_up_dates(rows: list[dict[str, Any]], fields: list[str]) -> None:
    """Give some dates a different format."""
    for row in rows:
        for field in fields:
            if row[field] and chance():
                row[field] = messy_date(row[field])


def add_duplicates(rows: list[dict[str, Any]], rate: float = 0.015) -> None:
    """Copy some rows and put the copies at random places.

    Half are exact copies; half are near-copies with a messy squad_id.
    """
    copies = []
    for row in rows:
        if chance(rate):
            duplicate = copy.deepcopy(row)
            if random.random() < 0.5 and duplicate["squad_id"]:
                duplicate["squad_id"] = f" {duplicate['squad_id'].lower()} "
            copies.append(duplicate)
    for duplicate in copies:
        rows.insert(random.randint(0, len(rows)), duplicate)


def future_date() -> str:
    """A date in 2027, which is impossible for data collected in 2026."""
    moment = datetime(2027, random.randint(1, 12), random.randint(1, 28), tzinfo=UTC)
    return moment.isoformat()


def mess_up_squads(squads: list[dict[str, str]]) -> None:
    """Add rows with typos, extra spaces and different casing."""
    squads.append({"squad_id": "SQ001", "squad_name": "METRON", "tribe": squads[0]["tribe"]})
    squads.append({"squad_id": "SQ001", "squad_name": "  metron ", "tribe": squads[0]["tribe"]})
    squads.append({"squad_id": "SQ002", "squad_name": "Falcn", "tribe": squads[1]["tribe"]})
    squads.append({"squad_id": "SQ004", "squad_name": "nova", "tribe": squads[3]["tribe"]})


def mess_up_deployments(deployments: list[dict[str, Any]]) -> None:
    """Odd status words, missing squads, future dates, other date formats, duplicates."""
    success_words = ["ok", "OK", "Success", "SUCCESS"]
    failed_words = ["FAIL", "Failed", "rolled back", "error"]
    for deployment in deployments:
        if chance():
            words = success_words if deployment["status"] == "success" else failed_words
            deployment["status"] = random.choice(words)
        if chance(0.01):
            deployment["squad_id"] = ""
        if chance(0.005):
            deployment["deployed_at"] = future_date()
    mess_up_dates(deployments, ["deployed_at"])
    add_duplicates(deployments)


def mess_up_pull_requests(pull_requests: list[dict[str, str]]) -> None:
    """Merged before the first commit, missing squads, other date formats, duplicates."""
    for pull_request in pull_requests:
        if chance(0.01):
            pull_request["first_commit_at"], pull_request["merged_at"] = (
                pull_request["merged_at"],
                pull_request["first_commit_at"],
            )
        if chance(0.01):
            pull_request["squad_id"] = ""
    mess_up_dates(pull_requests, ["first_commit_at", "merged_at"])
    add_duplicates(pull_requests)


def mess_up_incidents(incidents: list[dict[str, str]]) -> None:
    """Empty resolved_at, other date formats, duplicates."""
    for incident in incidents:
        if chance(0.05):
            incident["resolved_at"] = ""
    mess_up_dates(incidents, ["started_at", "resolved_at"])
    add_duplicates(incidents, rate=0.03)


# ---------------------------------------------------------------------------
# Writing files
# ---------------------------------------------------------------------------


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    """Write a list of rows to a CSV file, with a header row."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, rows: list[dict[str, Any]]) -> None:
    """Write a list of rows to a JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(rows, file, indent=2)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    random.seed(SEED)

    # Step 1: make clean data. Order matters: pull requests and incidents
    # are built from the clean deployments.
    squads = make_squads()
    deployments = make_deployments(squads)
    pull_requests = make_pull_requests(deployments)
    incidents = make_incidents(deployments)

    # Step 2: make it messy.
    mess_up_squads(squads)
    mess_up_deployments(deployments)
    mess_up_pull_requests(pull_requests)
    mess_up_incidents(incidents)

    # Step 3: write the files.
    write_csv(OUTPUT_DIR / "squads.csv", squads)
    write_json(OUTPUT_DIR / "deployments.json", deployments)
    write_csv(OUTPUT_DIR / "pull_requests.csv", pull_requests)
    write_csv(OUTPUT_DIR / "incidents.csv", incidents)

    print(
        f"Wrote {len(squads)} squads, {len(deployments)} deployments, "
        f"{len(pull_requests)} pull requests and {len(incidents)} incidents"
    )


if __name__ == "__main__":
    main()
