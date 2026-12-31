"""Build the Nursing Home Staffing Index website (static HTML) from the database.

    uv run python scripts/build_site.py            # -> site/ (local only, nothing published)

Reads the saved `signals` and `home_quarter_signals` tables, so run `nhindex signals`
first. Writes:

    site/index.html             home: headline, rural vs urban, chart, county search
    site/county/<name>.html     one page per county with nursing homes (NHs)
    site/method.html            sources, rules, tests, known limits, reporting an error
    site/data.html              downloads, how to cite, contact
    site/downloads/*.csv        the published figures
    site/assets/style.css

Visits and downloads are counted with GoatCounter, which sets no cookies. The counter
loads only when the page is served from SITE_HOST, so opening the site from this folder
or from a local server counts nothing. Apart from the counter, the site loads no outside
fonts or scripts.
"""

from __future__ import annotations

import csv
import html
import re
import statistics
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from rural_agency_check import by, drop_top, load, share  # noqa: E402

from nhindex.signals import INCOMPLETE_QUARTERS, MIN_HOMES_SHOWN  # noqa: E402
from nhindex.signals_report import leave_one_out, ranks, spearman  # noqa: E402

SITE = ROOT / "site"
STATE, STATE_NAME = "CA", "California"
AUTHOR = "Aditya Oturkar"
VERSION_NOTE = "Version 1"
RELEASE_YEAR = 2026  # year of version 1, used in the citation and credit line
ANALYTICS_URL = "https://nursing-home-index.goatcounter.com/count"
SITE_HOST = "adityaoturkar.github.io"  # count visits only on the published site
SITE_URL = "https://adityaoturkar.github.io/Nursing-Home-Staffing-Index/"
DOI = "10.5281/zenodo.25776429"
CONTACT_EMAIL = "OturkarAditya@Gmail.com"
ERROR_URL = "https://github.com/adityaoturkar/Nursing-Home-Staffing-Index/issues"
DISCLOSURE = ("I join Clipboard Health, a healthcare staffing company, on January 11, 2027. "
              "I built this project independently, on my own time, using public data, and "
              "finished version 1 in December 2026. Clipboard Health did not fund, review or "
              "approve it.")
QUARTER_NAMES = {"Q1": "January–March", "Q2": "April–June", "Q3": "July–September",
                 "Q4": "October–December"}
BLUE, ORANGE = "#257de0", "#f47230"
ONE_NH_RULE = 0.25  # a ranked county gets a note if one NH's removal lowers its drop this much

e = html.escape


def qname(q):
    return f"{QUARTER_NAMES[q[4:]]} {q[:4]}"


def pct(v, d=1):
    return "–" if v is None else f"{100 * v:.{d}f}%"


def pct_m(v, d=1):
    """Percent with a true minus sign."""
    return pct(v, d).replace("-", "−")


def signed(v, d=1):
    return "–" if v is None else f"{100 * v:+.{d}f}%".replace("-", "−")


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def ordinal(n):
    n = int(round(n))
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


# --------------------------------------------------------------------------- data

def fetch(con, sql, params=()):
    cur = con.execute(sql, list(params))
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def validated_nhs(quarter):
    """NHs matched to LTCCC in the saved comparison file. Refuses to build if any differ."""
    path = ROOT / "data" / "validation" / f"ltccc-{STATE}-{quarter}.csv"
    if not path.exists():
        sys.exit(f"Missing {path.relative_to(ROOT)}. Create it first with:\n"
                 f"  uv run nhindex validate --quarter {quarter} --ltccc-file "
                 f"data/external/ltccc/PBJ-Nurse-Q{quarter[5]}-{quarter[:4]}.xlsx")
    with path.open() as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k, v in r.items():
            if k.startswith("diff_") and v not in ("", None) and abs(float(v)) > 1e-9:
                raise SystemExit(f"{path.name}: {r['provnum']} differs on {k}; rerun the check")
    return len(rows)


def gather(con):
    sig = fetch(con, """SELECT s.*, r.rural FROM signals s
                        LEFT JOIN county_rucc r ON s.level = 'county' AND r.county_fips5 = s.geo_id
                        WHERE s.variant = 'main' AND s.state = ? ORDER BY quarter""", [STATE])
    quarters = sorted({r["quarter"] for r in sig})
    latest = quarters[-1]
    d = {"quarters": quarters, "latest": latest}
    d["state"] = {r["quarter"]: r for r in sig if r["level"] == "state"}
    d["group"] = {(r["quarter"], r["geo_id"]): r for r in sig if r["level"] == "rural_urban"}
    d["county"] = {}
    for r in sig:
        if r["level"] == "county":
            d["county"].setdefault(r["geo_name"], {})[r["quarter"]] = r
    shown = {g: q[latest] for g, q in d["county"].items() if latest in q and q[latest]["shown"]}
    d["rank_wd"] = ranks({g: r["weekend_drop"] for g, r in shown.items()})
    d["rank_ag"] = ranks({g: r["agency_share"] for g, r in shown.items()})
    d["n_shown"] = len(shown)

    # Rural vs urban agency use and its checks (same code as the stress-test report).
    rows = load(con, STATE)
    rl, ul = by(rows, quarter=latest, rural=True), by(rows, quarter=latest, rural=False)
    d["ag"] = dict(
        rural=share(rl), urban=share(ul), n_r=len(rl), n_u=len(ul),
        any_r=sum(r["h_ctr"] > 0 for r in rl), any_u=sum(r["h_ctr"] > 0 for r in ul),
        minus5=drop_top(rl, 5),
        ratios5=[drop_top(by(rows, quarter=q, rural=True), 5)
                 / share(by(rows, quarter=q, rural=False)) for q in quarters],
        ratios=[share(by(rows, quarter=q, rural=True)) / share(by(rows, quarter=q, rural=False))
                for q in quarters],
        any_share_r=[sum(r["h_ctr"] > 0 for r in by(rows, quarter=q, rural=True))
                     / len(by(rows, quarter=q, rural=True)) for q in quarters],
        any_share_u=[sum(r["h_ctr"] > 0 for r in by(rows, quarter=q, rural=False))
                     / len(by(rows, quarter=q, rural=False)) for q in quarters],
    )

    # Weekend drop for rural NHs without the 5 with the highest drop.
    def wdrop(g):
        wd = sum(r["h_wd"] for r in g) / sum(r["c_wd"] for r in g)
        we = sum(r["h_we"] for r in g) / sum(r["c_we"] for r in g)
        return 1 - we / wd
    gaps = []
    for q in quarters:
        ru = sorted(by(rows, quarter=q, rural=True), key=lambda r: -wdrop([r]))
        gaps.append(wdrop(ru[5:]) - wdrop(by(rows, quarter=q, rural=False)))
    d["wd_gap5"] = gaps

    # Ranking stability: rank correlation of the county order, quarter to quarter.
    stab = {}
    for col, sign in (("weekend_drop", 1), ("agency_share", 1), ("bad_day_share", 1),
                      ("hprd_trend", -1)):
        vals = []
        for q0, q1 in zip(quarters, quarters[1:]):
            a = {g: sign * v[q0][col] for g, v in d["county"].items()
                 if q0 in v and v[q0]["shown"] and v[q0][col] is not None}
            b = {g: sign * v[q1][col] for g, v in d["county"].items()
                 if q1 in v and v[q1]["shown"] and v[q1][col] is not None}
            rho, _ = spearman(a, b)
            if rho is not None:
                vals.append(rho)
        stab[col] = (min(vals), max(vals))
    d["stab"] = stab

    top = sorted(shown, key=lambda g: -shown[g]["weekend_drop"])[:10]
    d["loo"] = {r["county"]: r for r in leave_one_out(con, STATE, latest, sorted(shown))}
    d["top10"] = top

    st = d["state"][latest]
    d["admin"] = con.execute("""
        SELECT sum(nurse_admin_hours) FILTER (WHERE dayofweek(work_date) NOT IN (0, 6))
                 / sum(census) FILTER (WHERE dayofweek(work_date) NOT IN (0, 6)),
               sum(nurse_admin_hours) FILTER (WHERE dayofweek(work_date) IN (0, 6))
                 / sum(census) FILTER (WHERE dayofweek(work_date) IN (0, 6))
        FROM pbj_daily WHERE state = ? AND quarter = ? AND census > 0""",
        [STATE, latest]).fetchone()
    d["admin_share"] = 1 - st["weekend_drop"] / st["weekend_drop_all_staff"]
    d["val"] = {q: validated_nhs(q) for q in ("2025Q2", "2026Q2")}
    # One-NH rule: if removing one NH lowers a ranked county's weekend drop by a quarter or
    # more, the county page says so.
    d["notes"], d["one_nh"] = {}, []
    for g, r in sorted(d["loo"].items(), key=lambda kv: -(kv[1]["drop"] - kv[1]["low"]) / kv[1]["drop"]):
        fall = (r["drop"] - r["low"]) / r["drop"]
        if fall >= ONE_NH_RULE:
            d["one_nh"].append((g, r, fall))
            d["notes"][g] = (
                f"{e(g)}'s weekend drop depends heavily on one nursing home. Without it, the "
                f"county's drop is {pct_m(r['low'])}"
                + (" (weekend hours slightly above weekday hours)" if r["low"] < 0 else "")
                + f", and the median NH's drop is {pct_m(r['median_nh'])}.")
    d["left_out_total"] = sum(d["state"][q]["nursing_homes_left_out"] for q in quarters)
    return d


