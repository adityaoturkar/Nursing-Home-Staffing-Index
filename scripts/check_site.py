"""Check every number on the built website against the database.

    uv run python scripts/check_site.py

Each figure is recalculated here from the NH-quarter sums (`home_quarter_signals`) and the
daily rows (`pbj_daily`), not from the `signals` table or the site builder's code. The
script then looks for the expected text on each page, and lists every number on a page
that no check covered. It exits with an error if anything is missing or unexplained.
"""

from __future__ import annotations

import csv
import re
import statistics
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
STATE, STATE_NAME = "CA", "California"
MIN_NH = 3
QN = {"Q1": "January–March", "Q2": "April–June", "Q3": "July–September", "Q4": "October–December"}


def qname(q):
    return f"{QN[q[4:]]} {q[:4]}"


def pct(v, d=1):
    return f"{100 * v:.{d}f}%"


def signed(v, d=1):
    return f"{100 * v:+.{d}f}%".replace("-", "−")


def text_of(path):
    t = path.read_text()
    t = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<!--[\s\S]*?-->", " ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = t.replace("&#x27;", "'").replace("&amp;", "&").replace("&quot;", '"')
    return re.sub(r"\s+", " ", t)


# --------------------------------------------------------------------------- independent maths

def load(con):
    rows = con.execute("""
        SELECT quarter, provnum, county_name, rural, included, avg_residents,
               h, c, h_ctr, h_wd, c_wd, h_we, c_we, h_all_wd, h_all_we, bd_days, bad_days
        FROM home_quarter_signals WHERE variant = 'main' AND state = ?""", [STATE]).fetchall()
    cols = ["q", "p", "county", "rural", "inc", "res", "h", "c", "ctr", "hwd", "cwd", "hwe",
            "cwe", "awd", "awe", "bdd", "bad"]
    return [dict(zip(cols, r)) for r in rows]


def m_hprd(g):
    return sum(r["h"] for r in g) / sum(r["c"] for r in g)


def m_wd(g, all_staff=False):
    hw, he = ("awd", "awe") if all_staff else ("hwd", "hwe")
    return 1 - (sum(r[he] for r in g) / sum(r["cwe"] for r in g)) / (
        sum(r[hw] for r in g) / sum(r["cwd"] for r in g))


def m_ag(g):
    return sum(r["ctr"] for r in g) / sum(r["h"] for r in g)


def m_bad(g):
    d = sum(r["bdd"] or 0 for r in g)
    return sum(r["bad"] or 0 for r in g) / d if d else None


def prev_q(q):
    return f"{int(q[:4]) - 1}{q[4:]}"


def m_trend(all_rows, sel, q):
    now = {r["p"]: r for r in all_rows if r["q"] == q and r["inc"] and sel(r)}
    before = {r["p"]: r for r in all_rows if r["q"] == prev_q(q) and r["inc"]}
    both = [p for p in now if p in before]
    if not both:
        return None, 0
    return m_hprd([now[p] for p in both]) / m_hprd([before[p] for p in both]) - 1, len(both)


def avg_ranks(values):
    """1 = highest; ties share the average rank."""
    order = sorted(values, key=lambda k: -values[k])
    out, i = {}, 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in order[i:j + 1]:
            out[k] = (i + j) / 2 + 1
        i = j + 1
    return out


def rank_corr(a, b):
    keys = [k for k in a if k in b]
    ra, rb = avg_ranks({k: a[k] for k in keys}), avg_ranks({k: b[k] for k in keys})
    ma, mb = statistics.mean(ra.values()), statistics.mean(rb.values())
    num = sum((ra[k] - ma) * (rb[k] - mb) for k in keys)
    den = (sum((ra[k] - ma) ** 2 for k in keys) * sum((rb[k] - mb) ** 2 for k in keys)) ** 0.5
    return num / den


def ordinal(n):
    n = int(round(n))
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


