# Data contract

This document says what valid data looks like for each raw file.
pulsekit cleans what it can (dates, names, status words, duplicates).
A row that still breaks a rule after cleaning is **invalid**: it goes to
`silver_quarantine` with a `reason`, and is never silently dropped.

## Rules for every file

- **Dates** are accepted in these formats and always stored as UTC:
  - ISO: `2026-12-04T14:03:00+00:00`
  - Date only: `2026-12-04` (read as midnight UTC)
  - Day first: `04/12/2026` (day/month/year, never month/day)
  - Text: `Dec 4 2026 14:03`
  - Unix timestamp in seconds: `1796393000`
- **No date in the future.** Any date after the moment of loading is invalid.
- **`squad_id`** is trimmed and upper-cased before checking (` sq001 ` → `SQ001`)
  and must exist in `squads.csv`.
- **Duplicates:** rows with the same id are duplicates. Keep one, drop the rest.

## squads.csv

One row is a squad.

| Column | Type | Required | Rules |
|---|---|---|---|
| `squad_id` | text | yes | Format `SQ` + 3 digits, e.g. `SQ001` |
| `squad_name` | text | yes | Matched to a known name: trimmed, case ignored, small typos fixed (`Falcn` → `Falcon`) |
| `tribe` | text | yes | Not empty |

After cleaning, there is exactly one row per `squad_id`.

## deployments.json

One row is a deployment to production.

| Column | Type | Required | Rules |
|---|---|---|---|
| `deployment_id` | text | yes | Unique, e.g. `DEP00001` |
| `squad_id` | text | yes | A known squad |
| `deployed_at` | datetime | yes | A supported format, not in the future |
| `commit_ids` | list of text | yes | At least one commit id |
| `status` | text | yes | After cleaning: `success` or `failed` |

Status words are cleaned like this (case ignored):

| Raw word | Becomes |
|---|---|
| `success`, `ok` | `success` |
| `failed`, `fail`, `error`, `rolled back` | `failed` |
| anything else | invalid |

## pull_requests.csv

One row is a merged pull request.

| Column | Type | Required | Rules |
|---|---|---|---|
| `pr_id` | text | yes | Unique, e.g. `PR00001` |
| `squad_id` | text | yes | A known squad |
| `first_commit_at` | datetime | yes | A supported format, not in the future |
| `merged_at` | datetime | yes | A supported format, **after** `first_commit_at` |
| `commit_id` | text | yes | Should appear in a deployment's `commit_ids` |

A pull request whose `commit_id` is in no deployment is still valid, but it
has no lead time.

## incidents.csv

One row is a production incident.

| Column | Type | Required | Rules |
|---|---|---|---|
| `incident_id` | text | yes | Unique, e.g. `INC0001` |
| `squad_id` | text | yes | A known squad |
| `deployment_id` | text | yes | Must exist in `deployments.json` |
| `started_at` | datetime | yes | A supported format, not in the future |
| `resolved_at` | datetime | no | Empty means still open. If filled: **after** `started_at` |

An open incident (empty `resolved_at`) is valid, but it is left out of
time to restore.

## Reasons for quarantine

Use these short codes in the `reason` column, so they are easy to count:

| Reason | Meaning |
|---|---|
| `missing_required` | A required column is empty |
| `invalid_date` | A date can't be read in any supported format |
| `future_date` | A date is after the moment of loading |
| `unknown_squad` | `squad_id` is not in `squads.csv` |
| `unknown_status` | A status word isn't in the table above |
| `wrong_order` | `merged_at` before `first_commit_at`, or `resolved_at` before `started_at` |
| `unknown_deployment` | An incident points to a deployment that doesn't exist |
