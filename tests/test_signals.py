from datetime import date, timedelta

import pytest

from conftest import pbj_row
from nhindex.signals import VARIANTS, Variant, build_signals

Q2_2026 = (date(2026, 4, 1), 91)
Q2_2025 = (date(2025, 4, 1), 91)


def home_rows(provnum, start_days=Q2_2026, qtr="2026Q2", county_fips="37", census=50,
              weekday_rn=100.0, weekend_rn=None, overrides=None):
    """One home's daily rows for a quarter. All hours go to Hrs_RN for simplicity
    (lpn and cna set to 0). `overrides` maps day index -> pbj_row keyword overrides."""
    start, n = start_days
    rows = []
    for i in range(n):
        d = start + timedelta(days=i)
        rn = weekend_rn if (weekend_rn is not None and d.weekday() >= 5) else weekday_rn
        kw = dict(provnum=provnum, date=d.strftime("%Y%m%d"), qtr=qtr, census=str(census),
                  county_fips=county_fips, rn=rn, lpn=0.0, cna=0.0)
        kw.update((overrides or {}).get(i, {}))
        rows.append(pbj_row(**kw))
    return rows


def run(build_quarters, by_quarter, variants=(VARIANTS[0],)):
    con = build_quarters(by_quarter)
    build_signals(con, ("CA",), variants)
    return con


def county(con, quarter="2026Q2", variant="main", fips="06037"):
    cur = con.execute("SELECT * FROM signals WHERE level = 'county' AND variant = ? "
                      "AND quarter = ? AND geo_id = ?", [variant, quarter, fips])
    cols = [c[0] for c in cur.description]
    return dict(zip(cols, cur.fetchone()))


def test_weekend_drop_adds_up_hours_before_dividing(build_quarters):
    # Home A: 50 residents, 100 h weekdays, 80 h weekends. Home B: 10 residents, 20 h flat.
    rows = home_rows("055001", weekend_rn=80.0) + home_rows("055002", census=10, weekday_rn=20.0) \
        + home_rows("055003", census=10, weekday_rn=20.0)
    c = county(run(build_quarters, {"2026Q2": rows}))
    # weekdays: (100 + 20 + 20) / 70 = 2.0 ; weekends: (80 + 20 + 20) / 70
    assert c["weekday_hprd"] == pytest.approx(2.0)
    assert c["weekend_hprd"] == pytest.approx(120 / 70)
    assert c["weekend_drop"] == pytest.approx(1 - (120 / 70) / 2.0)
    assert c["nursing_homes"] == 3 and c["shown"]


def test_unreported_days_are_left_out(build_quarters):
    zero = {"rn": 0.0, "Hrs_RN_emp": 0.0}
    rows = home_rows("055001", overrides={0: zero}) + home_rows("055002") + home_rows("055003")
    con = run(build_quarters, {"2026Q2": rows})
    c = county(con)
    assert c["hands_on_hprd"] == pytest.approx(2.0)  # the zero day did not pull it down
    hq = con.execute("SELECT counted_days FROM home_quarter_signals "
                     "WHERE provnum = '055001'").fetchone()
    assert hq == (90,)


def test_home_quarter_missing_over_10_percent_is_left_out(build_quarters):
    zero = {"rn": 0.0, "Hrs_RN_emp": 0.0}
    gaps = {i: zero for i in range(10)}  # 10 of 91 days = 11% missing
    rows = home_rows("055001", weekday_rn=500.0, overrides=gaps) + home_rows("055002") \
        + home_rows("055003") + home_rows("055004")
    c = county(run(build_quarters, {"2026Q2": rows}))
    assert c["nursing_homes_reporting"] == 4 and c["nursing_homes_left_out"] == 1 and c["nursing_homes"] == 3
    assert c["hands_on_hprd"] == pytest.approx(2.0)  # the 500-hour home is not in it


def test_bad_day_is_below_80_percent_of_the_homes_quarter_average(build_quarters):
    low = {"rn": 70.0, "Hrs_RN_emp": 70.0}    # 1.4 HPRD vs average about 2.0: bad
    edge = {"rn": 85.0, "Hrs_RN_emp": 85.0}   # 1.7 HPRD: not bad
    rows = home_rows("055001", overrides={3: low, 4: edge}) + home_rows("055002") \
        + home_rows("055003")
    c = county(run(build_quarters, {"2026Q2": rows}))
    assert c["bad_day_share"] == pytest.approx(1 / (3 * 91))


def test_partial_days_are_tagged_and_can_be_dropped(build_quarters):
    zero = {"rn": 0.0, "Hrs_RN_emp": 0.0}
    part = {"rn": 30.0, "Hrs_RN_emp": 30.0}  # 0.6 HPRD, under half the average
    rows = home_rows("055001", overrides={5: zero, 6: part, 40: part}) \
        + home_rows("055002") + home_rows("055003")
    con = run(build_quarters, {"2026Q2": rows}, VARIANTS[:2])
    tagged = con.execute("SELECT count(*) FILTER (WHERE partial), "
                         "count(*) FILTER (WHERE partial AND next_to_unreported) "
                         "FROM signal_days").fetchone()
    assert tagged == (2, 1)
    assert county(con)["bad_day_share"] == pytest.approx(2 / (3 * 91 - 1))
    assert county(con, variant="without_partial_days")["bad_day_share"] == 0


