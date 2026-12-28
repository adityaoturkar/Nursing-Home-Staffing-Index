"""Find the files to download in the CMS data catalogs.

data.cms.gov lists every dataset in one catalog file (data.json). Each PBJ
quarter is its own dataset, with a CSV download and an API that can filter
by state. This module reads the catalog and picks out the newest quarters.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

CATALOG_URL = "https://data.cms.gov/data.json"
PBJ_NURSE_TITLE = "Payroll Based Journal Daily Nurse Staffing :"
# Provider Information lives in a separate catalog (the Provider Data Catalog).
PROVIDER_INFO_METASTORE_URL = (
    "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/4pq5-n9py"
)

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


@dataclass(frozen=True)
class QuarterSource:
    quarter: str  # e.g. "2026Q2"
    start: date
    end: date
    api_url: str  # .../dataset/<uuid>/data
    csv_url: str | None

    @property
    def dataset_id(self) -> str:
        return _UUID.search(self.api_url).group(0)

    @property
    def stats_url(self) -> str:
        return self.api_url.removesuffix("/data") + "/data-viewer/stats"


def quarter_label(d: date) -> str:
    return f"{d.year}Q{(d.month - 1) // 3 + 1}"


def quarter_bounds(label: str) -> tuple[date, date]:
    """'2026Q2' -> (2026-04-01, 2026-06-30)."""
    m = re.fullmatch(r"(\d{4})Q([1-4])", label)
    if not m:
        raise ValueError(f"Not a quarter label: {label!r}")
    year, q = int(m.group(1)), int(m.group(2))
    start = date(year, 3 * (q - 1) + 1, 1)
    end = date(year + 1, 1, 1) if q == 4 else date(year, 3 * q + 1, 1)
    return start, date.fromordinal(end.toordinal() - 1)


def _period(temporal) -> tuple[date, date] | None:
    """The catalog writes periods either as 'a/b' or as [{startDate, endDate}]."""
    if isinstance(temporal, list) and temporal:
        temporal = temporal[0]
    if isinstance(temporal, dict):
        a, b = temporal.get("startDate"), temporal.get("endDate")
    elif isinstance(temporal, str) and "/" in temporal:
        a, b = temporal.split("/", 1)
    else:
        return None
    try:
        return date.fromisoformat(a[:10]), date.fromisoformat(b[:10])
    except (TypeError, ValueError):
        return None


def _uuid(text: str | None) -> str | None:
    m = _UUID.search(text or "")
    return m.group(0) if m else None


def pbj_quarters(catalog: dict, n: int = 8) -> list[QuarterSource]:
    """The newest n complete quarters of PBJ Daily Nurse Staffing, oldest first.

    A quarter can list two API links: a rolling "latest" alias and the
    quarter's own dataset. We use the one whose id matches the CSV file, so
    the API rows and the published CSV are the same release.
    """
    found: dict[str, QuarterSource] = {}
    for ds in catalog.get("dataset", []):
        if not ds.get("title", "").startswith(PBJ_NURSE_TITLE):
            continue
        by_period: dict[tuple[date, date], dict] = {}
        for dist in ds.get("distribution", []):
            period = _period(dist.get("temporal"))
            if period is None:
                continue
            slot = by_period.setdefault(period, {"api": [], "csv": None})
            if dist.get("format") == "API":
                slot["api"].append(dist)
            elif dist.get("format") == "CSV":
                slot["csv"] = dist
        for (start, end), slot in by_period.items():
            label = quarter_label(start)
            if (start, end) != quarter_bounds(label) or not slot["api"]:
                continue  # not a whole calendar quarter
            csv_id = _uuid((slot["csv"] or {}).get("resourcesAPI"))
            api = next(
                (a for a in slot["api"] if csv_id and _uuid(a.get("accessURL")) == csv_id),
                None,
            ) or next(
                (a for a in slot["api"] if a.get("description") != "latest"),
                slot["api"][0],
            )
            found[label] = QuarterSource(
                quarter=label,
                start=start,
                end=end,
                api_url=api["accessURL"],
                csv_url=(slot["csv"] or {}).get("downloadURL"),
            )
    labels = sorted(found)[-n:]
    if len(labels) < n:
        raise RuntimeError(f"Catalog lists only {len(labels)} PBJ quarters, need {n}")
    return [found[q] for q in labels]


def provider_info_url(metastore: dict) -> str:
    for dist in metastore.get("distribution", []):
        url = dist.get("downloadURL", "")
        if url.lower().endswith(".csv"):
            return url
    raise RuntimeError("Provider Information entry has no CSV download")
