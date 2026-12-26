from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests
import sys


def fetch(item):
    y, (kind, name) = item
    p = Path(f"cache/{name}_{y}.parquet")
    if p.exists() and str(y) not in sys.argv:
        return
    r = requests.get(
        f"https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_mens_college_basketball_{kind}/{p.name}",
        timeout=75,
    )
    r.raise_for_status()
    assert r.content[:4] == r.content[-4:] == b"PAR1"
    p.write_bytes(r.content)


if __name__ == "__main__":
    Path("cache").mkdir(exist_ok=True)
    with ThreadPoolExecutor(5) as pool:
        list(
            pool.map(
                fetch,
                [
                    (y, k)
                    for y in range(2027, 2013, -1)
                    for k in [
                        ("schedules", "mbb_schedule"),
                        ("team_boxscores", "team_box"),
                    ]
                ],
            )
        )
