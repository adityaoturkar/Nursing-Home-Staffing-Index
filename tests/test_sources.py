from datetime import date

import pytest

from nhindex.sources import pbj_quarters, provider_info_url, quarter_bounds, quarter_label

U = "{:08d}-0000-0000-0000-000000000000"


def quarter_dataset(year, q, uuid, extra_latest=None, temporal_as_string=False):
    start, end = quarter_bounds(f"{year}Q{q}")
    temporal = (f"{start}/{end}" if temporal_as_string
                else [{"@type": "PeriodOfTime", "startDate": str(start), "endDate": str(end)}])
    dists = [
        {"format": "CSV", "temporal": temporal, "downloadURL": f"https://x/{uuid}.csv",
         "resourcesAPI": f"https://data.cms.gov/data-api/v1/dataset-resources/{uuid}"},
        {"format": "API", "temporal": temporal,
         "accessURL": f"https://data.cms.gov/data-api/v1/dataset/{uuid}/data"},
    ]
    if extra_latest:
        dists.insert(0, {"format": "API", "temporal": temporal, "description": "latest",
                         "accessURL": f"https://data.cms.gov/data-api/v1/dataset/{extra_latest}/data"})
    return {"title": f"Payroll Based Journal Daily Nurse Staffing : {start}", "distribution": dists}


def test_quarter_bounds_and_label():
    assert quarter_bounds("2024Q1") == (date(2024, 1, 1), date(2024, 3, 31))
    assert quarter_bounds("2025Q4") == (date(2025, 10, 1), date(2025, 12, 31))
    assert quarter_label(date(2026, 5, 17)) == "2026Q2"
    with pytest.raises(ValueError):
        quarter_bounds("2026Q5")


def test_picks_newest_quarters_oldest_first_and_ignores_non_nurse():
    datasets = [quarter_dataset(2023 + i // 4, i % 4 + 1, U.format(i)) for i in range(12)]
    datasets.append({"title": "Payroll Based Journal Daily Non-Nurse Staffing : 2026-04-01",
                     "distribution": datasets[-1]["distribution"]})
    got = pbj_quarters({"dataset": datasets}, n=8)
    assert [q.quarter for q in got] == [
        "2024Q1", "2024Q2", "2024Q3", "2024Q4", "2025Q1", "2025Q2", "2025Q3", "2025Q4"]


def test_uses_quarter_api_not_latest_alias():
    ds = quarter_dataset(2026, 2, U.format(2), extra_latest=U.format(99), temporal_as_string=True)
    (q,) = pbj_quarters({"dataset": [ds]}, n=1)
    assert q.dataset_id == U.format(2)
    assert q.stats_url.endswith(f"{U.format(2)}/data-viewer/stats")


def test_too_few_quarters_is_an_error():
    with pytest.raises(RuntimeError):
        pbj_quarters({"dataset": [quarter_dataset(2026, 1, U.format(1))]}, n=8)


def test_provider_info_url():
    meta = {"distribution": [{"downloadURL": "https://x/NH_ProviderInfo_Nov2026.csv"}]}
    assert provider_info_url(meta).endswith(".csv")
