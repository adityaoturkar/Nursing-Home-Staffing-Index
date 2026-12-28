import csv
import json

import pytest

from nhindex import download
from nhindex.sources import CATALOG_URL, PROVIDER_INFO_METASTORE_URL, QuarterSource, quarter_bounds
from test_sources import U, quarter_dataset


def source():
    s, e = quarter_bounds("2026Q2")
    return QuarterSource("2026Q2", s, e,
                         "https://data.cms.gov/data-api/v1/dataset/00000000-0000-0000-0000-000000000000/data",
                         None)


def fake_api(total, state="CA"):
    rows = [{"PROVNUM": f"{i:06d}", "STATE": state} for i in range(total)]
    calls = []

    def fetch(url, params):
        calls.append(params)
        if url.endswith("/stats"):
            return {"data": {"found_rows": total}}
        o, n = params["offset"], params["size"]
        return rows[o:o + n]
    return fetch, calls


def test_pages_until_short_page(monkeypatch):
    monkeypatch.setattr(download, "PAGE_SIZE", 10)
    fetch, calls = fake_api(25)
    rows = download.download_state_rows(source(), "CA", fetch=fetch)
    assert len(rows) == 25
    assert [c["offset"] for c in calls[1:]] == [0, 10, 20]
    assert all(c["filter[STATE]"] == "CA" for c in calls)


def test_row_count_must_match_api(monkeypatch):
    monkeypatch.setattr(download, "PAGE_SIZE", 10)
    fetch, _ = fake_api(25)

    def short(url, params):
        out = fetch(url, params)
        return {"data": {"found_rows": 30}} if url.endswith("/stats") else out
    with pytest.raises(RuntimeError, match="API reports 30"):
        download.download_state_rows(source(), "CA", fetch=short)


def test_rejects_other_states(monkeypatch):
    fetch, _ = fake_api(3, state="NV")
    with pytest.raises(RuntimeError, match="other states"):
        download.download_state_rows(source(), "CA", fetch=fetch)


def test_csv_keeps_values_as_text(tmp_path):
    path = tmp_path / "x.csv"
    download.write_rows_csv([{"PROVNUM": "055001", "COUNTY_FIPS": "037"}], path)
    with path.open() as f:
        assert next(csv.DictReader(f)) == {"PROVNUM": "055001", "COUNTY_FIPS": "037"}


def fake_cms():
    """A fake CMS: a catalog with two quarters and rows for CA and NV."""
    catalog = {"dataset": [quarter_dataset(2026, 1, U.format(1)), quarter_dataset(2026, 2, U.format(2))]}
    rows = {s: [{"PROVNUM": f"{s}{i}", "STATE": s} for i in range(3)] for s in ("CA", "NV")}

    def fetch(url, params):
        if url == CATALOG_URL:
            return catalog
        if url == PROVIDER_INFO_METASTORE_URL:
            return {"distribution": [{"downloadURL": "https://x/provider.csv"}]}
        state = params["filter[STATE]"]
        if url.endswith("/stats"):
            return {"data": {"found_rows": len(rows[state])}}
        return rows[state][params["offset"]:params["offset"] + params["size"]]
    return fetch


def test_download_all_writes_one_file_per_state_and_quarter(tmp_path):
    fetch = fake_cms()
    get = lambda url: b"CCN,State\n"
    download.download_all(tmp_path, ("CA",), 2, fetch=fetch, get=get)
    download.download_all(tmp_path, ("CA", "NV"), 2, fetch=fetch, get=get)
    names = sorted(p.name for p in tmp_path.glob("pbj_*.csv"))
    assert names == ["pbj_nurse_CA_2026Q1.csv", "pbj_nurse_CA_2026Q2.csv",
                     "pbj_nurse_NV_2026Q1.csv", "pbj_nurse_NV_2026Q2.csv"]
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert [(e["state"], e["quarter"]) for e in manifest["pbj"]] == [
        ("CA", "2026Q1"), ("CA", "2026Q2"), ("NV", "2026Q1"), ("NV", "2026Q2")]
    # Downloading NV only afterwards keeps CA in the manifest.
    download.download_all(tmp_path, ("NV",), 2, fetch=fetch, get=get)
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert len(manifest["pbj"]) == 4
