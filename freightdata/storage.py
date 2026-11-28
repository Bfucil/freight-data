"""Append-only daily files under data/, one folder per dataset.

Daily CSV files keep each commit small and make the history easy to load.
"""

import csv
import json
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"


def day_path(dataset: str, when: datetime, ext: str) -> Path:
    p = DATA / dataset / f"{when:%Y}" / f"{when:%m}" / f"{when:%Y-%m-%d}.{ext}"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def append_csv(dataset, when, header, rows):
    if not rows:
        return
    p = day_path(dataset, when, "csv")
    new = not p.exists()
    with p.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(header)
        w.writerows(rows)


def append_jsonl(dataset, when, records):
    if not records:
        return
    with day_path(dataset, when, "jsonl").open("a", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")


def load_state(name, default):
    p = DATA / "state" / f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else default


def save_state(name, value):
    p = DATA / "state" / f"{name}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, separators=(",", ":")))