# --------------------------------------------------------------------------- launch

def launch_problems():
    """Placeholders, the visit counter, and links. The site is served from
    /Nursing-Home-Staffing-Index/, so every internal link must be relative and point to a
    file (and section) that exists; a link starting with "/" would leave that folder."""
    out, root = [], SITE.resolve()
    htmls = sorted(SITE.rglob("*.html"))
    ids = {f.resolve(): set(re.findall(r'\sid="([^"]+)"', f.read_text())) for f in htmls}
    for f in htmls:
        rel, raw = f.relative_to(SITE), f.read_text()
        # split so that a search of the repo for these finds only real leftovers
        for bad in ("TO FILL" + " IN", "fill" + "-box", 'class="' + 'fill"', "Adi" + " Oturkar"):
            if bad in raw:
                out.append(f"{rel}: contains {bad!r}")
        if ('location.hostname === "adityaoturkar.github.io"' not in raw
                or 'dataset.goatcounter = "https://nursing-home-index.goatcounter.com/count"' not in raw):
            out.append(f"{rel}: visit counter missing or not limited to the published site")
        for link in re.findall(r'(?:href|src)="([^"]*)"', raw):
            if re.match(r"(https?:|mailto:)", link):
                continue
            if link.startswith("/"):
                out.append(f"{rel}: link {link!r} starts with / and breaks under the site's folder")
                continue
            path, _, frag = link.partition("#")
            target = (f.parent / path).resolve() if path else f.resolve()
            if root not in target.parents or not target.exists():
                out.append(f"{rel}: link {link!r} points to a missing file")
            elif frag and frag not in ids.get(target, set()):
                out.append(f"{rel}: link {link!r} points to a missing section")
    dl = (SITE / "data.html").read_text()
    for f in (SITE / "downloads").iterdir():
        if f'href="downloads/{f.name}" download data-goatcounter-click=' not in dl:
            out.append(f"downloads/{f.name}: no download link with a click counter")
    return out


# --------------------------------------------------------------------------- checks

class Page:
    def __init__(self, path):
        self.path, self.text = path, text_of(path)
        self.covered = []          # spans of text that a check explained
        self.missing = []

    def expect(self, s, what):
        i = self.text.find(s)
        if i < 0:
            self.missing.append(f"{what}: expected “{s}”")
            return
        while i >= 0:
            self.covered.append((i, i + len(s)))
            i = self.text.find(s, i + 1)

    def unexplained(self):
        out = []
        for m in re.finditer(r"[−+-]?\d[\d,]*(?:\.\d+)?%?", self.text):
            if not any(a <= m.start() and m.end() <= b for a, b in self.covered):
                out.append((m.group(0), self.text[max(0, m.start() - 40):m.end() + 25]))
        return out


ALLOWED = re.compile(  # numbers that are dates, labels, rules or fixed text, not data
    r"^(20\d\d|\d{2}|20|10|3|5|1|0|1\.0|0\.8|50|90|12|6|4|9|1\.5|0\.2|3\.6|3\.8|4\.0|4\.2|"
    r"1st|2|8|10%|20%|50%|80%|90%|0|4–9|1–3)$")
CONTEXT_OK = ("a quarter or more", "nursinghome411", "June 2026, ", "about 101,138", " 4.39 ", " 0.60 ", " 4.55 ", " 3.98 ", " 13% ", " 2.2% ", "eight categories", "05A364", "0.000000001", "6 measures", "0 NHs differ", "SHA-256", "Version 1", "2-digit", "5-digit", "codes ", "20-bed", "200-bed",
              "Rural-Urban Continuum Codes 2023", "Axis starts at", "1 = highest", "2026Q2 =",
              "1 − weekend", "1st =", "for example 2026Q2", "20% below", "more than 20%",
              "10% of", "fewer than 3", "about 90", "5 NHs in a separate spreadsheet", "the 5 ", "5 rural",
              "1.0 means", "0 a complete", "Q3", "Q4", "Q1", "Q2", "4–9", "1–3")


