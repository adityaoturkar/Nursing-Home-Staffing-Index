import pytest

from nhindex import db
from nhindex.cli import main
from nhindex.settings import STATE_FIPS, load_settings, parse_states, sql_list


def test_parse_states():
    assert parse_states("CA") == ("CA",)
    assert parse_states(" nv, ca ,CA") == ("CA", "NV")
    assert parse_states(["ca", "TX"]) == ("CA", "TX")
    assert parse_states("ALL") == tuple(sorted(STATE_FIPS))
    assert parse_states(["all"]) == tuple(sorted(STATE_FIPS))


@pytest.mark.parametrize("bad", ["XX", "CA,ZZ", "", [], "California"])
def test_rejects_unknown_states(bad):
    with pytest.raises(ValueError):
        parse_states(bad)


def test_sql_list_only_takes_valid_codes():
    assert sql_list(("CA", "NV")) == "'CA', 'NV'"
    with pytest.raises(ValueError):
        sql_list(("CA'); DROP TABLE x; --",))


def test_settings_file_and_overrides(tmp_path):
    f = tmp_path / "nhindex.toml"
    f.write_text('states = ["CA"]\nquarters = 8\n')
    assert load_settings(f).states == ("CA",)
    assert load_settings(f).quarters == 8
    s = load_settings(f, states="CA,NV", quarters=4)
    assert (s.states, s.quarters) == (("CA", "NV"), 4)


def test_settings_need_states(tmp_path):
    with pytest.raises(ValueError, match="No states set"):
        load_settings(tmp_path / "missing.toml")
    f = tmp_path / "nhindex.toml"
    f.write_text('states = ["CA"]\nquarters = 0\n')
    with pytest.raises(ValueError, match="quarters"):
        load_settings(f)


def test_project_settings_start_with_california_only():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    assert load_settings(root / "nhindex.toml").states == ("CA",)


def test_cli_rejects_bad_state(capsys):
    with pytest.raises(SystemExit):
        main(["--states", "XX", "report"])
    assert "Unknown state" in capsys.readouterr().err


def touch(raw, *names):
    for n in names:
        (raw / n).write_text("")


def test_select_pbj_files_picks_configured_states_and_latest_quarters(tmp_path):
    touch(tmp_path, *[f"pbj_nurse_{s}_{q}.csv" for s in ("CA", "NV")
                      for q in ("2025Q4", "2026Q1", "2026Q2")])
    got = [p.name for p in db.select_pbj_files(tmp_path, ("CA",), 2)]
    assert got == ["pbj_nurse_CA_2026Q1.csv", "pbj_nurse_CA_2026Q2.csv"]
    assert len(db.select_pbj_files(tmp_path, ("CA", "NV"), 3)) == 6


def test_select_pbj_files_requires_every_state_quarter(tmp_path):
    touch(tmp_path, "pbj_nurse_CA_2026Q1.csv", "pbj_nurse_CA_2026Q2.csv", "pbj_nurse_NV_2026Q2.csv")
    with pytest.raises(FileNotFoundError, match="NV 2026Q1"):
        db.select_pbj_files(tmp_path, ("CA", "NV"), 2)
    with pytest.raises(FileNotFoundError, match="need 3"):
        db.select_pbj_files(tmp_path, ("CA",), 3)
    with pytest.raises(FileNotFoundError, match="TX"):
        db.select_pbj_files(tmp_path, ("TX",), 2)
