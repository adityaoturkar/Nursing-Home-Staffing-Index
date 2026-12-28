from conftest import pbj_row

from nhindex import checks


def one(con, sql):
    return con.execute(sql).fetchone()


def test_keeps_only_configured_states(build):
    rows = [pbj_row(), pbj_row(provnum="295001", state="NV"), pbj_row(provnum="035001", state="AZ")]
    con = build(rows)
    assert one(con, "SELECT count(*), min(state), max(state) FROM pbj_daily") == (1, "CA", "CA")
    assert one(con, "SELECT count(*) FROM provider_info") == (1,)

    con = build(rows, states=("CA", "NV"))
    assert con.execute("SELECT state FROM pbj_daily ORDER BY 1").fetchall() == [("CA",), ("NV",)]


def test_county_code_uses_each_rows_own_state(build):
    rows = [pbj_row(county_fips="37"), pbj_row(provnum="295001", state="NV", county_fips="3")]
    con = build(rows, states=("CA", "NV"))
    assert con.execute("SELECT state, county_fips5 FROM pbj_daily ORDER BY 1").fetchall() \
        == [("CA", "06037"), ("NV", "32003")]


def test_provnum_keeps_leading_zeros(build):
    con = build([pbj_row(provnum="055001")])
    assert one(con, "SELECT provnum, typeof(provnum) FROM pbj_daily") == ("055001", "VARCHAR")
    assert one(con, "SELECT provnum FROM provider_info") == ("055001",)


def test_county_code_is_state_plus_padded_county(build):
    con = build([pbj_row(county_fips="37"), pbj_row(date="20260402", county_fips="001")])
    assert [r[0] for r in con.execute("SELECT county_fips5 FROM pbj_daily ORDER BY work_date").fetchall()] \
        == ["06037", "06001"]


def test_nurse_hours_add_totals_not_emp_and_ctr(build):
    con = build([pbj_row(rn=40, lpn=30, cna=150, Hrs_RNDON=8, Hrs_RNDON_emp=8,
                         Hrs_MedAide=10, Hrs_MedAide_ctr=10)])
    assert one(con, """SELECT rn_with_admin_hours, lpn_with_admin_hours, aide_hands_on_hours,
                              nurse_with_admin_hours, nurse_with_admin_hours_ctr FROM pbj_daily""") \
        == (48, 30, 160, 238, 10)


def test_aides_have_no_with_admin_column(build):
    con = build([pbj_row(rn=40, lpn=30, cna=150)])
    cols = {r[0] for r in con.execute("DESCRIBE pbj_daily").fetchall()}
    assert "aide_with_admin_hours" not in cols
    assert not {"rn_hours", "lpn_hours", "aide_hours", "nurse_hours", "hands_on_hours",
                "admin_hours"} & cols


def test_hands_on_and_admin_hours_are_tracked_separately(build):
    con = build([pbj_row(rn=40, lpn=30, cna=150, Hrs_RNDON=8, Hrs_RNDON_emp=8,
                         Hrs_RNadmin=6, Hrs_RNadmin_ctr=6, Hrs_LPNadmin=4, Hrs_LPNadmin_emp=4,
                         Hrs_NAtrn=5, Hrs_NAtrn_emp=5, Hrs_MedAide=10, Hrs_MedAide_ctr=10)])
    got = one(con, """SELECT nurse_with_admin_hours, nurse_hands_on_hours, nurse_admin_hours,
                             rn_hands_on_hours, lpn_hands_on_hours, aide_hands_on_hours,
                             nurse_hands_on_hours_ctr, nurse_with_admin_hours_ctr
                      FROM pbj_daily""")
    # total 253 = hands-on 235 (RN 40 + LPN 30 + aides 165) + admin 18 (8 + 6 + 4)
    assert got == (253, 235, 18, 40, 30, 165, 10, 16)


