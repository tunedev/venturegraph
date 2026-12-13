import csv
from pathlib import Path


def load(path: Path, extra_columns: list[str]) -> tuple[list[str], list[dict]]:
    """Reads the evidence CSV; missing extra columns are appended to the header."""
    with path.open() as f:
        reader = csv.DictReader(f)
        columns = list(reader.fieldnames or [])
        rows = list(reader)
    return columns + [c for c in extra_columns if c not in columns], rows


def save(path: Path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, restval="")
        writer.writeheader()
        writer.writerows(rows)
