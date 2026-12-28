"""Project settings: which states and how many quarters.

Settings live in nhindex.toml at the project root. Command-line options
(--states, --quarters) override the file for one run.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

SETTINGS_FILE = "nhindex.toml"

# 2-letter postal code -> 2-digit state FIPS code. Covers every state and
# territory that appears in CMS nursing home data.
STATE_FIPS = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08",
    "CT": "09", "DE": "10", "DC": "11", "FL": "12", "GA": "13", "HI": "15",
    "ID": "16", "IL": "17", "IN": "18", "IA": "19", "KS": "20", "KY": "21",
    "LA": "22", "ME": "23", "MD": "24", "MA": "25", "MI": "26", "MN": "27",
    "MS": "28", "MO": "29", "MT": "30", "NE": "31", "NV": "32", "NH": "33",
    "NJ": "34", "NM": "35", "NY": "36", "NC": "37", "ND": "38", "OH": "39",
    "OK": "40", "OR": "41", "PA": "42", "RI": "44", "SC": "45", "SD": "46",
    "TN": "47", "TX": "48", "UT": "49", "VT": "50", "VA": "51", "WA": "53",
    "WV": "54", "WI": "55", "WY": "56", "PR": "72", "GU": "66", "VI": "78",
}


@dataclass(frozen=True)
class Settings:
    states: tuple[str, ...]
    quarters: int = 8


def parse_states(value: str | list[str] | tuple[str, ...]) -> tuple[str, ...]:
    """'CA', 'CA,NV', ['ca', 'nv'] or 'ALL' -> sorted tuple of valid codes."""
    items = value.split(",") if isinstance(value, str) else list(value)
    codes = {s.strip().upper() for s in items if s and s.strip()}
    if codes == {"ALL"}:
        return tuple(sorted(STATE_FIPS))
    unknown = codes - set(STATE_FIPS)
    if unknown or not codes:
        raise ValueError(
            f"Unknown state code(s): {sorted(unknown) or 'none given'}. "
            "Use 2-letter codes such as CA, or ALL."
        )
    return tuple(sorted(codes))


def load_settings(
    path: Path | str = SETTINGS_FILE,
    states: str | None = None,
    quarters: int | None = None,
) -> Settings:
    """Read nhindex.toml, then apply any command-line overrides."""
    path = Path(path)
    data = tomllib.loads(path.read_text()) if path.exists() else {}
    raw_states = states if states is not None else data.get("states")
    if raw_states is None:
        raise ValueError(f"No states set: add `states = [\"CA\"]` to {path} or pass --states")
    n = quarters if quarters is not None else data.get("quarters", 8)
    if not isinstance(n, int) or n < 1:
        raise ValueError(f"quarters must be a whole number of at least 1, got {n!r}")
    return Settings(states=parse_states(raw_states), quarters=n)


def sql_list(states: tuple[str, ...]) -> str:
    """('CA', 'NV') -> "'CA', 'NV'". Codes are validated, so this is safe."""
    for s in states:
        if s not in STATE_FIPS:
            raise ValueError(f"Unknown state code: {s!r}")
    return ", ".join(f"'{s}'" for s in states)