def test_extreme_values_are_flagged_not_deleted(build):
    rows = [
        pbj_row(date="20260401"),                                   # normal: 220 h / 50 = 4.4
        pbj_row(date="20260402", census="10", cna=200),             # 270 / 10 = 27 HPRD
        pbj_row(date="20260403", rn=5, lpn=5, cna=20),              # 30 / 50 = 0.6 HPRD
        pbj_row(date="20260404", census="0"),
        pbj_row(date="20260405", rn=0, lpn=0, cna=0),
        pbj_row(date="20260406", Hrs_RN="40", Hrs_RN_emp="10"),     # 40 != 10 + 0
        pbj_row(date="20260407", Hrs_LPN="-3", Hrs_LPN_emp="-3"),
        pbj_row(date="20260408", MDScensus="abc"),
    ]
    con = build(rows)
    assert one(con, "SELECT count(*) FROM pbj_daily") == (8,)
    got = dict(con.execute("SELECT strftime(work_date, '%d'), flag_reasons FROM pbj_daily").fetchall())
    assert got["01"] == []
    assert "hprd_high" in got["02"] and "aide_hprd_high" in got["02"]
    assert got["03"] == ["hprd_low"]
    assert got["04"] == ["census_zero"]
    assert got["05"] == ["no_nurse_hours"]
    assert got["06"] == ["parts_mismatch"]
    assert "negative_hours" in got["07"]
    assert "bad_value" in got["08"] and "census_zero" in got["08"]
    assert one(con, "SELECT count(*) FROM pbj_daily WHERE flag_any") == (7,)


def test_quarter_summary_counts_missing_and_duplicate_days(build):
    full = [pbj_row(provnum="055001", date=f"2026{m:02d}{d:02d}")
            for m, days in ((4, 30), (5, 31), (6, 30)) for d in range(1, days + 1)]
    gappy = [pbj_row(provnum="055002", date=f"202604{d:02d}") for d in range(1, 11)]
    dup = [pbj_row(provnum="055001", date="20260401")]
    con = build(full + gappy + dup, provider_ccns=("055001", "055002"))
    (s,) = checks.quarter_summary(con)
    assert s["nursing_homes"] == 2
    assert s["rows"] == 91 + 10 + 1
    assert str(s["first_date"]) == "2026-04-01" and str(s["last_date"]) == "2026-06-30"
    assert s["days_in_quarter"] == 91
    assert (s["nh_missing_days"], s["missing_nh_days"]) == (1, 81)
    assert (s["nh_with_duplicates"], s["duplicate_rows"]) == (1, 1)
    assert s["rows_outside_quarter"] == 0 and s["rows_wrong_file"] == 0


def test_rows_in_wrong_file_or_quarter_are_reported(build):
    con = build([pbj_row(date="20260401"), pbj_row(date="20260315", qtr="2026Q2")])
    (s,) = checks.quarter_summary(con)
    assert s["rows_outside_quarter"] == 1


def test_identifier_checks(build):
    con = build([pbj_row(provnum="055001"), pbj_row(provnum="55002", date="20260402")])
    (ids,) = checks.identifier_checks(con)
    assert ids["provnum_not_6_chars"] == 1
    assert ids["pbj_nh_not_in_provider_info"] == 1
    assert ids["bad_county_code_rows"] == 0


def test_whole_quarter_gaps(build_quarters):
    con = build_quarters({
        "2026Q1": [pbj_row(provnum="055001", date="20260101", qtr="2026Q1"),
                   pbj_row(provnum="055002", date="20260101", qtr="2026Q1")],
        "2026Q2": [pbj_row(provnum="055002", date="20260401", qtr="2026Q2")],
        "2026Q3": [pbj_row(provnum="055001", date="20260701", qtr="2026Q3")],
    })
    got = {r["quarter"]: r["nh_absent_between_reports"] for r in checks.whole_quarter_gaps(con)}
    # 055001 skips Q2; 055002 just stops after Q2, which is not a gap.
    assert got == {"2026Q1": 0, "2026Q2": 1, "2026Q3": 0}


def test_checks_are_broken_down_by_state(build):
    rows = [pbj_row(), pbj_row(provnum="295001", state="NV"), pbj_row(provnum="295002", state="NV")]
    con = build(rows, provider_ccns=("055001", "295001"), states=("CA", "NV"))
    homes = {r["state"]: r["nursing_homes"] for r in checks.quarter_summary(con)}
    assert homes == {"CA": 1, "NV": 2}
    assert [r["state"] for r in checks.flag_summary(con)] == ["CA", "NV"]
    ids = {r["state"]: r["pbj_nh_not_in_provider_info"] for r in checks.identifier_checks(con)}
    assert ids == {"CA": 0, "NV": 1}
    shares = [r for r in checks.nurse_hour_shares(con) if r["state"] == "NV"]
    assert round(sum(r["pct_of_nurse_hours"] for r in shares)) == 100