# --------------------------------------------------------------------------- page parts

def analytics_tag():
    # GoatCounter: no cookies. Loaded only on the published site, never locally.
    return (f'<script>if (location.hostname === "{SITE_HOST}") {{'
            f'var s = document.createElement("script"); s.async = true;'
            f's.src = "https://gc.zgo.at/count.js"; s.dataset.goatcounter = "{ANALYTICS_URL}";'
            f'document.head.appendChild(s);}}</script>')


def page(title, body, depth=0, current=""):
    up = "../" * depth
    nav = "".join(
        f'<a href="{up}{href}"{" aria-current=page" if key == current else ""}>{label}</a>'
        for key, href, label in (("home", "index.html", "Overview"),
                                 ("method", "method.html", "Method"),
                                 ("data", "data.html", "Data and citation")))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} · Nursing Home Staffing Index</title>
<link rel="stylesheet" href="{up}assets/style.css">
{analytics_tag()}
</head>
<body>
<div class="banner">{e(VERSION_NOTE)}</div>
<header class="top"><div class="wrap">
  <a class="brand" href="{up}index.html">Nursing Home Staffing Index</a>
  <nav>{nav}</nav>
</div></header>
<main>
{body}
</main>
<footer><div class="wrap">
  <p>Nursing Home Staffing Index, {STATE_NAME}. Built by {AUTHOR} from public federal data.
  {e(VERSION_NOTE)}</p>
  <p><a href="{up}method.html#report-error">Report an error</a> ·
  <a href="{up}data.html#cite">How to cite</a> ·
  <a href="{up}data.html#license">License</a> ·
  <a href="{up}data.html#contact">Contact</a></p>
</div></footer>
</body>
</html>
"""


def hprd_chart(d):
    """Line chart: hands-on HPRD, rural vs urban, all quarters. Inline SVG."""
    qs = d["quarters"]
    series = [("Urban counties", BLUE, [d["group"][(q, "urban")]["hands_on_hprd"] for q in qs]),
              ("Rural counties", ORANGE, [d["group"][(q, "rural")]["hands_on_hprd"] for q in qs])]
    W, H, L, R, T, B = 380, 250, 34, 84, 18, 44
    lo, hi = 3.6, 4.2
    x = lambda i: L + i * (W - L - R) / (len(qs) - 1)
    y = lambda v: T + (hi - v) / (hi - lo) * (H - T - B)
    out = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-labelledby="hc-t hc-d" class="chart">',
           '<title id="hc-t">Hands-on nursing hours per resident day, rural and urban counties</title>',
           f'<desc id="hc-d">Over {len(qs)} quarters, urban counties stay between '
           f'{min(series[0][2]):.2f} and {max(series[0][2]):.2f} hours; rural counties between '
           f'{min(series[1][2]):.2f} and {max(series[1][2]):.2f}.</desc>']
    for q in INCOMPLETE_QUARTERS:
        if q in qs:
            i = qs.index(q)
            half = (W - L - R) / (len(qs) - 1) / 2
            out.append(f'<rect x="{x(i) - half:.1f}" y="{T}" width="{2 * half:.1f}" '
                       f'height="{H - T - B}" class="band"/>')
            out.append(f'<text x="{x(i):.1f}" y="{T - 4}" class="tick" text-anchor="middle">'
                       f'incomplete</text>')
    v = lo
    while v <= hi + 1e-9:
        out.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="grid"/>')
        out.append(f'<text x="{L - 8}" y="{y(v) + 4:.1f}" class="tick" text-anchor="end">{v:.1f}</text>')
        v += 0.2
    for i, q in enumerate(qs):
        lab = q[:4] + " " + q[4:] + ("*" if q in INCOMPLETE_QUARTERS else "")
        if (len(qs) - 1 - i) % 2 == 0:
            out.append(f'<text x="{x(i):.1f}" y="{H - B + 18}" class="tick" text-anchor="middle">'
                       f'{lab[2:]}</text>')
    ends = []
    for name, color, vals in series:
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vals))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.5" '
                   f'stroke-linejoin="round"/>')
        for i, v in enumerate(vals):
            out.append(f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="9" class="hit">'
                       f'<title>{name}, {qname(qs[i])}: {v:.2f} hours</title></circle>')
        ends.append((y(vals[-1]), name, color, vals[-1]))
    for yy, name, color, v in ends:
        out.append(f'<circle cx="{x(len(qs) - 1):.1f}" cy="{yy:.1f}" r="4.5" fill="{color}"/>')
        out.append(f'<text x="{x(len(qs) - 1) + 10:.1f}" y="{yy + 4:.1f}" class="end">'
                   f'{name.split()[0]}</text>')
        out.append(f'<text x="{x(len(qs) - 1) + 10:.1f}" y="{yy + 19:.1f}" class="endv">{v:.2f}</text>')
    out.append(f'<text x="0" y="{H - 4}" class="tick">Hours per resident day. '
               f'Axis starts at {lo:.1f}, not zero.</text>')
    out.append("</svg>")
    table = "".join(
        f"<tr><td>{qname(q)}{'*' if q in INCOMPLETE_QUARTERS else ''}</td>"
        f"<td class=n>{series[1][2][i]:.2f}</td><td class=n>{series[0][2][i]:.2f}</td></tr>"
        for i, q in enumerate(qs))
    return ("\n".join(out) +
            '<details><summary>Show the numbers</summary><table><thead><tr><th>Quarter</th>'
            '<th class=n>Rural</th><th class=n>Urban</th></tr></thead><tbody>'
            f"{table}</tbody></table></details>")


def county_list(d, up=""):
    items = []
    for g in sorted(d["county"]):
        r = d["county"][g].get(d["latest"])
        n = r["nursing_homes"] if r else 0
        items.append(f'<li><a href="{up}county/{slug(g)}.html">{e(g)}</a> '
                     f'<span>{n} NH{"s" if n != 1 else ""}</span></li>')
    return "\n".join(items)


# --------------------------------------------------------------------------- pages

def home(d):
    a, L = d["ag"], d["latest"]
    st = d["state"][L]
    gr, gu = d["group"][(L, "rural")], d["group"][(L, "urban")]
    body = f"""
