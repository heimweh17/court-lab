from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests
import os
import sys
import threading
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

local = threading.local()


def download(url, timeout=75):
    if not hasattr(local, "http"):
        local.http = requests.Session()
        local.http.mount("https://", HTTPAdapter(max_retries=Retry(
            total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504)
        )))
    return local.http.get(url, timeout=timeout)



def fetch(item):
    y, (kind, name) = item
    p = Path(f"cache/{name}_{y}.parquet")
    if p.exists() and (str(y) not in sys.argv or os.getenv("FORMAL_INPUTS") == "true"):
        return
    r = download(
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
