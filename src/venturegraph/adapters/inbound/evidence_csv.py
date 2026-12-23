import csv
from pathlib import Path


def load(path: Path, extra_columns: list[str]) -> tuple[list[str], list[dict]]:
    """Reads the evidence CSV; missing extra columns are appended to the header."""
    with path.open() as f:
        reader = csv.DictReader(f)
        columns = list(reader.fieldnames or [])
        rows = list(reader)
    return columns + [c for c in extra_columns if c not in columns], rows


def update(path: Path, changes: dict[int, dict], extra_columns: list[str]) -> list[dict]:
    """Writes the changed cells into the file as it is now, and returns the rows as saved.

    Re-reading first keeps cells another command saved since this one loaded the file.
    """
    columns, rows = load(path, extra_columns)
    for i, cells in changes.items():
        rows[i] = rows[i] | cells
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, restval="")
        writer.writeheader()
        writer.writerows(rows)
    return rows


def changed(before: dict, after: dict) -> dict:
    return {k: v for k, v in after.items() if before.get(k) != v}