def main():
    con = duckdb.connect(str(ROOT / "data" / "nhindex.duckdb"), read_only=True)
    rows = load(con)
    quarters = sorted({r["q"] for r in rows})
    L = quarters[-1]
    inc = [r for r in rows if r["inc"]]
    Q = lambda q, **kw: [r for r in inc if r["q"] == q and all(r[k] == v for k, v in kw.items())]
    pages = {}

    def page(rel):
        if rel not in pages:
            pages[rel] = Page(SITE / rel)
        return pages[rel]

    # ---- overview
    ov = page("index.html")
    ru, ur = Q(L, rural=True), Q(L, rural=False)
    ov.expect(f"{m_hprd(ru):.2f} rural · {len(ru)} NHs", "rural hands-on HPRD")
    ov.expect(f"{m_hprd(ur):.2f} urban · {len(ur):,} NHs", "urban hands-on HPRD")
    ar, au = sum(r["ctr"] > 0 for r in ru), sum(r["ctr"] > 0 for r in ur)
    ov.expect(f"{ar / len(ru):.0%} rural · {ar} of {len(ru)} NHs", "rural NHs using agency")
    ov.expect(f"{au / len(ur):.0%} urban · {au:,} of {len(ur):,} NHs", "urban NHs using agency")
    ov.expect(f"covers {len(Q(L)):,} NHs in {qname(L)}", "state NH count")
    # headline: both claims must hold in every quarter
    def any_ag(g):
        return sum(r["ctr"] > 0 for r in g) / len(g)
    fewer = all(m_hprd(Q(q, rural=True)) < m_hprd(Q(q, rural=False)) for q in quarters)
    more = all(any_ag(Q(q, rural=True)) > any_ag(Q(q, rural=False)) for q in quarters)
    if fewer and more and quarters[0] == "2024Q3":
        ov.expect(f"Rural nursing homes in {STATE_NAME} have had fewer hands-on nursing hours per "
                  "resident than urban ones in every quarter since mid-2024, and more of them use "
                  "agency staff.", "headline")
    else:
        ov.missing.append(f"headline no longer holds: fewer hours every quarter {fewer}, "
                          f"more using agency every quarter {more}")
    ov.expect("I join Clipboard Health, a healthcare staffing company, in January 2027. "
              "This project is independent.", "overview disclosure line")
    for q in quarters:
        ov.expect(f"{qname(q)}{'*' if q == '2025Q4' else ''} {m_hprd(Q(q, rural=True)):.2f} "
                  f"{m_hprd(Q(q, rural=False)):.2f}", f"chart table {q}")
    ov.expect(f"Rural {m_hprd(ru):.2f}", "chart end label rural")
    for q in quarters:
        for grp, rural in (("Rural", True), ("Urban", False)):
            ov.expect(f"{grp} counties, {qname(q)}: {m_hprd(Q(q, rural=rural)):.2f} hours",
                      f"chart hover {grp} {q}")
    hr = [m_hprd(Q(q, rural=True)) for q in quarters]
    hu = [m_hprd(Q(q, rural=False)) for q in quarters]
    ov.expect(f"between {min(hu):.2f} and {max(hu):.2f} hours; rural counties between "
              f"{min(hr):.2f} and {max(hr):.2f}", "chart description")
    ov.expect(f"Urban {m_hprd(ur):.2f}", "chart end label urban")
    for g in sorted({r["county"] for r in inc if r["q"] == L}):
        ov.expect(f"{g} {len(Q(L, county=g))} NH", f"county list {g}")

    # ---- county pages
    one_nh = []
    counties = sorted({r["county"] for r in rows if r["q"] == L})
    shown = {g for g in counties if len(Q(L, county=g)) >= MIN_NH}
    rk_wd = avg_ranks({g: m_wd(Q(L, county=g)) for g in shown})
    rk_ag = avg_ranks({g: m_ag(Q(L, county=g)) for g in shown})
    st = Q(L)
    st_vals = [pct(m_wd(st)), pct(m_ag(st)), pct(m_bad(st), 2),
               signed(m_trend(rows, lambda r: True, L)[0])]
    for g in counties:
        pg = page(f"county/{re.sub(r'[^a-z0-9]+', '-', g.lower()).strip('-')}.html")
        cg = Q(L, county=g)
        rural = next(r["rural"] for r in rows if r["county"] == g)
        if g in shown:
            sel = lambda r, g=g: r["county"] == g
            left = sum(1 for r in rows if r["q"] == L and r["county"] == g and not r["inc"])
            pg.expect(f"{len(cg)} NHs in {g} County are included in {qname(L)}", "NH count")
            if left:
                pg.expect(f"({left} left out", "left out")
            pg.expect(f"Rank {ordinal(rk_wd[g])} of {len(shown)} counties", "weekend drop rank")
            pg.expect(f"Rank {ordinal(rk_ag[g])} of {len(shown)} counties", "agency rank")
            label = f"{g} County"
        else:
            grp = "rural" if rural else "urban"
            sel = lambda r, rural=rural: r["rural"] == rural
            cg_all = Q(L, rural=rural)
            pg.expect(f"has {len(cg)} included NH", "NH count (small county)")
            pg.expect(f"all {grp} counties together ({len(cg_all):,} NHs)", "group NH count")
            cg, label = cg_all, f"All {grp} counties"
        tr, tn = m_trend(rows, sel, L)
        vals = [pct(m_wd(cg)), pct(m_ag(cg)), pct(m_bad(cg), 2), signed(tr)]
        for name, v, sv in zip(("weekend drop", "agency", "bad days", "HPRD trend"), vals, st_vals):
            pg.expect(f"{v} {label} {sv} California", name)
        pg.expect(f"{tn} NHs in both years", "HPRD trend NHs")
        for q in quarters:
            cq = Q(q, county=g)
            if len(cq) >= MIN_NH:
                pg.expect(f"{qname(q)}{'*' if q == '2025Q4' else ''} {len(cq)} {pct(m_wd(cq))} "
                          f"{pct(m_ag(cq))} {m_hprd(cq):.2f}", f"history {q}")
            else:
                pg.expect(f"{qname(q)} {len(cq)} Too few NHs", f"history {q} hidden")
        if g in shown:
            nhs = [r for r in Q(L, county=g) if r["cwd"] > 0 and r["cwe"] > 0]
            low = min(m_wd([x for x in nhs if x is not r]) for r in nhs)
            full = m_wd(nhs)
            note = "depends heavily on one nursing home"
            if (full - low) / full >= 0.25:
                one_nh.append((g, len(nhs), full, low, (full - low) / full))
                own = statistics.median(m_wd([r]) for r in nhs)
                pg.expect(f"{g}'s weekend drop {note}. Without it, the county's drop is "
                          f"{pct(low).replace('-', '−')}", "one-NH note")
                pg.expect(f"the median NH's drop is {pct(own).replace('-', '−')}", "one-NH median")
            elif note in pg.text:
                pg.missing.append(f"one-NH note shown, but removing one NH lowers the drop by "
                                  f"only {(full - low) / full:.0%}")

    # ---- method page
    me = page("method.html")
    me.expect(f"{pct(m_wd(st))} with hands-on staff, and {pct(m_wd(st, True))}", "weekend drop two ways")
    adm = con.execute("""
        SELECT sum(nurse_admin_hours) FILTER (WHERE dayofweek(work_date) NOT IN (0,6))
                 / sum(census) FILTER (WHERE dayofweek(work_date) NOT IN (0,6)),
               sum(nurse_admin_hours) FILTER (WHERE dayofweek(work_date) IN (0,6))
                 / sum(census) FILTER (WHERE dayofweek(work_date) IN (0,6))
        FROM pbj_daily WHERE state = ? AND quarter = ? AND census > 0""", [STATE, L]).fetchone()
    me.expect(f"are {adm[0]:.3f} on weekdays and {adm[1]:.3f} on weekends", "admin hours")
    me.expect(f"About {1 - m_wd(st) / m_wd(st, True):.0%} of the all-staff", "admin share")
    me.expect(f"{sum(1 for r in rows if not r['inc'])} NH-quarters were left out", "left out total")
    me.expect(f"worked {pct(m_ag(ru))} of hands-on nursing hours in rural NHs ({len(ru)} NHs) "
              f"and {pct(m_ag(ur))} in urban NHs ({len(ur):,} NHs)", "agency rural vs urban")
    top5 = lambda g: sorted(g, key=lambda r: -r["ctr"])[5:]
    me.expect(f"the rural share is {pct(m_ag(top5(ru)))}, about {m_ag(top5(ru)) / m_ag(ur):.0f} times",
              "agency without top 5")
    r5 = [m_ag(top5(Q(q, rural=True))) / m_ag(Q(q, rural=False)) for q in quarters]
    me.expect(f"ranges from {min(r5):.1f} to {max(r5):.1f}", "agency ratio range (caveat)")
    me.expect(f"only {min(r5):.1f}–{max(r5):.1f} times", "agency ratio range (tests)")
    ra = [m_ag(Q(q, rural=True)) / m_ag(Q(q, rural=False)) for q in quarters]
    me.expect(f"{min(ra):.1f}–{max(ra):.1f} times urban", "agency ratio range, all NHs")
    sr = [sum(r["ctr"] > 0 for r in Q(q, rural=True)) / len(Q(q, rural=True)) for q in quarters]
    su = [sum(r["ctr"] > 0 for r in Q(q, rural=False)) / len(Q(q, rural=False)) for q in quarters]
    me.expect(f"{min(sr):.0%}–{max(sr):.0%} of rural NHs", "rural any-agency range")
    me.expect(f"against {min(su):.0%}–{max(su):.0%} of urban NHs", "urban any-agency range")
    gaps = []
    for q in quarters:
        rq = sorted(Q(q, rural=True), key=lambda r: -m_wd([r]))[5:]
        gaps.append(m_wd(rq) - m_wd(Q(q, rural=False)))
    me.expect(f"rural is between {100 * min(gaps):+.1f} and {100 * max(gaps):+.1f} points",
              "weekend drop gap without top 5")
    me.expect(f"below urban in {sum(x < 0 for x in gaps)} of {len(quarters)} quarters", "quarters below")
    me.expect(f"{len(ru)} NHs. A few NHs", "rural NH count (limits)")
    for name, fn, sign in (("Weekend drop", m_wd, 1), ("Agency use", m_ag, 1),
                           ("bad days", m_bad, 1), ("HPRD trend", None, -1)):
        rhos = []
        for q0, q1 in zip(quarters, quarters[1:]):
            def vals(q):
                out = {}
                for g in counties:
                    cq = Q(q, county=g)
                    if len(cq) < MIN_NH:
                        continue
                    v = (m_trend(rows, lambda r, g=g: r["county"] == g, q)[0] if fn is None else fn(cq))
                    if v is not None:
                        out[g] = sign * v
                return out
            a, b = vals(q0), vals(q1)
            if len(set(a) & set(b)) >= 3:
                rhos.append(rank_corr(a, b))
        me.expect(f"{name}{':' if name in ('Weekend drop', 'Agency use') else ''} {min(rhos):.2f}–{max(rhos):.2f}",
                  f"rank correlation {name}")
    me.expect(f"This applies to {len(one_nh)} counties", "one-NH county count")
    for g, n, full, low, fall in one_nh:
        me.expect(f"{g} {n} {pct(full)} {pct(low).replace('-', '−')} {fall:.0%}", f"one-NH list {g}")
    for g in ("San Francisco", "Nevada"):
        nhs = Q(L, county=g)
        drops = sorted(m_wd([x for x in nhs if x is not r]) for r in nhs)
        if g == "San Francisco":
            me.expect(f"San Francisco ({len(nhs)} NHs): {pct(m_wd(nhs))}. Without one large NH it "
                      f"falls to {pct(drops[0])}, and its median NH's drop is "
                      f"{pct(statistics.median(m_wd([r]) for r in nhs))}", "San Francisco test")
        else:
            me.expect(f"Nevada County ({len(nhs)} NHs), 1st: between {pct(drops[0])} and "
                      f"{pct(drops[-1])}", "Nevada test")
    for q in ("2025Q2", "2026Q2"):
        with (ROOT / "data" / "validation" / f"ltccc-{STATE}-{q}.csv").open() as f:
            n = sum(1 for _ in csv.DictReader(f))
        me.expect(f"{qname(q)} ({n:,} NHs)", f"LTCCC matched {q}")
    me.expect(f"{len(quarters)} quarters, {qname(quarters[0])} to {qname(L)}", "quarters covered")

    # ---- validation page: every NH matched, state figures recalculated from the daily rows
    va = page("validation.html")
    for q in ("2025Q2", "2026Q2"):
        with (ROOT / "data" / "validation" / f"ltccc-{STATE}-{q}.csv").open() as f:
            lt = list(csv.DictReader(f))
        assert all(abs(float(v)) <= 1e-9 for r in lt for k, v in r.items() if k.startswith("diff_")), q
        n = len(lt)
        va.expect(f"{n:,} of {n:,} NHs match, {qname(q)}", f"hero {q}")
        va.expect(f"{qname(q)}: {n:,} of {n:,} NHs match", f"heading {q}")
        m = con.execute("""
            SELECT count(DISTINCT provnum), sum(census) / count(DISTINCT work_date),
                   sum(nurse_with_admin_hours) / sum(census), sum(rn_with_admin_hours) / sum(census),
                   sum(nurse_hands_on_hours) / sum(census),
                   sum(nurse_with_admin_hours_ctr) / sum(nurse_with_admin_hours)
            FROM pbj_daily WHERE state = ? AND quarter = ?""", [STATE, q]).fetchone()
        F = lambda k: [float(r[k]) for r in lt]
        cen, hrs = sum(F("ltccc_census")), sum(F("ltccc_total_hours"))
        ltv = (n, cen, hrs / cen,
               sum(a * b for a, b in zip(F("ltccc_rn_hprd"), F("ltccc_census"))) / cen,
               sum(a * b for a, b in zip(F("ltccc_care_hprd"), F("ltccc_census"))) / cen,
               sum(a * b for a, b in zip(F("ltccc_contract_share"), F("ltccc_total_hours"))) / hrs)
        fm = [lambda x: f"{x:,.0f}", lambda x: f"{x:,.1f}", lambda x: f"{x:.4f}",
              lambda x: f"{x:.4f}", lambda x: f"{x:.4f}", lambda x: pct(x, 3)]
        for f_, a_, b_ in zip(fm, m, ltv):
            va.expect(f"{f_(a_)} {f_(b_)}", f"state figure {q}")
        site_n = len(Q(q))
        va.expect(f"{qname(q)} {m[0]:,} {site_n:,} {m[4]:.4f} {m_hprd(Q(q)):.4f}", f"site vs check {q}")
    va.expect("This shows my calculations match LTCCC's. It does not show that nursing homes "
              "reported correct hours to CMS. LTCCC did not review or endorse this project.",
              "disclaimer")
    import tomllib
    tg = tomllib.loads((ROOT / "validation" / "targets" / f"{STATE}-2026Q2.toml").read_text())
    mine26 = con.execute("""
        WITH d AS (SELECT *, dayofweek(work_date) IN (0, 6) AS we FROM pbj_daily
                   WHERE state = ? AND quarter = '2026Q2')
        SELECT count(DISTINCT provnum), sum(census) / count(DISTINCT work_date),
               sum(nurse_with_admin_hours) / sum(census), sum(rn_with_admin_hours) / sum(census),
               sum(nurse_with_admin_hours) FILTER (WHERE NOT we) / sum(census) FILTER (WHERE NOT we),
               sum(nurse_with_admin_hours) FILTER (WHERE we) / sum(census) FILTER (WHERE we),
               sum(nurse_with_admin_hours_ctr) / sum(nurse_with_admin_hours) FROM d""", [STATE]).fetchone()
    nh, res, tot, rn, wkd, wke, ag = mine26
    mine_by = {"nursing_homes": f"{nh:,}", "avg_residents": f"{res:,.1f}", "total_hprd": f"{tot:.4f}",
               "rn_hprd": f"{rn:.4f}", "weekday_hprd": f"{wkd:.4f}", "weekend_hprd": f"{wke:.4f}",
               "weekend_drop": pct(1 - wke / wkd, 2), "agency_share": pct(ag, 3)}
    for t in tg["target"]:
        va.expect(f"{t['label']} {mine_by[t['measure']]}", f"target {t['measure']}")
    va.expect(f"{len(tg['target'])} of {len(tg['target'])} published state figures match", "targets count")

    # ---- data page: the download, row by row
    dp = page("data.html")
    dp.expect(f"{qname(quarters[0])} to {qname(L)}", "citation quarters")
    bad_csv = 0
    with (SITE / "downloads" / f"signals-{STATE}.csv").open() as f:
        for r in csv.DictReader(f):
            if r["level"] != "county" or not r["weekend_drop"]:
                continue
            cq = Q(r["quarter"], county=r["geo_name"])
            for col, fn in (("weekend_drop", m_wd), ("agency_share", m_ag),
                            ("hands_on_hprd", m_hprd)):
                if abs(float(r[col]) - fn(cq)) > 1e-12:
                    bad_csv += 1
            if int(r["nursing_homes"]) != len(cq) or len(cq) < MIN_NH:
                bad_csv += 1

    # ---- launch details, written out here independently of the builder
    dp.expect("https://doi.org/10.5281/zenodo.25776429", "DOI")
    dp.expect("Oturkar, A. (2026).", "citation author and year")
    dp.expect("https://adityaoturkar.github.io/Nursing-Home-Staffing-Index/", "site address")
    dp.expect("I use GoatCounter to count visits and downloads. It sets no cookies.", "counting note")
    me.expect("I join Clipboard Health, a healthcare staffing company, on January 11, 2027.",
              "disclosure")
    me.expect("I used Claude Code, an AI coding tool, to write the code and help draft and check "
              "this site. I set the questions and rules, and I am responsible for the results.",
              "AI tool note")
    problems = launch_problems()

    # ---- report
    failed = bool(problems)
    for x in problems:
        print("  LAUNCH", x)
    for rel, pg in sorted(pages.items()):
        un = [(n, c) for n, c in pg.unexplained()
              if not ALLOWED.match(n.strip("−+-")) and not any(k in c for k in CONTEXT_OK)]
        if pg.missing or un:
            failed = True
            print(f"\n{rel}")
            for m in pg.missing:
                print("  MISSING", m)
            for n, c in un:
                print(f"  UNCHECKED {n!r}: …{c}…")
    checks = sum(len(p.covered) for p in pages.values())
    print(f"\nPages checked: {len(pages)}. Text matches: {checks}. "
          f"Download rows with a mismatch: {bad_csv}.")
    if failed or bad_csv:
        sys.exit(1)
    print("Every number on the site matches the database.")


if __name__ == "__main__":
    main()