<section class="hero"><div class="wrap">
  <p class="kicker">{STATE_NAME} · {qname(L)}</p>
  <h1>Rural nursing homes in {STATE_NAME} have had fewer hands-on nursing hours per resident than
  urban ones in every quarter since mid-2024, and more of them use agency staff.</h1>
  <h2 class="plabel">Hands-on nursing hours per resident per day</h2>
  <div class="pair">
    <div><b>{gr['hands_on_hprd']:.2f}</b><span>rural · {gr['nursing_homes']} NHs</span></div>
    <div><b>{gu['hands_on_hprd']:.2f}</b><span>urban · {gu['nursing_homes']:,} NHs</span></div>
  </div>
  <h2 class="plabel">Nursing homes using any agency staff</h2>
  <div class="pair">
    <div><b>{a['any_r'] / a['n_r']:.0%}</b><span>rural · {a['any_r']} of {a['n_r']} NHs</span></div>
    <div><b>{a['any_u'] / a['n_u']:.0%}</b><span>urban · {a['any_u']:,} of {a['n_u']:,} NHs</span></div>
  </div>
  <p class="caveat">This does not adjust for residents' care needs or show why.</p>
  <p class="note">I join Clipboard Health, a healthcare staffing company, in January 2027.
  This project is independent. <a href="method.html#disclosure">Read the disclosure</a></p>
  <p class="more"><a href="method.html#tests">How I tested this finding</a></p>
</div></section>

<section><div class="wrap">
  <h2>Rural NHs have fewer hands-on nursing hours per resident</h2>
  <p>Hands-on hours are hours worked by nurses and aides who care for residents directly,
  divided by resident days. Rural counties are below urban counties in every quarter.</p>
  {hprd_chart(d)}
  <p class="note">* {qname('2025Q4')} is incomplete: about 90 {STATE_NAME} NHs are missing
  from the federal file for that quarter.</p>
</div></section>

<section class="alt"><div class="wrap">
  <h2 id="counties">Find a county</h2>
  <p>Each county page shows four staffing signals next to the {STATE_NAME} figure. The state
  covers {st['nursing_homes']:,} NHs in {qname(L)}.</p>
  <label for="q" class="sr">County name</label>
  <input id="q" type="search" placeholder="Type a county name" autocomplete="off">
  <ul class="counties" id="list">
{county_list(d)}
  </ul>
  <p id="none" class="note" hidden>No county with nursing homes matches that name.</p>
</div></section>

<section><div class="wrap">
  <p>I checked my calculations against the Long Term Care Community Coalition's published
  figures. They matched for every {STATE_NAME} nursing home in {qname('2025Q2')} and
  {qname('2026Q2')}. <a href="validation.html">See the check</a></p>
</div></section>
<script>
const q = document.getElementById('q'), items = [...document.querySelectorAll('#list li')];
q.addEventListener('input', () => {{
  const t = q.value.trim().toLowerCase(); let n = 0;
  for (const li of items) {{ const m = li.textContent.toLowerCase().includes(t); li.hidden = !m; n += m; }}
  document.getElementById('none').hidden = n > 0;
}});
</script>
"""
    return page("California", body, 0, "home")


SIGNALS = [
    ("weekend_drop", "Weekend drop", True,
     "How far hands-on nursing hours per resident fall on Saturdays and Sundays, compared with weekdays."),
    ("agency_share", "Agency use", True,
     "The share of hands-on nursing hours worked by contract (agency) staff."),
    ("bad_day_share", "Bad days", False,
     "The share of days when an NH's hands-on hours per resident fell more than 20% below its own average for the quarter."),
    ("hprd_trend", "HPRD trend", False,
     "The change in hands-on hours per resident day (HPRD) since the same quarter a year earlier, for NHs in both quarters."),
]


def county_page(d, g):
    L = d["latest"]
    hist = d["county"][g]
    r = hist.get(L)
    st = d["state"][L]
    rural = r["rural"] if r else None
    grp_key = "rural" if rural else "urban"
    grp = d["group"][(L, grp_key)]
    shown = bool(r and r["shown"])
    src = r if shown else grp
    n_c = r["nursing_homes"] if r else 0
    left = r["nursing_homes_left_out"] if r else 0
    if shown:
        intro = (f"<p>{n_c} NHs in {e(g)} County are included in {qname(L)}"
                 + (f" ({left} left out for missing more than 10% of days)." if left else ".")
                 + f" {e(g)} is a{'' if rural else 'n'} {grp_key} county.</p>")
        col_head = f"{e(g)} County"
    else:
        intro = (f'<div class="callout"><p><b>{e(g)} County has {n_c} included NH'
                 f'{"s" if n_c != 1 else ""} in {qname(L)}, fewer than {MIN_HOMES_SHOWN}.</b> '
                 f"With so few NHs, one NH's figures would be the county's figures, so I don't "
                 f"show it alone. Below are the figures for all {grp_key} counties together "
                 f"({grp['nursing_homes']:,} NHs), which include {e(g)}'s NH{'s' if n_c != 1 else ''}.</p></div>")
        col_head = f"All {grp_key} counties"
    cards = []
    for col, label, ranked, desc in SIGNALS:
        val = signed(src[col]) if col == "hprd_trend" else pct(src[col], 2 if col == "bad_day_share" else 1)
        stv = signed(st[col]) if col == "hprd_trend" else pct(st[col], 2 if col == "bad_day_share" else 1)
        if ranked and shown:
            rk = (d["rank_wd"] if col == "weekend_drop" else d["rank_ag"]).get(g)
            rank = (f'<p class="rank">Rank <b>{ordinal(rk)}</b> of {d["n_shown"]} counties '
                    f'(1st = {"largest drop" if col == "weekend_drop" else "most agency use"})</p>')
        elif ranked:
            rank = '<p class="rank">Not ranked: too few NHs.</p>'
        else:
            rank = '<p class="rank">Supporting signal: shown without a rank.</p>'
        n_note = ""
        if col == "weekend_drop" and shown and g in d["notes"]:
            n_note = f'<p class="flag">{d["notes"][g]}</p>'
        if col == "hprd_trend" and src.get("hprd_trend_nursing_homes") is not None:
            n_note = f'<p class="rank">{src["hprd_trend_nursing_homes"]} NHs in both years.</p>'
        cards.append(f"""<div class="card">
  <h3>{label}</h3>
  <p class="desc">{desc}</p>
  <div class="vals"><div><b>{val}</b><span>{col_head}</span></div>
  <div><b>{stv}</b><span>{STATE_NAME}</span></div></div>
  {rank}{n_note}
