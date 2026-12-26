from pathlib import Path
import hashlib
import json


def inventory():
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(Path("cache").glob("*.parquet"))
        if not p.name.startswith("player_box_")
    }


if __name__ == "__main__":
    actual = inventory()
    frozen = json.loads(Path("analysis/inputs.json").read_text())
    assert len(actual) == 28
    assert all(actual.get(k) == v for k, v in frozen.items() if "2027" not in k), (
        "Historical input revision. Review before refreshing."
    )
    Path("site/sources.json").write_text(json.dumps(actual, indent=2))
