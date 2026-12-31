"""Immutable historical inputs. Only exact, reviewed revisions may also pass."""
from pathlib import Path
import hashlib
import json


def inventory():
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(Path("cache").glob("*.parquet"))
        if not p.name.startswith("player_box_")
    }


def verify(actual, frozen):
    reviewed = json.loads(Path("analysis/reviewed-inputs.json").read_text())
    errors = [
        f"{k} expected {v}, got {actual.get(k)}"
        for k, v in frozen.items()
        if "2027" not in k and actual.get(k) not in
        {v, reviewed.get(k, {}).get("sha256", "")}
    ]
    if errors:
        raise ValueError("Historical input revision. Review before refreshing.\n" + "\n".join(errors))


if __name__ == "__main__":
    actual = inventory()
    frozen = json.loads(Path("analysis/inputs.json").read_text())
    if set(actual) != set(frozen) or len(actual) != 28:
        raise ValueError(f"Unexpected inventory: {set(actual) ^ set(frozen)}")
    verify(actual, frozen)
    Path("site/sources.json").write_text(json.dumps(actual, indent=2))