</div>""")
    rows = []
    for q in d["quarters"]:
        h = hist.get(q)
        if not h or not h["shown"]:
            rows.append(f"<tr><td>{qname(q)}</td><td class=n>{h['nursing_homes'] if h else 0}</td>"
                        f"<td colspan=3>Too few NHs to show</td></tr>")
            continue
        rows.append(f"<tr><td>{qname(q)}{'*' if q in INCOMPLETE_QUARTERS else ''}</td>"
                    f"<td class=n>{h['nursing_homes']}</td><td class=n>{pct(h['weekend_drop'])}</td>"
                    f"<td class=n>{pct(h['agency_share'])}</td><td class=n>{h['hands_on_hprd']:.2f}</td></tr>")
    body = f"""
<section class="hero small"><div class="wrap">
  <p class="kicker"><a href="../index.html#counties">All counties</a> · {qname(L)}</p>
  <h1>{e(g)} County</h1>
  {intro}
</div></section>
<section><div class="wrap">
  <div class="cards">
  {''.join(cards)}
  </div>
  <p class="note">Weekend drop counts hands-on staff only. Counting all nurse staff, including
  the director of nursing and admin nurses, gives a larger drop: see
  <a href="../method.html#weekend">why my weekend drop is lower than on other sites</a>.</p>
  <details><summary>{len(d['quarters'])} quarters for {e(g)} County</summary>
  <table><thead><tr><th>Quarter</th><th class=n>NHs</th><th class=n>Weekend drop</th>
  <th class=n>Agency use</th><th class=n>Hands-on HPRD</th></tr></thead>
  <tbody>{''.join(rows)}</tbody></table>
  <p class="note">* Incomplete quarter: about 90 {STATE_NAME} NHs are missing from the federal file.</p>
  </details>
</div></section>
"""
    return page(f"{g} County", body, 1)


def method(d):
    L = d["latest"]
    st = d["state"][L]
    a = d["ag"]
    s = d["stab"]
    lo5, hi5 = min(a["ratios5"]), max(a["ratios5"])
    gap_lo, gap_hi = min(d["wd_gap5"]), max(d["wd_gap5"])
    below = sum(g < 0 for g in d["wd_gap5"])
    sf, nv = d["loo"].get("San Francisco"), d["loo"].get("Nevada")
    loo_lines = []
    if sf:
        loo_lines.append(f"<li><b>San Francisco</b> ({sf['nursing_homes']} NHs): {pct(sf['drop'])}. "
                         f"Without one large NH it falls to {pct(sf['low'])}, and its median NH's "
                         f"drop is {pct(sf['median_nh'])}. Its place in the top 10 depends on that one NH.</li>")
    if nv:
        loo_lines.append(f"<li><b>Nevada County</b> ({nv['nursing_homes']} NHs), 1st: between "
                         f"{pct(nv['low'])} and {pct(nv['high'])} depending on which NH is removed.</li>")
    first, last = d["quarters"][0], d["quarters"][-1]
    body = f"""
<section class="hero small"><div class="wrap">
  <h1>Method</h1>
  <p class="lede">How I built the index, the rules I used, the tests I ran (including the
  ones that weakened a finding), and what the index cannot tell you.</p>
  <p class="caveat">This is version 1. I checked the calculations against LTCCC's published
  figures. The method has not yet had an outside expert review, and
  <a href="data.html#contact">I welcome one</a>.</p>
  <nav class="toc"><a href="#sources">Sources</a><a href="#signals">The four signals</a>
  <a href="#rules">Rules</a><a href="#validation">Validation</a><a href="#weekend">Weekend drop</a><a href="#tests">Tests</a>
  <a href="#limits">Known limits</a><a href="#report-error">Report an error</a>
  <a href="#about">About</a></nav>
</div></section>

<section id="sources"><div class="wrap">
  <h2>Sources</h2>
  <ul>
    <li><b>CMS Payroll Based Journal (PBJ) Daily Nurse Staffing</b>, from data.cms.gov: the hours
    each NH's nursing staff were paid to work, every day, split into employees and contract
    (agency) staff. NHs must report it each quarter. I use {len(d['quarters'])} quarters,
    {qname(first)} to {qname(last)}.</li>
    <li><b>CMS Provider Information</b>: each NH's name, county and ownership.</li>
    <li><b>USDA Rural-Urban Continuum Codes 2023</b>: rural counties are codes 4–9 (nonmetro),
    urban counties codes 1–3 (metro).</li>
  </ul>
  <p>The index covers counties. It does not rate individual NHs or say whether any NH broke
  a rule.</p>
</div></section>

<section id="signals" class="alt"><div class="wrap">
  <h2>The four signals</h2>
  <table><thead><tr><th>Signal</th><th>What it measures</th><th>Ranked?</th></tr></thead><tbody>
  {''.join(f"<tr><td><b>{lab}</b></td><td>{desc}</td><td>{'Yes' if rk else 'No, supporting signal'}</td></tr>" for _, lab, rk, desc in SIGNALS)}
  </tbody></table>
  <p>Bad days and HPRD trend are not ranked because the county order changes too much from
  quarter to quarter (see <a href="#tests">tests</a>).</p>
</div></section>

<section id="rules"><div class="wrap">
  <h2>Rules</h2>
  <ul>
    <li><b>Hands-on hours:</b> registered nurses, licensed practical nurses, certified nurse aides,
    aides in training and medication aides. The director of nursing and nurses with admin duties
    are left out.</li>
    <li><b>Ratios of totals:</b> every rate divides all hours by all resident days. I never average
    the averages, so a 20-bed NH does not count as much as a 200-bed NH.</li>
    <li><b>Unreported days:</b> a day with residents but no nurse hours is treated as not reported
    and left out.</li>
    <li><b>Left out:</b> an NH-quarter missing more than 10% of its days is left out of all four
    signals. Over {len(d['quarters'])} quarters, {d['left_out_total']} NH-quarters were left out.
    Each county page and the downloads show how many.</li>
    <li><b>Small counties:</b> a county with fewer than {MIN_HOMES_SHOWN} included NHs is not shown
    alone; its page shows the rural or urban group instead. Its NHs still count in the state and
    rural or urban figures.</li>
    <li><b>Bad days:</b> a day more than 20% below the NH's own average over all its counted days
    in the quarter.</li>
    <li><b>HPRD trend:</b> the same quarter a year earlier, only NHs included in both quarters.</li>
    <li><b>Incomplete quarter:</b> about 90 {STATE_NAME} NHs are missing from the federal file for
    {qname('2025Q4')}. It is marked wherever it appears.</li>
  </ul>
