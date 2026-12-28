import openpyxl
import pytest
from conftest import pbj_row

from nhindex import validate as v
from nhindex import validate_report as vr

HEADER = list(v.LTCCC_COLUMNS)


def ltccc_xlsx(path, rows):
    """A minimal LTCCC-style workbook: a 'Nurse' sheet with their headers."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = v.LTCCC_NURSE_SHEET
    ws.append(["Extra column"] + HEADER)
    for r in rows:
        ws.append(["x"] + [r.get(c) for c in HEADER])
    wb.save(path)
    return path


def ltccc_row(provnum, state="CA", census=50.0, total=220.0, rn=40.0, care=220.0, ctr=0.0):
    return {"PROVNUM": provnum, "State": state, "PROVNAME": "TEST HOME", "MDScensus": census,
            "Total Nurse Staff Hours": total, "Total Nurse Care Staff Hours (excl. Admin/DON)": care,
            "Total RN Hours (w/ Admin, DON)": rn, "Total Contract Hours": ctr,
            "Total Nurse Staff HPRD": total / census, "Total RN Staff HPRD": rn / census,
            "Total Nurse Care Staff HPRD (excl. Admin/DON)": care / census,
            "% Total Nurse Contract": ctr / total}


def full_quarter(provnum, **kw):
    """One row per day of 2026Q2 (91 days) for a home."""
    return [pbj_row(provnum=provnum, date=f"2026{m:02d}{d:02d}", **kw)
            for m, days in ((4, 30), (5, 31), (6, 30)) for d in range(1, days + 1)]


def test_reads_states_and_keeps_ids_as_text(tmp_path):
    path = ltccc_xlsx(tmp_path / "l.xlsx", [
        ltccc_row("05A364"), ltccc_row(55001), ltccc_row("295001", state="NV")])
    rows = v.read_ltccc_nurse(path, ("CA",))
    assert [r["provnum"] for r in rows] == ["05A364", "055001"]
    assert [r["provnum_was_number"] for r in rows] == [False, True]


def test_contract_share_written_as_a_percentage_is_read_as_a_fraction(tmp_path):
    # LTCCC's Q2 2025 file writes 3.87 for 3.87%; its Q2 2026 file writes 0.0387.
    pct = ltccc_row("055001", ctr=22.0)
    pct["% Total Nurse Contract"] = 10.0
    zero = ltccc_row("055002")
    rows = v.read_ltccc_nurse(ltccc_xlsx(tmp_path / "p.xlsx", [pct, zero]), ("CA",))
    assert [r["contract_share"] for r in rows] == [pytest.approx(0.10), 0]
    assert all(r["contract_share_was_percent"] for r in rows)

    frac = v.read_ltccc_nurse(ltccc_xlsx(tmp_path / "f.xlsx", [ltccc_row("055001", ctr=22.0)]),
                              ("CA",))
    assert frac[0]["contract_share"] == pytest.approx(0.10)
    assert not frac[0]["contract_share_was_percent"]


def test_missing_column_is_an_error(tmp_path):
    wb = openpyxl.Workbook()
    wb.active.title = v.LTCCC_NURSE_SHEET
    wb.active.append(["PROVNUM", "State"])
    wb.save(tmp_path / "bad.xlsx")
    with pytest.raises(ValueError, match="no column"):
        v.read_ltccc_nurse(tmp_path / "bad.xlsx", ("CA",))


def test_identical_homes_show_no_difference(build, tmp_path):
    # Default pbj_row: census 50; RN 40 + LPN 30 + CNA 150 = 220 hours a day.
    con = build(full_quarter("055001"))
    v.load_ltccc(con, v.read_ltccc_nurse(
        ltccc_xlsx(tmp_path / "l.xlsx", [ltccc_row("055001")]), ("CA",)), "2026Q2")
    (row,) = v.facility_comparison(con, "2026Q2", ("CA",))
    assert row["ours_census"] == pytest.approx(50)
    assert row["ours_total_hprd"] == pytest.approx(4.4)
    assert all(s["homes_different"] == 0 for s in v.difference_stats([row]))
    m = v.match_summary(con, "2026Q2", ("CA",))
    assert (m["ours"], m["ltccc"], m["matched"]) == (1, 1, 1)


def test_real_differences_are_found_and_ranked(build, tmp_path):
    con = build(full_quarter("055001") + full_quarter("055002"),
                provider_ccns=("055001", "055002"))
    v.load_ltccc(con, v.read_ltccc_nurse(ltccc_xlsx(tmp_path / "l.xlsx", [
        ltccc_row("055001", total=200.0),   # LTCCC has 20 fewer hours a day
        ltccc_row("055002"),
        ltccc_row("055003"),                # only in LTCCC
    ]), ("CA",)), "2026Q2")
    rows = v.facility_comparison(con, "2026Q2", ("CA",))
    assert rows[0]["provnum"] == "055001"
    assert rows[0]["diff_total_hprd"] == pytest.approx(0.4)
    stats = {s["measure"]: s for s in v.difference_stats(rows)}
    assert stats["Total nurse hours per resident day"]["homes_different"] == 1
    m = v.match_summary(con, "2026Q2", ("CA",))
    assert (m["matched"], m["only_ltccc"], m["only_ours"]) == (2, 1, 0)


def test_state_measures_are_weighted_not_averaged(build):
    # Home A: 10 residents, 100 hours a day (10 HPRD). Home B: 90 residents, 270 h (3 HPRD).
    # Weighted: 370 / 100 = 3.7. An average of averages would wrongly give 6.5.
    con = build(full_quarter("055001", census="10", rn=0, lpn=0, cna=100)
                + full_quarter("055002", census="90", rn=0, lpn=0, cna=270),
                provider_ccns=("055001", "055002"))
    m = v.state_measures(con, "2026Q2", "CA")
    assert m["total_hprd"] == pytest.approx(3.7)
    assert m["avg_residents"] == pytest.approx(100)
    assert m["nursing_homes"] == 2


def test_weekend_drop(build):
    rows = []
    for r in full_quarter("055001"):
        weekend = r["WorkDate"] in {"20260404", "20260405"}  # a Saturday and a Sunday
        rows.append(pbj_row(date=r["WorkDate"], cna=100.0 if weekend else 150.0))
    con = build(rows)
    m = v.state_measures(con, "2026Q2", "CA")
    assert m["weekday_hprd"] > m["weekend_hprd"]
    # Only that one weekend is low; the other weekends are normal.
    assert 0 < m["weekend_drop"] < 0.25


@pytest.mark.parametrize("ours,target,expected", [
    (4.3885, {"value": 4.39, "unit": "hprd", "decimals": 2}, "Matches"),
    (4.3840, {"value": 4.39, "unit": "hprd", "decimals": 2}, "Differs"),
    (0.1262, {"value": 0.13, "unit": "share", "decimals": 0}, "Matches"),
    (0.0220, {"value": 0.022, "unit": "share", "decimals": 1}, "Matches"),
    (101137.9, {"value": 101138, "unit": "count", "decimals": 0, "approximate": True}, "Matches"),
    (101130.0, {"value": 101138, "unit": "count", "decimals": 0, "approximate": True}, "Differs"),
])
def test_target_status(ours, target, expected):
    assert vr.target_status(ours, target)[0] == expected


def test_signed_never_shows_negative_zero():
    assert vr.signed(-0.000001, 4) == "0"
    assert vr.signed(0.0025, 4) == "+0.0025"
    assert vr.signed(-0.1, 1) == "-0.1"
