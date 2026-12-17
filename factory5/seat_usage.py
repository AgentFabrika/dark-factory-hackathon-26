"""What each seat used: tokens and active time, read from its OpenCode database.

Usage: python3 factory5/seat_usage.py <WORKSPACE>
Run it yourself after the run. `harness usage` does not count OpenCode seats, so these rows go
into FACTORY.md, section 8. Reads counts and times only, never message text.
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import tempfile
from collections import Counter
from pathlib import Path

SEATS = ("Conductor", "Builder", "Optimizer", "Verifier", "Evaluator")
TOKENS = ("input", "cache_read", "cache_write", "output", "reasoning")


def read_seat(workspace: Path, seat: str) -> dict[str, Counter]:
    """Totals per model for one seat. Works on a copy, so the seat's state never changes."""
    folder = Path(workspace) / "band-work/private" / seat.lower() / ".seat/data/opencode"
    if not (folder / "opencode.db").is_file():
        raise FileNotFoundError(f"{seat}: no OpenCode database in {folder}")
    rows: dict[str, Counter] = {}
    model_of = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("opencode.db", "opencode.db-wal"):  # the newest rows may still be in the -wal file
            if (folder / name).is_file():
                shutil.copy(folder / name, tmp)
        db = sqlite3.connect(Path(tmp) / "opencode.db")
        try:
            columns = ", ".join(f"tokens_{t}" for t in TOKENS)
            for sid, model, cost, *tokens in db.execute(f"select id, model, cost, {columns} from session_v2"):
                m = json.loads(model) if model else {}
                model_of[sid] = f"{m.get('providerID', '?')}/{m.get('id', '?')}"
                row = rows.setdefault(model_of[sid], Counter())
                row.update(dict(zip(TOKENS, (t or 0 for t in tokens))), sessions=1, cost=cost or 0)
            for sid, created, completed in db.execute(
                    "select session_id, json_extract(data, '$.time.created'), json_extract(data, '$.time.completed')"
                    " from session_message where type = 'assistant'"):
                if sid in model_of and created and completed:
                    rows[model_of[sid]]["minutes"] += (completed - created) / 60000
        finally:
            db.close()
    return rows


def line(seat: str, model: str, r: Counter) -> str:
    spend = f"${r['cost']:.2f}" if r["cost"] else "from the provider page"
    cells = [seat, model, *(f"{r[t]:,}" for t in TOKENS), f"{r['minutes']:.0f} min", spend]
    return ("| " + " | ".join(cells) + " |").replace("|  |", "| |")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0].startswith("-"):
        print("usage: seat_usage.py <WORKSPACE>", file=sys.stderr)
        return 2
    total, out = Counter(), []
    for seat in SEATS:
        try:
            rows = read_seat(Path(argv[0]), seat)
        except (OSError, ValueError, sqlite3.Error) as e:
            print(f"cannot read {seat}: {e}", file=sys.stderr)
            return 1
        if not rows:
            print(f"warning: {seat} has no session", file=sys.stderr)
        for model, r in rows.items():
            out.append(line(seat, f"`{model}`", r))
            total.update(r)
    print("| Seat | Model | New input | Cache read | Cache write | Output | Reasoning | Active time | Spend |")
    print("|---|---|---|---|---|---|---|---|---|")
    print("\n".join(out + [line("Total", "", total)]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