</div></section>

<section id="validation"><div class="wrap">
  <h2>Checked against published figures</h2>
  <p>The Long Term Care Community Coalition (LTCCC), a nonprofit, publishes staffing figures for
  every NH from the same federal data. I matched every {STATE_NAME} NH to its files on the CMS
  facility ID. In {qname('2025Q2')} ({d['val']['2025Q2']:,} NHs) and {qname('2026Q2')}
  ({d['val']['2026Q2']:,} NHs), every NH matched on every measure: residents, total nurse hours,
  RN hours, hands-on hours and agency share. I did not adjust any of my numbers to make them match.</p>
  <p>This shows my calculations match LTCCC's. It does not show that nursing homes reported
  correct hours to CMS. LTCCC did not review or endorse this project.</p>
  <p><a href="validation.html">See the full check</a></p>
</div></section>

<section id="weekend" class="alt"><div class="wrap">
  <h2>Why my weekend drop is lower than on other sites</h2>
  <p>I count <b>hands-on staff only</b>. In {qname(L)}, {STATE_NAME}'s weekend drop is
  <b>{pct(st['weekend_drop'])}</b> with hands-on staff, and <b>{pct(st['weekend_drop_all_staff'])}</b>
  if you count all nurse staff, as some other sites do. The difference is the director of nursing
  and admin nurses: their hours per resident day are {d['admin'][0]:.3f} on weekdays and
  {d['admin'][1]:.3f} on weekends. About {d['admin_share']:.0%} of the all-staff weekend drop
  comes from them. I leave them out because the index is about the staff who care for residents.</p>
</div></section>

<section id="tests"><div class="wrap">
  <h2>Tests</h2>
  <h3>Do my numbers match an independent source?</h3>
  <p>Yes: see <a href="#validation">checked against published figures</a>. I also recalculated
  the weekday and weekend figures for 5 NHs in a separate spreadsheet, and they match.</p>

  <h3>Agency share, rural vs urban</h3>
  <p>In {qname(L)}, agency (contract) staff worked <b>{pct(a['rural'])}</b> of hands-on nursing
  hours in rural NHs ({a['n_r']} NHs) and <b>{pct(a['urban'])}</b> in urban NHs
  ({a['n_u']:,} NHs).</p>
  <p class="caveat"><b>Caveat:</b> a handful of rural NHs account for much of this gap.
  Without the 5 rural NHs that use the most agency staff, the rural share is
  {pct(a['minus5'])}, about {a['minus5'] / a['urban']:.0f} times urban. Over the
  {len(d['quarters'])} quarters I checked, that comparison ranges from {lo5:.1f} to {hi5:.1f}
  times. This does not adjust for residents' care needs or show why.</p>

  <h3>Tests that held up</h3>
  <ul>
    <li><b>Rural agency use is broad.</b> In every quarter, {min(a['any_share_r']):.0%}–{max(a['any_share_r']):.0%}
    of rural NHs used some agency staff, against {min(a['any_share_u']):.0%}–{max(a['any_share_u']):.0%}
    of urban NHs. The median rural NH uses some; the median urban NH uses none. Rural NHs use more
    agency staff in every size group, and the gap remains without the chain with the most rural
    agency hours.</li>
    <li><b>Rural hands-on hours are lower</b> in every quarter, for the median NH too, and still
    lower after removing the 5 rural NHs with the fewest hours.</li>
    <li><b>Weekend drop and agency use rankings are fairly stable.</b> Rank correlation measures how
    much the county order stays the same from one quarter to the next: 1.0 means the same order,
    0 a complete reshuffle. Weekend drop: {s['weekend_drop'][0]:.2f}–{s['weekend_drop'][1]:.2f}.
    Agency use: {s['agency_share'][0]:.2f}–{s['agency_share'][1]:.2f}.</li>
  </ul>

  <h3>Tests that weakened a finding</h3>
  <ul>
    <li><b>The rural agency gap is smaller than the headline numbers.</b> Rural agency use is
    {min(a['ratios']):.1f}–{max(a['ratios']):.1f} times urban across the quarters, but without the 5
    heaviest rural users it is only {lo5:.1f}–{hi5:.1f} times. Among NHs that belong to no chain, the
    gap is small and recent: rural was below urban in {qname(first)}.</li>
    <li><b>The rural weekend drop gap does not hold up.</b> Rural counties have a larger weekend drop
    in every quarter, but without the 5 rural NHs with the largest drop, rural is between
    {100 * gap_lo:+.1f} and {100 * gap_hi:+.1f} points of urban, and below urban in {below} of
    {len(d['quarters'])} quarters. I do not report a rural weekend drop gap.</li>
    <li><b>Bad days and HPRD trend rankings are unstable.</b> Rank correlation: bad days
    {s['bad_day_share'][0]:.2f}–{s['bad_day_share'][1]:.2f}, HPRD trend
    {s['hprd_trend'][0]:.2f}–{s['hprd_trend'][1]:.2f}. So I show their values without ranks.</li>
    <li><b>Some counties' weekend drop depends on one NH.</b> For each of the {d['n_shown']} ranked
    counties, I recalculated the weekend drop without each NH in turn. <b>Rule:</b> if removing
    one NH lowers a county's weekend drop by a quarter or more, its county page says the drop
    depends heavily on one nursing home. This applies to {len(d['one_nh'])} counties:
    <table><thead><tr><th>County</th><th class=n>NHs</th><th class=n>Weekend drop</th>
    <th class=n>Without one NH</th><th class=n>Fall</th></tr></thead><tbody>
    {''.join(f"<tr><td><a href='county/{slug(g)}.html'>{e(g)}</a></td><td class=n>{r['nursing_homes']}</td><td class=n>{pct_m(r['drop'])}</td><td class=n>{pct_m(r['low'])}</td><td class=n>{fall:.0%}</td></tr>" for g, r, fall in d['one_nh'])}
    </tbody></table>
    In the top 10:<ul>{''.join(loo_lines)}</ul></li>
  </ul>
</div></section>

<section id="limits" class="alt"><div class="wrap">
  <h2>Known limits</h2>
  <ul>
    <li>PBJ is reported by the NHs themselves. It records hours paid to work, not what happened on
    each shift, and it does not measure quality of care.</li>
    <li>Rural {STATE_NAME} is small: {a['n_r']} NHs. A few NHs can move rural figures a lot.</li>
    <li>{qname('2025Q4')} is incomplete, so comparisons that use it are weaker.</li>
    <li>Ownership and chain information is CMS's current list. An NH may have had a different
    owner in earlier quarters.</li>
    <li>Some days may be only partly reported. I count them, and removing them barely changes the
    county order.</li>
  </ul>
</div></section>

<section id="report-error"><div class="wrap">
  <h2>Report an error</h2>
  <p>If you think a figure is wrong, please tell me which county, signal and quarter, and what you
  expected. I will check it, correct it if it is wrong, and note the correction on this page.</p>
  <p>Report it on <a href="{ERROR_URL}">this project's GitHub Issues page</a>, or email me at
  <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>
