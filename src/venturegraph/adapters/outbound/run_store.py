"""Cycle runs on disk: root/<run_id>/ holds manifest.json, calls.jsonl and report.md;
root/pins.json holds values fixed by the first run that set them."""

import json
from pathlib import Path

from venturegraph.core.run_log import Call, from_line, to_line


class FileRunStore:
    def __init__(self, root: Path):
        self.root = root

    def create(self, manifest: dict) -> str:
        run_id = manifest["run_id"]
        directory = self.root / run_id
        directory.mkdir(parents=True)
        (directory / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        return run_id

    def append(self, run_id: str, calls: list[Call]) -> None:
        with (self.root / run_id / "calls.jsonl").open("a") as f:
            f.writelines(to_line(call) + "\n" for call in calls)

    def calls(self, run_id: str) -> list[Call]:
        if not (self.root / run_id).is_dir():
            raise FileNotFoundError(f"no run {run_id} in {self.root}")
        path = self.root / run_id / "calls.jsonl"
        return [from_line(line) for line in path.read_text().splitlines()] if path.exists() else []

    def latest_before(self, run_id: str) -> str | None:
        """The newest earlier run that finished, which is one with a report."""
        finished = [p.parent.name for p in self.root.glob("*/report.md") if p.parent.name < run_id]
        return max(finished, default=None)

    def write_report(self, run_id: str, text: str) -> Path:
        path = self.root / run_id / "report.md"
        path.write_text(text)
        return path

    def pin(self, key: str, value: str) -> str:
        """The value first pinned under key; pins value when the key is new."""
        path = self.root / "pins.json"
        pins = json.loads(path.read_text()) if path.exists() else {}
        if key not in pins:
            pins[key] = value
            self.root.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(pins, indent=2) + "\n")
        return pins[key]

    def cached(self, step: str) -> dict[tuple[str, str, str, str], Call]:
        """Answered calls of step in every run by row, prompt, model and input; latest wins."""
        calls = (
            call
            for path in sorted(self.root.glob("*/calls.jsonl"))
            for call in map(from_line, path.read_text().splitlines())
        )
        return {
            (c.row_id, c.prompt_hash, c.model, c.input_hash): c
            for c in calls
            if c.step == step and c.cache in ("miss", "hit")
        }
