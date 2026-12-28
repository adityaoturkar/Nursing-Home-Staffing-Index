import csv
from pathlib import Path

import pytest

from nhindex import db
from nhindex.db import ALL_HOUR_COLUMNS

PBJ_COLUMNS = (
    ["PROVNUM", "PROVNAME", "CITY", "STATE", "COUNTY_NAME", "COUNTY_FIPS",
     "CY_Qtr", "WorkDate", "MDScensus"] + ALL_HOUR_COLUMNS
)


def pbj_row(provnum="055001", date="20260401", census="50", qtr="2026Q2",
            state="CA", county_fips="37", rn=40.0, lpn=30.0, cna=150.0, **over):
    """One PBJ row with sensible defaults; everything stored as text."""
    hours = {c: 0.0 for c in ALL_HOUR_COLUMNS}
    for col, val in (("Hrs_RN", rn), ("Hrs_LPN", lpn), ("Hrs_CNA", cna)):
        hours[col] = val
        hours[f"{col}_emp"] = val
    row = {
        "PROVNUM": provnum, "PROVNAME": "TEST HOME", "CITY": "LA", "STATE": state,
        "COUNTY_NAME": "Los Angeles", "COUNTY_FIPS": county_fips, "CY_Qtr": qtr,
        "WorkDate": date, "MDScensus": census,
        **{k: str(v) for k, v in hours.items()},
    }
    row.update({k: str(v) for k, v in over.items()})
    return row


def write_csv(path: Path, rows: list[dict]) -> Path:
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=PBJ_COLUMNS, quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.fixture
def build_quarters(tmp_path):
    """build_quarters({quarter: rows}) -> DuckDB connection with pbj_daily built."""
    def _build(by_quarter, provider_ccns=("055001",), states=("CA",)):
        paths = [write_csv(tmp_path / f"pbj_nurse_CA_{q}.csv", rows) for q, rows in by_quarter.items()]
        prov = tmp_path / "provider_info_national.csv"
        with prov.open("w", newline="") as f:
            w = csv.writer(f, quoting=csv.QUOTE_ALL)
            w.writerow(["CMS Certification Number (CCN)", "Provider Name", "State"])
            for ccn in provider_ccns:
                w.writerow([ccn, "TEST HOME", "CA"])
            w.writerow(["015009", "ALABAMA HOME", "AL"])
        con = db.connect()
        db.load_raw_pbj(con, paths, states)
        db.load_provider_info(con, prov, states)
        db.build_pbj_daily(con)
        return con
    return _build


@pytest.fixture
def build(build_quarters):
    """build(rows) -> DuckDB connection with pbj_daily built from one quarter's rows."""
    def _build(rows, quarter="2026Q2", provider_ccns=("055001",), states=("CA",)):
        return build_quarters({quarter: rows}, provider_ccns, states)
    return _build