</div></section>

<section id="about" class="alt"><div class="wrap">
  <h2>About</h2>
  <p>I am {AUTHOR}. I built this index, its data pipeline and its tests. The code and method are
  public.</p>
  <p>I used Claude Code, an AI coding tool, to write the code and help draft and check this
  site. I set the questions and rules, and I am responsible for the results.</p>
  <h3 id="disclosure">Disclosure</h3>
  <p>{e(DISCLOSURE)}</p>
</div></section>
"""
    return page("Method", body, 0, "method")


def data_page(d, files):
    L = d["latest"]
    year = RELEASE_YEAR
    rows = "".join(f'<li><a href="downloads/{f}" download data-goatcounter-click="download-{f}">'
                   f"{f}</a> ({size}) · {desc}</li>" for f, size, desc in files)
    body = f"""
<section class="hero small"><div class="wrap">
  <h1>Data and citation</h1>
  <p class="lede">The figures on this site, free to download and reuse.</p>
</div></section>
<section><div class="wrap">
  <h2>Download</h2>
  <ul>{rows}</ul>
  <p>Counties with fewer than {MIN_HOMES_SHOWN} included NHs have no values in the county rows,
  the same as on the site. Their NHs are in the state and rural or urban rows.</p>
  <details><summary>Columns</summary><table><tbody>
  <tr><td><code>level</code></td><td><code>county</code>, <code>rural_urban</code> or <code>state</code></td></tr>
  <tr><td><code>geo_id</code>, <code>geo_name</code></td><td>5-digit county code and name; <code>rural</code> or <code>urban</code>; or the state</td></tr>
  <tr><td><code>quarter</code></td><td>Calendar quarter, for example 2026Q2 = {qname('2026Q2')}</td></tr>
  <tr><td><code>incomplete_quarter</code></td><td>True for 2025Q4</td></tr>
  <tr><td><code>nursing_homes</code></td><td>NHs included in the figures</td></tr>
  <tr><td><code>nursing_homes_left_out</code></td><td>NHs left out for missing more than 10% of days</td></tr>
  <tr><td><code>hands_on_hprd</code></td><td>Hands-on nursing hours per resident day</td></tr>
  <tr><td><code>weekend_drop</code></td><td>1 − weekend HPRD ÷ weekday HPRD (hands-on staff)</td></tr>
  <tr><td><code>weekend_drop_all_staff</code></td><td>The same with all nurse staff, for comparison</td></tr>
  <tr><td><code>agency_share</code></td><td>Contract hours ÷ all hands-on hours</td></tr>
  <tr><td><code>bad_day_share</code></td><td>Share of counted NH-days more than 20% below the NH's own average</td></tr>
  <tr><td><code>hprd_trend</code></td><td>Change in HPRD since the same quarter a year earlier, NHs in both quarters</td></tr>
  <tr><td><code>weekend_drop_rank</code>, <code>agency_share_rank</code></td><td>County rank, 1 = highest ({qname(L)} only)</td></tr>
  </tbody></table></details>
</div></section>
<section id="cite" class="alt"><div class="wrap">
  <h2>How to cite</h2>
  <p class="cite">Oturkar, A. ({year}). <i>Nursing Home Staffing Index: {STATE_NAME}, Version 1.</i>
  Data: CMS Payroll Based Journal, {qname(d['quarters'][0])} to {qname(L)}.
  <a href="{SITE_URL}">{SITE_URL}</a>.
  <a href="https://doi.org/{DOI}">https://doi.org/{DOI}</a></p>
</div></section>
<section id="license"><div class="wrap">
  <h2>License</h2>
  <ul>
    <li><b>My results and writing</b>, the download on this page, the charts, the text of this
    website and my reports, are licensed under
    <a href="https://creativecommons.org/licenses/by/4.0/">Creative Commons Attribution 4.0
    (CC BY 4.0)</a>. You may share and adapt them, including commercially, if you credit me.</li>
    <li><b>My code</b>, which builds the index and this website, is licensed under the MIT License.</li>
  </ul>
  <p><b>How to credit me:</b> "{AUTHOR}, Nursing Home Staffing Index: {STATE_NAME},
  Version 1 ({RELEASE_YEAR}), licensed under CC BY 4.0." Add a link to the index, and say
  if you changed anything. For research, use the <a href="#cite">citation above</a>.</p>
  <p><b>Data that is not mine:</b> the original data come from the Centers for Medicare &amp;
  Medicaid Services (CMS) and the US Department of Agriculture (USDA). They are not my work,
  and my licenses do not cover them. The same goes for the Long Term Care Community Coalition's
  figures on the validation page.</p>
</div></section>
<section id="contact" class="alt"><div class="wrap">
  <h2>Contact</h2>
  <p>Questions, corrections or uses of the index: email me at
  <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>. To report an error in a figure, you can
  also use <a href="{ERROR_URL}">GitHub Issues</a>.</p>
  <p class="note">I use GoatCounter to count visits and downloads. It sets no cookies.
  Apart from that counter, the site loads nothing from other sites.</p>
</div></section>
"""
    return page("Data and citation", body, 0, "data")


def validation_data(con, d):
    """Both LTCCC checks: my state figures (all reported days, the way LTCCC counts),
    LTCCC's state figures rebuilt from its file, and the NH-by-NH differences."""
    from nhindex import validate as v
    from nhindex.validate_report import target_rows
    out = {}
    for q in ("2025Q2", "2026Q2"):
        path = ROOT / "data" / "validation" / f"ltccc-{STATE}-{q}.csv"
        with path.open() as f:
            rows = list(csv.DictReader(f))
        F = lambda r, k: float(r[k])
        lt_census = sum(F(r, "ltccc_census") for r in rows)
        lt_hours = sum(F(r, "ltccc_total_hours") for r in rows)
        lt = {"nursing_homes": len(rows), "avg_residents": lt_census,
              "total_hprd": lt_hours / lt_census,
              "rn_hprd": sum(F(r, "ltccc_rn_hprd") * F(r, "ltccc_census") for r in rows) / lt_census,
              "care_hprd": sum(F(r, "ltccc_care_hprd") * F(r, "ltccc_census") for r in rows) / lt_census,
              "agency_share": sum(F(r, "ltccc_contract_share") * F(r, "ltccc_total_hours")
                                  for r in rows) / lt_hours}
        mine = v.state_measures(con, q, STATE)
        diffs = {k[5:]: max(abs(F(r, k)) for r in rows) for k in rows[0] if k.startswith("diff_")}
        n_diff = {k[5:]: sum(abs(F(r, k)) > 1e-9 for r in rows) for k in rows[0] if k.startswith("diff_")}
        lt_file = ROOT / "data" / "external" / "ltccc" / f"PBJ-Nurse-Q{q[5]}-{q[:4]}.xlsx"
        out[q] = {"mine": mine, "ltccc": lt, "max_diff": diffs, "n_diff": n_diff,
                  "matched": len(rows), "file": lt_file.name,
                  "sha": v.sha256(lt_file)[:16] if lt_file.exists() else None,
                  "site": d["state"][q]}
    targets = v.load_targets(ROOT / "validation" / "targets" / f"{STATE}-2026Q2.toml")
    out["targets"] = target_rows(out["2026Q2"]["mine"], targets)
    return out


