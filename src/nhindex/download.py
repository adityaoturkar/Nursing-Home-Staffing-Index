"""Download rows for the configured states from CMS, as raw CSV files.

PBJ: for each state and quarter we ask the data.cms.gov API for that state's
rows only, 5,000 rows a page, and check the total against the API's own row
count before saving. Every value is saved exactly as text, so nothing (such
as leading zeros) is lost.

Provider Information: the national file is small (~9 MB), so we save it
whole; the load step keeps the configured states.
"""

from __future__ import annotations

import csv
import hashlib
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .sources import (
    CATALOG_URL,
    PROVIDER_INFO_METASTORE_URL,
    QuarterSource,
    pbj_quarters,
    provider_info_url,
)

PAGE_SIZE = 5000

Fetch = Callable[[str, dict], object]


def _get(url: str, params: dict | None = None, retries: int = 4) -> bytes:
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    # No custom User-Agent: the Provider Data Catalog answers 403 to unfamiliar
    # ones, but accepts Python's standard "Python-urllib/x.y".
    req = urllib.request.Request(url)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return resp.read()
        except OSError:
            if attempt == retries - 1:
                raise
            time.sleep(2**attempt)
    raise AssertionError("unreachable")


def fetch_json(url: str, params: dict | None = None) -> object:
    return json.loads(_get(url, params))


def pbj_filename(state: str, quarter: str) -> str:
    return f"pbj_nurse_{state}_{quarter}.csv"


def download_state_rows(
    source: QuarterSource, state: str, fetch: Fetch = fetch_json
) -> list[dict]:
    """All rows for one state and quarter, checked against the API's count."""
    expected = fetch(source.stats_url, {"filter[STATE]": state})["data"]["found_rows"]
    rows: list[dict] = []
    offset = 0
    while True:
        page = fetch(
            source.api_url,
            {"filter[STATE]": state, "size": PAGE_SIZE, "offset": offset},
        )
        rows.extend(page)
        if len(page) < PAGE_SIZE:
            break
        offset += PAGE_SIZE
    if len(rows) != expected:
        raise RuntimeError(
            f"{source.quarter}: got {len(rows)} rows but the API reports {expected}"
        )
    bad = {r.get("STATE") for r in rows} - {state}
    if bad:
        raise RuntimeError(f"{source.quarter}: rows from other states {bad}")
    return rows


def write_rows_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        raise ValueError(f"No rows to write to {path}")
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download_all(
    raw_dir: Path,
    states: tuple[str, ...],
    n_quarters: int = 8,
    force: bool = False,
    fetch: Fetch = fetch_json,
    get: Callable[[str], bytes] = _get,
) -> dict:
    """Download every configured state and quarter into raw_dir.

    manifest.json is merged, not replaced: downloading new states later keeps
    the record of the files already there.
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    mpath = raw_dir / "manifest.json"
    old = json.loads(mpath.read_text()) if mpath.exists() else {}
    entries = {(e["state"], e["quarter"]): e for e in old.get("pbj", []) if "state" in e}

    sources = pbj_quarters(fetch(CATALOG_URL, None), n_quarters)
    for state in states:
        for src in sources:
            path = raw_dir / pbj_filename(state, src.quarter)
            if force or not path.exists():
                print(f"  PBJ {state} {src.quarter}: downloading ...", flush=True)
                write_rows_csv(download_state_rows(src, state, fetch), path)
            else:
                print(f"  PBJ {state} {src.quarter}: already downloaded", flush=True)
            entries[(state, src.quarter)] = {
                "state": state,
                "quarter": src.quarter,
                "file": path.name,
                "dataset_id": src.dataset_id,
                "api_url": src.api_url,
                "national_csv_url": src.csv_url,
                "sha256": _sha256(path),
            }

    url = provider_info_url(fetch(PROVIDER_INFO_METASTORE_URL, None))
    path = raw_dir / "provider_info_national.csv"
    if force or not path.exists():
        print("  Provider Information: downloading ...", flush=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(get(url))
        tmp.replace(path)
    else:
        print("  Provider Information: already downloaded", flush=True)

    manifest = {
        "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "pbj": [entries[k] for k in sorted(entries)],
        "provider_info": {"file": path.name, "url": url, "sha256": _sha256(path)},
    }
    mpath.write_text(json.dumps(manifest, indent=2))
    return manifest