def test_hprd_trend_uses_only_nursing_homes_present_in_both_years(build_quarters):
    last_year = home_rows("055001", Q2_2025, "2025Q2") + home_rows("055002", Q2_2025, "2025Q2")
    this_year = (home_rows("055001", weekday_rn=110.0) + home_rows("055002", weekday_rn=110.0)
                 + home_rows("055003", weekday_rn=500.0))  # new home, not in the trend
    c = county(run(build_quarters, {"2025Q2": last_year, "2026Q2": this_year}))
    assert c["hprd_trend_nursing_homes"] == 2
    assert c["hprd_trend"] == pytest.approx(0.10)


def test_small_counties_are_hidden_but_still_count_in_the_state(build_quarters):
    rows = home_rows("055001") + home_rows("055002", county_fips="1")
    con = run(build_quarters, {"2026Q2": rows})
    assert not county(con)["shown"]
    state = con.execute("SELECT nursing_homes, shown FROM signals WHERE level = 'state'").fetchone()
    assert state == (2, True)


def test_small_homes_can_be_left_out_of_bad_days_only(build_quarters):
    low = {"rn": 10.0, "Hrs_RN_emp": 10.0, "census": "10"}
    rows = home_rows("055001", census=10, weekday_rn=20.0, overrides={3: low}) \
        + home_rows("055002") + home_rows("055003")
    v = Variant("bad_days_20plus_residents", min_residents_bad_days=20)
    con = run(build_quarters, {"2026Q2": rows}, (VARIANTS[0], v))
    assert county(con)["bad_day_share"] > 0
    small = county(con, variant=v.name)
    assert small["bad_day_share"] == 0 and small["bad_day_nursing_homes"] == 2 and small["nursing_homes"] == 3


def test_incomplete_quarter_is_marked(build_quarters):
    rows = home_rows("055001", (date(2025, 10, 1), 92), "2025Q4")
    con = run(build_quarters, {"2025Q4": rows})
    assert con.execute("SELECT bool_and(incomplete_quarter) FROM signals").fetchone() == (True,)


def test_rural_and_urban_groups_use_usda_codes(build_quarters):
    rows = (home_rows("055001", county_fips="37") + home_rows("055002", county_fips="37")
            + home_rows("055003", county_fips="105", weekday_rn=80.0))
    con = build_quarters({"2026Q2": rows})
    con.execute("""CREATE TABLE county_rucc AS SELECT * FROM (VALUES
        ('06037', 1, false), ('06105', 8, true)) t(county_fips5, rucc_2023, rural)""")
    build_signals(con, ("CA",), (VARIANTS[0],))
    got = dict(con.execute("SELECT geo_id, nursing_homes FROM signals WHERE level = 'rural_urban'")
               .fetchall())
    assert got == {"urban": 2, "rural": 1}
    hprd = dict(con.execute("SELECT geo_id, hands_on_hprd FROM signals "
                            "WHERE level = 'rural_urban'").fetchall())
    assert hprd["rural"] == pytest.approx(80 / 50)


def test_weekend_drop_is_also_given_for_all_nurse_staff(build_quarters):
    # 8 admin hours on weekdays only: the all-staff drop is bigger than hands-on.
    rows = []
    for p in ("055001", "055002", "055003"):
        for r in home_rows(p, weekend_rn=80.0):
            if date(int(r["WorkDate"][:4]), int(r["WorkDate"][4:6]),
                    int(r["WorkDate"][6:])).weekday() < 5:
                r["Hrs_RNDON"] = r["Hrs_RNDON_emp"] = "8.0"
            rows.append(r)
    c = county(run(build_quarters, {"2026Q2": rows}))
    assert c["weekend_drop"] == pytest.approx(0.20)
    assert c["weekend_drop_all_staff"] == pytest.approx(1 - 80 / 108)


def test_left_out_reason_is_recorded(build_quarters):
    no_res = {"census": "0"}
    zero = {"rn": 0.0, "Hrs_RN_emp": 0.0}
    rows = (home_rows("055001", overrides={i: no_res for i in range(20)})
            + home_rows("055002", overrides={i: zero for i in range(20)})
            + home_rows("055003"))
    con = run(build_quarters, {"2026Q2": rows})
    got = dict(con.execute("SELECT provnum, left_out_reason FROM home_quarter_signals").fetchall())
    assert got == {"055001": "days with no residents", "055002": "unreported days",
                   "055003": None}


def test_works_beside_an_attached_database_that_has_signals(build_quarters, tmp_path):
    """`nhindex signals --no-save` works in memory with the saved database attached
    read-only. Tables in that database must not be mistaken for the in-memory ones."""
    import duckdb
    saved = tmp_path / "saved.duckdb"
    with duckdb.connect(str(saved)) as s:
        s.execute("CREATE TABLE signals AS SELECT 1 AS x")
        s.execute("CREATE TABLE home_quarter_signals AS SELECT 1 AS x")
        s.execute("CREATE TABLE county_rucc AS SELECT '06037' AS county_fips5, 1 AS rucc_2023, false AS rural")
    con = build_quarters({"2026Q2": home_rows("055001") + home_rows("055002") + home_rows("055003")})
    con.execute(f"ATTACH '{saved.as_posix()}' AS src (READ_ONLY)")
    build_signals(con, ("CA",), (VARIANTS[0],))
    assert county(con)["nursing_homes"] == 3
    assert con.execute("SELECT count(*) FROM home_quarter_signals").fetchone() == (3,)
    # no county_rucc in memory, so no rural/urban rows (the attached one is not used)
    assert con.execute("SELECT count(*) FROM signals WHERE level = 'rural_urban'").fetchone() == (0,)
    assert con.execute("SELECT count(*) FROM src.signals").fetchone() == (1,)  # saved one untouched