VAL_MEASURES = [("nursing_homes", "Nursing homes", lambda x: f"{x:,.0f}"),
                ("avg_residents", "Average residents per day", lambda x: f"{x:,.1f}"),
                ("total_hprd", "Total nurse hours per resident day", lambda x: f"{x:.4f}"),
                ("rn_hprd", "Registered nurse hours per resident day", lambda x: f"{x:.4f}"),
                ("care_hprd", "Hands-on nurse hours per resident day", lambda x: f"{x:.4f}"),
                ("agency_share", "Agency (contract) share of all nurse hours", lambda x: pct(x, 3))]


def validation_page(con, d):
    vd = validation_data(con, d)
    blocks = []
    for q in ("2025Q2", "2026Q2"):
        x = vd[q]
        trs = "".join(f"<tr><td>{lab}</td><td class=n>{f(x['mine'][k])}</td>"
                      f"<td class=n>{f(x['ltccc'][k])}</td></tr>" for k, lab, f in VAL_MEASURES)
        worst = max(x["max_diff"].values())
        any_diff = sum(x["n_diff"].values())
        blocks.append(f"""<h3>{qname(q)}: {x['matched']:,} of {x['matched']:,} NHs match</h3>
  <p>I matched every NH on its CMS facility ID, with none left over in either file. On each of
  the {len(x['n_diff'])} measures compared NH by NH, {any_diff} NHs differ: the largest
  difference is {'below 0.000000001' if worst < 1e-9 else f'{worst:.2g}'}, which is computer
  rounding, not a real difference.</p>
  <table><thead><tr><th>State figure</th><th class=n>Mine</th><th class=n>LTCCC</th></tr></thead>
  <tbody>{trs}</tbody></table>""")
    trs = "".join(f"<tr><td>{e(t['Measure'])}</td><td class=n>{e(t['My number'])}</td>"
                  f"<td class=n>{e(t['Published'])}</td><td>{e(t['Source'])}</td>"
                  f"<td>{e(t['Result'])}</td></tr>" for t in vd["targets"])
    n_ok = sum(t["Result"] == "Matches" for t in vd["targets"])
    cmp_rows = "".join(
        f"<tr><td>{qname(q)}</td><td class=n>{vd[q]['mine']['nursing_homes']:,}</td>"
        f"<td class=n>{vd[q]['site']['nursing_homes']:,}</td>"
        f"<td class=n>{vd[q]['mine']['care_hprd']:.4f}</td>"
        f"<td class=n>{vd[q]['site']['hands_on_hprd']:.4f}</td></tr>" for q in ("2025Q2", "2026Q2"))
    src = "".join(f"<li>LTCCC, Nursing Home Staffing {qname(q)}: file <code>{vd[q]['file']}</code>"
                  + (f" (SHA-256 {vd[q]['sha']}…)" if vd[q]['sha'] else "") + "</li>"
                  for q in ("2025Q2", "2026Q2"))
    body = f"""
<section class="hero small"><div class="wrap">
  <p class="kicker"><a href="method.html#validation">Method</a> · Validation</p>
  <h1>My calculations match LTCCC's for every {STATE_NAME} nursing home</h1>
  <p class="lede">Before publishing, I checked my calculations against figures published by
  the Long Term Care Community Coalition (LTCCC), a nonprofit that works from the same federal
  data.</p>
  <div class="pair compact">
    <div><b>{vd['2025Q2']['matched']:,} of {vd['2025Q2']['matched']:,}</b><span>NHs match,
      {qname('2025Q2')}</span></div>
    <div><b>{vd['2026Q2']['matched']:,} of {vd['2026Q2']['matched']:,}</b><span>NHs match,
      {qname('2026Q2')}</span></div>
  </div>
  <p class="caveat">This shows my calculations match LTCCC's. It does not show that nursing
  homes reported correct hours to CMS. LTCCC did not review or endorse this project.</p>
</div></section>

<section><div class="wrap">
  <h2>What I compared</h2>
  <p><b>My figures</b> come from the CMS Payroll Based Journal: the hours each NH's nursing staff
  were paid to work, day by day. <b>LTCCC's figures</b> come from the same data, published for
  every NH each quarter on nursinghome411.org.</p>
  <p>Both use the same definition of total nurse staffing: registered nurses (including the
  director of nursing and RNs with admin duties), licensed practical nurses (including those
  with admin duties), certified nurse aides, aides in training and medication aides. Every rate
  is total hours divided by total resident days.</p>
</div></section>

<section class="alt"><div class="wrap">
  <h2>Results</h2>
  {''.join(blocks)}
  <h3>Published state figures, {qname('2026Q2')}</h3>
  <p>{n_ok} of {len(vd['targets'])} published state figures match mine, rounded to the same
  number of decimals.</p>
  <table><thead><tr><th>Measure</th><th class=n>Mine</th><th class=n>Published</th>
  <th>Source</th><th>Result</th></tr></thead><tbody>{trs}</tbody></table>
</div></section>

<section id="differ"><div class="wrap">
  <h2>Why these figures differ slightly from the rest of the site</h2>
  <p>To compare like with like, this check counts the way LTCCC does: <b>every reported day of
  every NH</b>. The rest of the site leaves out unreported days (days with residents but no
  nurse hours) and NHs missing more than 10% of their days in a quarter. So the site's figures
  differ slightly from the ones on this page.</p>
  <table><thead><tr><th>Quarter</th><th class=n>NHs, this check</th><th class=n>NHs, site</th>
  <th class=n>Hands-on hours, this check</th><th class=n>Hands-on hours, site</th></tr></thead>
  <tbody>{cmp_rows}</tbody></table>
  <p class="note">Hands-on hours are per resident per day.</p>
</div></section>

<section class="alt"><div class="wrap">
  <h2>What usually makes figures differ, and why they didn't here</h2>
  <ol>
    <li><b>Different data releases.</b> CMS sometimes republishes a quarter with corrections.
    Because every NH matches, my download and LTCCC's file come from the same release.</li>
    <li><b>Different job categories.</b> Both use the same eight categories.</li>
    <li><b>Different resident counts.</b> Both divide each quarter's totals by its calendar days.</li>
    <li><b>Facility IDs damaged in a spreadsheet.</b> CMS facility IDs are six characters, and some
    have a letter (such as 05A364). Treated as numbers, they lose leading zeros and stop matching.
    I keep IDs as text, and every NH matched.</li>
    <li><b>Removing unusual values.</b> I flag unusual days but never delete them. My totals include
    them and still match, so LTCCC's figures include them too.</li>
  </ol>
  <p><b>I did not adjust any of my numbers to make them match.</b></p>
</div></section>

<section><div class="wrap">
  <h2>Sources</h2>
  <ul>
    <li>CMS, Payroll Based Journal Daily Nurse Staffing, data.cms.gov.</li>
    {src}
    <li>NursingHomeClear: the published state figures for weekday and weekend hours, weekend drop
    and agency share.</li>
  </ul>
</div></section>
"""
    return page("Validation", body, 0, "method")

