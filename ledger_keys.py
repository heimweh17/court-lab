"""Join a rescheduled fixture to its original immutable research records."""

from functools import lru_cache
from datetime import datetime
from zoneinfo import ZoneInfo
import json
from pathlib import Path


@lru_cache(maxsize=1)
def archive():
    path = Path("site/lock-archive.json")
    return json.loads(path.read_text()) if path.exists() else {}


def key_for(day, i, h, a, v, p, stamp):
    for version in archive().get(str(i), []) if stamp else []:
        old = version["game"]
        if old[1:5] == [i, h, a, v] and old[7:9] == [p, stamp]:
            return f"{i}/{old[0]}/{h}/{a}/{v}"
    return f"{i}/{day}/{h}/{a}/{v}"


def eligible_record(key, day, asof):
    recorded = datetime.fromisoformat(asof)
    return recorded.tzinfo is not None and (
        recorded.astimezone(ZoneInfo("America/New_York")).date().isoformat()
        < min(day, key.split("/")[1])
    )