# --------------------------------------------------------------------------- build

def write_downloads(con, d, out):
    out.mkdir(parents=True, exist_ok=True)
    cols = ["level", "state", "geo_id", "geo_name", "quarter", "incomplete_quarter",
            "nursing_homes_reporting", "nursing_homes_left_out", "nursing_homes",
            "hands_on_hprd", "weekday_hprd", "weekend_hprd", "weekend_drop",
            "weekend_drop_all_staff", "agency_share", "bad_day_share",
            "hprd_trend_nursing_homes", "hprd_trend"]
    values = cols[9:]
    path = out / f"signals-{STATE}.csv"
    rows = fetch(con, f"SELECT {', '.join(cols)}, shown FROM signals WHERE variant = 'main' "
                      "AND state = ? ORDER BY level, geo_name, quarter", [STATE])
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols + ["weekend_drop_rank", "agency_share_rank"])
        for r in rows:
            if not r["shown"]:
                for c in values:
                    r[c] = None
            rk = (r["level"] == "county" and r["quarter"] == d["latest"] and r["shown"])
            w.writerow([r[c] for c in cols] +
                       [d["rank_wd"].get(r["geo_name"]) if rk else None,
                        d["rank_ag"].get(r["geo_name"]) if rk else None])
    return [(path.name, f"{path.stat().st_size / 1024:.0f} KB",
             f"all four signals for every county, rural and urban counties and {STATE_NAME}, "
             f"{len(d['quarters'])} quarters")]


CSS = """
:root{color-scheme:light dark;--bg:light-dark(#fff,#101418);--ink:light-dark(#101418,#eef1f4);
--slate:light-dark(#4a5563,#a7b0bb);--line:light-dark(#dde2e8,#2a323b);--soft:light-dark(#f4f6f8,#171d23);
--yel:#ffd84a;--on-yel:#101418}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
a{color:inherit;text-underline-offset:3px}
.wrap{max-width:1080px;margin:0 auto;padding:0 20px}
.banner{background:var(--yel);color:var(--on-yel);font-size:14px;font-weight:700;text-align:center;padding:6px 12px}
header.top{border-bottom:1px solid var(--line)}
header.top .wrap{display:flex;justify-content:space-between;align-items:center;gap:10px 20px;flex-wrap:wrap;padding-block:12px}
.brand{font-weight:800;text-decoration:none}
header nav{display:flex;gap:16px;font-size:15px}
header nav a{text-decoration:none;color:var(--slate)}header nav a[aria-current]{color:var(--ink);font-weight:700}
section{padding:36px 0;border-bottom:1px solid var(--line)}section.alt{background:var(--soft)}
.hero{padding:40px 0}.hero.small{padding:28px 0}
.kicker{font-size:14px;font-weight:700;color:var(--slate);margin:0 0 8px}
h1{font-size:clamp(28px,5vw,46px);line-height:1.1;font-weight:800;letter-spacing:-.02em;margin:0 0 18px;max-width:24ch}
h2{font-size:clamp(22px,3vw,30px);line-height:1.2;margin:0 0 10px}
h3{font-size:18px;margin:26px 0 6px}
p,li{max-width:70ch}
.lede{font-size:19px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:8px 0 18px;max-width:640px}
.pair div{border-top:4px solid var(--ink);padding-top:10px}
.pair div:first-child{border-color:#f47230}.pair div:last-child{border-color:#257de0}
.pair b{display:block;font-size:clamp(40px,9vw,60px);line-height:1;font-weight:800;letter-spacing:-.02em}
.pair.compact div{border-color:var(--ink)!important}
.pair.compact b{font-size:clamp(26px,6.5vw,44px);white-space:nowrap}
.pair span{display:block;font-size:15px;color:var(--slate);margin-top:6px}
.plabel{font-size:16px;margin:18px 0 0;color:var(--slate)}
.flag{font-size:14px;margin:10px 0 0;border-left:4px solid var(--yel);padding-left:10px}
.caveat{background:var(--soft);border-left:4px solid var(--yel);padding:12px 14px}
.chart{width:100%;max-width:560px;height:auto;display:block;margin:12px 0}
.chart .grid{stroke:var(--line)}.chart .band{fill:var(--soft)}
.chart .tick{fill:var(--slate);font-size:11px}.chart .end{fill:var(--ink);font-size:13px;font-weight:700}.chart .endv{fill:var(--slate);font-size:12px}
.chart .hit{fill:transparent}
table{width:100%;border-collapse:collapse;font-size:15px;margin-top:10px;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:8px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--slate);font-size:13.5px}td.n,th.n{text-align:right}
details{margin-top:14px}summary{cursor:pointer;font-weight:700}
.note{font-size:14px;color:var(--slate)}
input[type=search]{width:100%;max-width:420px;font:inherit;padding:10px 12px;border:2px solid var(--ink);border-radius:6px;background:var(--bg);color:var(--ink)}
.counties{list-style:none;padding:0;columns:4 150px;margin-top:16px}
.counties li{padding:4px 0;break-inside:avoid}.counties span{color:var(--slate);font-size:14px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}
.card{border:1px solid var(--line);border-radius:8px;padding:16px}
.card h3{margin:0 0 4px}.card .desc{font-size:14.5px;color:var(--slate);margin:0 0 12px}
.vals{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.vals b{display:block;font-size:28px;font-weight:800;line-height:1.1}
.vals span{font-size:13.5px;color:var(--slate)}
.vals div:last-child b{color:var(--slate)}
.rank{font-size:14px;margin:10px 0 0}
.callout{border-left:4px solid var(--yel);background:var(--soft);padding:4px 14px}
.toc{display:flex;flex-wrap:wrap;gap:8px 16px;font-size:15px;font-weight:700}
.cite{font-size:16px;background:var(--bg);border:1px solid var(--line);padding:12px}
.sr{position:absolute;left:-9999px}
footer{padding:24px 0 40px;font-size:14px;color:var(--slate)}
@media(max-width:600px){body{font-size:16px}.vals b{font-size:24px}table{font-size:14px}th,td{padding:6px 4px}}
"""


def main():
    con = duckdb.connect(str(ROOT / "data" / "nhindex.duckdb"), read_only=True)
    d = gather(con)
    (SITE / "assets").mkdir(parents=True, exist_ok=True)
    (SITE / "assets" / "style.css").write_text(CSS.strip() + "\n")
    files = write_downloads(con, d, SITE / "downloads")
    (SITE / "index.html").write_text(home(d))
    (SITE / "method.html").write_text(method(d))
    (SITE / "data.html").write_text(data_page(d, files))
    (SITE / "validation.html").write_text(validation_page(con, d))
    old = SITE / "validation" / "ca-2026q2.html"
    if old.exists():
        old.unlink()
        old.parent.rmdir()
    cdir = SITE / "county"
    cdir.mkdir(exist_ok=True)
    for old in cdir.glob("*.html"):
        old.unlink()
    for g in d["county"]:
        (cdir / f"{slug(g)}.html").write_text(county_page(d, g))
    print(f"Wrote {SITE}: home, method, data, {len(d['county'])} county pages")


if __name__ == "__main__":
    main()
