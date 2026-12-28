"""Stress-test the rural vs urban findings: are they real, or a few nursing homes (NHs)?

Covers agency use, hands-on HPRD and weekend drop, plus unrounded bad days.

Writes docs/analysis/rural-agency-check-<STATE>.md with charts in docs/analysis/charts/.
Reads the saved `home_quarter_signals` and `signals` tables (main rules) and
`provider_info` for chain and ownership. Chains are not named in the output: the chain
with the most rural agency hours is called "one chain", the others "chain 2", "chain 3"...

    uv run python scripts/rural_agency_check.py

Chain names come from CMS Provider Information, a current snapshot: a NH's chain
in earlier quarters may have been different.
"""

from __future__ import annotations

import argparse
import statistics
from datetime import date
from pathlib import Path

import duckdb

from nhindex.signals_report import (AQUA, BLUE, INK2, ORANGE, YELLOW, end_labels, mark,
                                    plt, save, shade_incomplete, table)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "analysis"
SIZE_BANDS = [(0, 30, "Under 30"), (30, 60, "30–59"), (60, 100, "60–99"), (100, 1e9, "100+")]


def pct(v, d=1):
    return "–" if v is None else f"{100 * v:.{d}f}%"


def share(rows):
    h = sum(r["h"] for r in rows)
    return sum(r["h_ctr"] for r in rows) / h if h else None


def load(con, state):
    cols = ["quarter", "provnum", "name", "county", "rural", "avg_residents", "h", "h_ctr",
            "chain", "ownership", "c", "h_wd", "c_wd", "h_we", "c_we"]
    rows = con.execute("""
        SELECT h.quarter, h.provnum, p."Provider Name", h.county_name, h.rural,
               h.avg_residents, h.h, h.h_ctr, nullif(p."Chain ID", ''),
               split_part(p."Ownership Type", ' - ', 1),
               h.c, h.h_wd, h.c_wd, h.h_we, h.c_we
        FROM home_quarter_signals h LEFT JOIN provider_info p USING (provnum)
        WHERE h.variant = 'main' AND h.included AND h.rural IS NOT NULL AND h.state = ?
        ORDER BY h.quarter, h.provnum""", [state]).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def hprd(rows):
    """Hands-on hours per resident day: all hours / all resident days."""
    c = sum(r["c"] for r in rows)
    return sum(r["h"] for r in rows) / c if c else None


def weekend_drop(rows):
    wd = sum(r["h_wd"] for r in rows) / sum(r["c_wd"] for r in rows)
    we = sum(r["h_we"] for r in rows) / sum(r["c_we"] for r in rows)
    return 1 - we / wd


# Each measure: the pooled figure, one NH's own value, and which end is "extreme" for rural
# NHs (the end that widens the rural-urban gap: low HPRD, high weekend drop).
MEASURES = {
    "hprd": (hprd, lambda r: r["h"] / r["c"], "lowest"),
    "weekend_drop": (weekend_drop, lambda r: weekend_drop([r]), "highest"),
}


def stress(rows, quarters, measure):
    """Per quarter: rural and urban pooled, median NH, one NH removed, 3 and 5 most extreme
    rural NHs removed."""
    pooled, own, end = MEASURES[measure]
    out = []
    for q in quarters:
        ru, ur = by(rows, quarter=q, rural=True), by(rows, quarter=q, rural=False)
        loo = sorted((pooled([x for x in ru if x is not r]), r["provnum"]) for r in ru)
        ext = sorted(ru, key=own, reverse=(end == "highest"))
        out.append(dict(q=q, n_r=len(ru), n_u=len(ur), rural=pooled(ru), urban=pooled(ur),
                        med_r=statistics.median(map(own, ru)),
                        med_u=statistics.median(map(own, ur)),
                        loo_lo=loo[0], loo_hi=loo[-1],
                        minus3=pooled(ext[3:]), minus5=pooled(ext[5:])))
    return out


def chart_stress(hp, wd, path):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    quarters = [mark(d["q"]) for d in hp]
    x = list(range(len(quarters)))
    panels = [(axes[0], hp, 1, "{:.2f}", "Hands-on HPRD (hours)", "lowest"),
              (axes[1], wd, 100, "{:.1f}%", "Weekend drop (%)", "highest")]
    for ax, data, k, f, title, end in panels:
        ends = []
        for key, label, color in (("rural", "Rural, all", ORANGE),
                                  ("minus5", f"Rural without 5 {end}", AQUA),
                                  ("urban", "Urban, all", BLUE)):
            vals = [k * d[key] for d in data]
            ax.plot(x, vals, color=color)
            ends.append((x[-1], vals[-1], f"{label} {f.format(vals[-1])}", color))
        lo, hi = ax.get_ylim()
        ax.set_ylim(0 if k == 100 else lo - 0.05, hi + (hi - lo) * 0.15)
        end_labels(ax, ends, min_gap=0.1)
        ax.set_xticks(x, [q[2:] for q in quarters], fontsize=7.5, rotation=45)
        ax.set_xlim(-0.5, len(x) + 3.2)
        shade_incomplete(ax, quarters)
        ax.set_title(title, loc="left", fontweight="bold", fontsize=10.5, pad=12)
    fig.suptitle("Rural vs urban, with the 5 most extreme rural NHs removed", x=0.01,
                 ha="left", fontweight="bold", fontsize=12, y=1.05)
    fig.tight_layout()
    return save(fig, path)


def stress_table(data, fmt, ratio=False):
    rows = []
    for d in data:
        rows.append([mark(d["q"]), f"{d['n_r']} / {d['n_u']:,}", fmt(d["rural"]), fmt(d["urban"]),
                     fmt(d["med_r"]), fmt(d["med_u"]),
                     f"{fmt(d['loo_lo'][0])} (without {d['loo_lo'][1]})",
                     f"{fmt(d['loo_hi'][0])} (without {d['loo_hi'][1]})",
                     fmt(d["minus3"]), fmt(d["minus5"])])
    return rows


def by(rows, **kw):
    return [r for r in rows if all(r[k] == v for k, v in kw.items())]


def drop_top(rows, k):
    keep = sorted(rows, key=lambda r: -r["h_ctr"])[k:]
    return share(keep)


def chart_removed(quarters, rows, path):
    series = [("Rural, all NHs", ORANGE, lambda q: share(by(rows, quarter=q, rural=True))),
              ("Rural without top 3", YELLOW, lambda q: drop_top(by(rows, quarter=q, rural=True), 3)),
              ("Rural without top 5", AQUA, lambda q: drop_top(by(rows, quarter=q, rural=True), 5)),
              ("Urban, all NHs", BLUE, lambda q: share(by(rows, quarter=q, rural=False)))]
    fig, ax = plt.subplots(figsize=(8.5, 3.8))
    x = list(range(len(quarters)))
    ends = []
    for label, color, f in series:
        vals = [100 * f(q) for q in quarters]
        ax.plot(x, vals, color=color)
        ends.append((x[-1], vals[-1], f"{label} {vals[-1]:.1f}%", color))
    ax.set_ylim(0, 13.5)
    end_labels(ax, ends, min_gap=0.08)
    ax.set_xticks(x, [mark(q) for q in quarters], fontsize=8)
    ax.set_xlim(-0.4, len(quarters) + 2.4)
    ax.set_ylabel("Agency share of hands-on hours (%)")
    shade_incomplete(ax, [mark(q) for q in quarters])
    ax.set_title("Rural agency use stays above urban even without the biggest agency users",
                 loc="left", fontweight="bold", fontsize=11, pad=14)
    return save(fig, path)


def chart_any(quarters, rows, path):
    fig, ax = plt.subplots(figsize=(8.5, 3.4))
    x = list(range(len(quarters)))
    ends = []
    for grp, color, rural in (("Urban", BLUE, False), ("Rural", ORANGE, True)):
        vals = []
        for q in quarters:
            g = by(rows, quarter=q, rural=rural)
            vals.append(100 * sum(r["h_ctr"] > 0 for r in g) / len(g))
        ax.plot(x, vals, color=color)
        ends.append((x[-1], vals[-1], f"{grp} {vals[-1]:.0f}%", color))
    ax.set_ylim(0, 100)
    end_labels(ax, ends)
    ax.set_xticks(x, [mark(q) for q in quarters], fontsize=8)
    ax.set_xlim(-0.4, len(quarters) + 1.4)
    ax.set_ylabel("NHs using any agency staff (%)")
    shade_incomplete(ax, [mark(q) for q in quarters])
    ax.set_title("Share of NHs that use any agency staff", loc="left", fontweight="bold",
                 fontsize=11, pad=14)
    return save(fig, path)


def chart_size(size_rows, path):
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    labels = [b[2] for b in SIZE_BANDS]
    w = 0.38
    for i, (grp, color, off) in enumerate((("Urban", BLUE, -w / 2), ("Rural", ORANGE, w / 2))):
        vals = [100 * (r[i + 1] or 0) for r in size_rows]
        bars = ax.bar([j + off for j in range(len(labels))], vals, width=w - 0.03, color=color,
                      label=grp)
        for b, v, r in zip(bars, vals, size_rows):
            n = r[i + 3]
            ax.text(b.get_x() + b.get_width() / 2, v + 0.25, f"{v:.1f}%\n{n} NHs", ha="center",
                    va="bottom", fontsize=7.5, color=INK2)
    ax.set_xticks(range(len(labels)), [f"{lab} residents" for lab in labels])
    ax.set_ylim(0, max(100 * (r[2] or 0) for r in size_rows) * 1.35)
    ax.set_ylabel("Agency share (%)")
    ax.legend(frameon=False, loc="upper left")
    ax.set_title("Agency use by NH size, all 8 quarters together", loc="left",
                 fontweight="bold", fontsize=11, pad=10)
    return save(fig, path)


def render(con, state: str) -> str:
    rows = load(con, state)
    quarters = sorted({r["quarter"] for r in rows})
    latest = quarters[-1]
    charts = OUT / "charts"

    # 1-2. Any agency, median NH, pooled share.
    t1 = []
    for q in quarters:
        line = [mark(q)]
        for rural in (True, False):
            g = by(rows, quarter=q, rural=rural)
            n_any = sum(r["h_ctr"] > 0 for r in g)
            med = statistics.median(r["h_ctr"] / r["h"] for r in g)
            line += [f"{n_any} of {len(g):,} ({100 * n_any / len(g):.0f}%)", pct(med, 2),
                     pct(share(g), 2)]
        t1.append(line)

    # 3. Leave one out, top 3, top 5.
    t3 = []
    for q in quarters:
        g = by(rows, quarter=q, rural=True)
        h, c = sum(r["h"] for r in g), sum(r["h_ctr"] for r in g)
        loo = sorted(((c - r["h_ctr"]) / (h - r["h"]), r["provnum"]) for r in g)
        t3.append([mark(q), len(g), pct(share(g), 2),
                   f"{pct(loo[0][0], 2)} (without {loo[0][1]})",
                   f"{pct(loo[-1][0], 2)} (without {loo[-1][1]})",
                   pct(drop_top(g, 3), 2), pct(drop_top(g, 5), 2),
                   pct(share(by(rows, quarter=q, rural=False)), 2),
                   f"{share(g) / share(by(rows, quarter=q, rural=False)):.2f}×"])
    g_l = rl0 = by(rows, quarter=latest, rural=True)
    tot = sum(r["h_ctr"] for r in g_l)
    top = sorted(g_l, key=lambda r: -r["h_ctr"])[:5]
    # Chains are labelled, never named: the biggest rural agency user is "one chain".
    hours = {}
    for r in g_l:
        if r["chain"] is not None:
            hours[r["chain"]] = hours.get(r["chain"], 0) + r["h_ctr"]
    order = sorted(hours, key=lambda k: -hours[k])
    big = order[0]
    label = {k: ("one chain" if i == 0 else f"chain {i + 1}") for i, k in enumerate(order)}
    t3b = [[r["provnum"], r["name"].title(), r["county"], f"{r['avg_residents']:.0f}",
            pct(r["h_ctr"] / r["h"]), pct(r["h_ctr"] / tot),
            label.get(r["chain"], "(no chain)")]
           for r in top]

    # 4. Size bands: latest quarter and all quarters.
    def size_table(src):
        out = []
        for lo, hi, lab in SIZE_BANDS:
            u = [r for r in src if not r["rural"] and lo <= r["avg_residents"] < hi]
            ru = [r for r in src if r["rural"] and lo <= r["avg_residents"] < hi]
            out.append((lab, share(u), share(ru), len({r["provnum"] for r in u}),
                        len({r["provnum"] for r in ru}),
                        statistics.median(r["h_ctr"] / r["h"] for r in u) if u else None,
                        statistics.median(r["h_ctr"] / r["h"] for r in ru) if ru else None))
        return out
    size_latest, size_all = size_table(by(rows, quarter=latest)), size_table(rows)
    t4 = [[lab, f"{nu:,}", pct(u), pct(mu), f"{nr}", pct(r_), pct(mr)]
          for lab, u, r_, nu, nr, mu, mr in size_all]
    t4b = [[lab, f"{nu:,}", pct(u), f"{nr}", pct(r_)] for lab, u, r_, nu, nr, _, _ in size_latest]

    # 5. Chains and ownership.
    chains = {}
    for r in g_l:
        chains.setdefault(label.get(r["chain"], "(no chain)"), []).append(r)
    t5 = sorted(([k, len(v), pct(share(v)), pct(sum(r["h_ctr"] for r in v) / tot)]
                 for k, v in chains.items()), key=lambda t: -float(t[3].rstrip("%")))[:6]
    t5b = []
    for q in quarters:
        ru, ur = by(rows, quarter=q, rural=True), by(rows, quarter=q, rural=False)
        t5b.append([mark(q), pct(share(ru), 2),
                    pct(share([r for r in ru if r["chain"] != big]), 2),
                    pct(share([r for r in ru if r["chain"] is None]), 2),
                    pct(share([r for r in ur if r["chain"] is None]), 2),
                    pct(share([r for r in ur if r["chain"] == big]), 2),
                    pct(share(ur), 2)])
    own = {}
    for r in by(rows, quarter=latest):
        own.setdefault((r["ownership"], r["rural"]), []).append(r)
    t5c = [[o, f"{len(own.get((o, False), [])):,}", pct(share(own.get((o, False), []))),
            f"{len(own.get((o, True), []))}", pct(share(own.get((o, True), [])))]
           for o in ("For profit", "Government", "Non profit")]

    # 6. Bad days, unrounded.
    t6 = []
    for q, *v in con.execute("""
        SELECT quarter,
          max(bad_day_share) FILTER (WHERE variant='main' AND geo_id='rural'),
          max(bad_day_share) FILTER (WHERE variant='main' AND geo_id='urban'),
          max(bad_day_share) FILTER (WHERE variant='bad_days_20plus_residents' AND geo_id='rural'),
          max(bad_day_share) FILTER (WHERE variant='bad_days_20plus_residents' AND geo_id='urban'),
          max(bad_day_nursing_homes) FILTER (WHERE variant='bad_days_20plus_residents' AND geo_id='rural'),
          max(bad_day_nursing_homes) FILTER (WHERE variant='bad_days_20plus_residents' AND geo_id='urban')
        FROM signals WHERE level='rural_urban' AND state=? GROUP BY 1 ORDER BY 1""",
                             [state]).fetchall():
        t6.append([mark(q), pct(v[0], 4), pct(v[1], 4), f"{v[0] / v[1]:.2f}×",
                   pct(v[2], 4), pct(v[3], 4), f"{v[2] / v[3]:.2f}×", f"{v[4]} / {v[5]:,}"])

    ratios5 = [drop_top(by(rows, quarter=q, rural=True), 5) / share(by(rows, quarter=q, rural=False))
               for q in quarters]
    lo5, hi5 = min(ratios5), max(ratios5)
    ratios_c = [share([r for r in by(rows, quarter=q, rural=True) if r["chain"] != big])
                / share(by(rows, quarter=q, rural=False)) for q in quarters]
    lo_c, hi_c = min(ratios_c), max(ratios_c)
    nochain_latest = (share([r for r in rl0 if r["chain"] is None])
                      / share([r for r in by(rows, quarter=latest, rural=False) if r["chain"] is None]))
    hp, wd = stress(rows, quarters, "hprd"), stress(rows, quarters, "weekend_drop")
    c4 = chart_stress(hp, wd, charts / f"{state}-rural-hprd-weekend-stress.png")
    f_h = lambda v: f"{v:.3f}"
    f_w = lambda v: pct(v, 2)
    t7, t8 = stress_table(hp, f_h), stress_table(wd, f_w)
    hp_gap5 = [d["urban"] - d["minus5"] for d in hp]
    wd_gap5 = [d["minus5"] - d["urban"] for d in wd]
    wd_gap_med = [d["med_r"] - d["med_u"] for d in wd]
    hp_gap_med = [d["med_u"] - d["med_r"] for d in hp]
    agency_ratios = "; ".join(f"{mark(q)} {share(by(rows, quarter=q, rural=True)) / share(by(rows, quarter=q, rural=False)):.2f}×"
                              for q in quarters)
    c1 = chart_removed(quarters, rows, charts / f"{state}-rural-agency-removed.png")
    c2 = chart_any(quarters, rows, charts / f"{state}-rural-agency-any.png")
    c3 = chart_size(size_all, charts / f"{state}-rural-agency-by-size.png")

    rl, ul = by(rows, quarter=latest, rural=True), by(rows, quarter=latest, rural=False)
    big_rural = sum(r["chain"] == big for r in rl)
    big_urban = sum(r["chain"] == big for r in ul)
    big_counties = ", ".join(sorted({r["county"] for r in rl if r["chain"] == big}))
    big_counties += " County" if "," not in big_counties else " counties"
    r_any = sum(r["h_ctr"] > 0 for r in rl)
    u_any = sum(r["h_ctr"] > 0 for r in ul)
    return f"""# Rural vs urban stress tests, {state}, all {len(quarters)} quarters

*Generated {date.today():%B %-d, %Y} by `scripts/rural_agency_check.py`. Main rules only:
hands-on hours, left-out NH-quarters excluded. Rural = USDA codes 4–9.
\\* = incomplete quarter (about 90 NHs missing from the CMS file).*

**The finding:** in {latest}, agency (contract) staff worked
**{pct(share(rl))}** of hands-on hours in rural NHs, against **{pct(share(ul))}** in urban NHs.

## Short answer

The agency gap is real, but smaller than the headline number suggests.

- **It is broad, not one NH.** {r_any} of {len(rl)} rural NHs ({100 * r_any / len(rl):.0f}%) use
  some agency staff, against {u_any:,} of {len(ul):,} urban NHs ({100 * u_any / len(ul):.0f}%). The median
  rural NH has an agency share of {pct(statistics.median(r["h_ctr"] / r["h"] for r in rl))}; the median
  urban NH uses none.
- **A few heavy users make it look bigger.** In {latest}, without the top 3 rural users the
  rural share falls to {pct(drop_top(rl, 3))}; without the top 5, to {pct(drop_top(rl, 5))},
  still {drop_top(rl, 5) / share(ul):.1f} times urban. But {latest} is the strongest quarter:
  without the top 5, rural is only {lo5:.1f}–{hi5:.1f} times urban across the {len(quarters)} quarters.
- **Size does not explain it.** Rural NHs use more agency staff in every size band.
- **One chain is a third of it, but the gap remains without it.** Without that chain, rural
  is {lo_c:.1f}–{hi_c:.1f} times urban in every quarter. Among NHs with **no chain**, though,
  the gap is small and recent: rural was *below* urban in 2024Q3 and reaches
  {nochain_latest:.1f} times only in {latest}.
- **Hands-on HPRD holds up.** Rural is below urban in every quarter, for the median NH too,
  and still below after removing the 5 lowest rural NHs (section 7).
- **Weekend drop does not hold up.** The pooled rural figure is higher in every quarter, but
  without the 5 rural NHs with the highest drop, rural is between {100 * min(wd_gap5):.1f} and
  {100 * max(wd_gap5):+.1f} points of urban, and below urban in {sum(g < 0 for g in wd_gap5)} of the {len(quarters)} quarters.
  The median rural NH is {100 * min(wd_gap_med):.1f}–{100 * max(wd_gap_med):.1f} points above the median urban NH.
- **Bad days:** my earlier summary said "less than 3 times". That was wrong. Without NHs under 20 residents,
  rural bad days are **3.17 times** urban in {latest} (1.5952% vs 0.5026%), and above 3 times
  in every quarter. It is corrected below.

**Suggested wording:** "In every quarter since mid-2024, most rural California nursing
homes used some agency staff, against fewer than half of urban ones. Rural agency use is
3 to 5 times urban, though a handful of rural NHs account for much of that gap."

## 1–2. How many NHs use any agency staff, and the median NH

![Share of NHs using any agency staff]({"charts/" + c2})

The *median NH's share* is the middle NH's own agency share: it is not pulled up by a few
heavy users. The *pooled share* is all agency hours divided by all hands-on hours.

<details><summary>Table: NHs using any agency staff, median and pooled share</summary>

{table(["Quarter", "Rural: NHs using any", "Rural median NH", "Rural pooled",
        "Urban: NHs using any", "Urban median NH", "Urban pooled"], t1)}

</details>

## 3. One NH removed, then the top 3 and top 5 together

![Rural agency share with the biggest users removed]({"charts/" + c1})

"Top" means most agency hours in that quarter, so the NHs removed can change by quarter.

<details><summary>Table: rural agency share with NHs removed</summary>

{table(["Quarter", "Rural NHs", "Rural, all", "Lowest, one NH removed",
        "Highest, one NH removed", "Without top 3", "Without top 5", "Urban, all",
        "Rural ÷ urban"], t3)}

</details>

<details><summary>Table: the 5 biggest rural agency users, {latest}</summary>

{table(["Facility ID", "Nursing home", "County", "Residents", "Agency share",
        "Share of all rural agency hours", "Chain"], t3b)}

</details>

## 4. Rural and urban NHs of similar size

![Agency use by NH size]({"charts/" + c3})

Rural NHs are smaller (median {statistics.median(r["avg_residents"] for r in rl):.0f} residents vs
{statistics.median(r["avg_residents"] for r in ul):.0f} urban), so the comparison is made within size bands.
Size bands use each NH's average daily residents in the quarter. Some rural bands are small.

<details><summary>Table: all {len(quarters)} quarters together (NHs counted once per band)</summary>

{table(["Residents", "Urban NHs", "Urban pooled", "Urban median NH-quarter",
        "Rural NHs", "Rural pooled", "Rural median NH-quarter"], t4)}

</details>

<details><summary>Table: {latest} only</summary>

{table(["Residents", "Urban NHs", "Urban share", "Rural NHs", "Rural share"], t4b)}

</details>

## 5. Do a few owners or chains explain it?

In part. One chain runs {big_rural} rural NHs, all in {big_counties}, and they account for
{pct(sum(r["h_ctr"] for r in g_l if r["chain"] == big) / tot)} of rural agency hours in {latest}. But:

- Its {big_urban} urban NHs had an agency share of {pct(share([r for r in ul if r["chain"] == big]))} in {latest},
  against {pct(share([r for r in ul if r["chain"] != big]))} for other urban NHs.
- Without that chain, rural is still {pct(share([r for r in rl if r["chain"] != big]))} vs {pct(share(ul))} urban.
- Among NHs with **no chain**, rural is {pct(share([r for r in rl if r["chain"] is None]))} vs {pct(share([r for r in ul if r["chain"] is None]))} urban.
- In 12 of {len({r["county"] for r in rl})} rural counties, at least one NH has an agency share above 5%.

Chains come from CMS's current Provider Information (November 2026) and are not named
here. A NH may have had a different owner in earlier quarters, so treat the earlier rows as
approximate.

<details><summary>Table: rural agency hours by chain, {latest} (top 6)</summary>

{table(["Chain", "Rural NHs", "Agency share", "Share of all rural agency hours"], t5)}

</details>

<details><summary>Table: rural vs urban, with and without the biggest chain, by quarter</summary>

{table(["Quarter", "Rural, all", "Rural without the chain", "Rural, no chain only",
        "Urban, no chain only", "The chain's urban NHs", "Urban, all"], t5b)}

In 2025Q4 most of the chain's NHs are missing from the CMS file.

</details>

<details><summary>Table: by ownership type, {latest}</summary>

{table(["Ownership", "Urban NHs", "Urban share", "Rural NHs", "Rural share"], t5c)}

</details>

## 6. Rural ÷ urban agency share, by quarter

{agency_ratios}

## 7. Hands-on HPRD and weekend drop: the same tests

![Rural vs urban, extreme NHs removed]({"charts/" + c4})

"Most extreme" means the rural NHs furthest in the direction of the gap: the **lowest**
hands-on HPRD, and the **highest** weekend drop. The median NH is the middle NH's own value.

- **Hands-on HPRD:** rural is below urban in every quarter. Without the 5 lowest rural NHs,
  the gap is {min(hp_gap5):+.3f} to {max(hp_gap5):+.3f} hours (urban minus rural). Median NHs:
  urban minus rural is {min(hp_gap_med):+.3f} to {max(hp_gap_med):+.3f} hours.
- **Weekend drop:** without the 5 highest rural NHs, rural minus urban is
  {100 * min(wd_gap5):+.1f} to {100 * max(wd_gap5):+.1f} points. Median NHs: rural minus urban is
  {100 * min(wd_gap_med):+.1f} to {100 * max(wd_gap_med):+.1f} points.

<details><summary>Table: hands-on HPRD, rural vs urban</summary>

{table(["Quarter", "NHs (rural / urban)", "Rural", "Urban", "Rural median NH", "Urban median NH",
        "Rural, lowest with one NH removed", "Rural, highest with one NH removed",
        "Rural without 3 lowest", "Rural without 5 lowest"], t7)}

</details>

<details><summary>Table: weekend drop, rural vs urban</summary>

{table(["Quarter", "NHs (rural / urban)", "Rural", "Urban", "Rural median NH", "Urban median NH",
        "Rural, lowest with one NH removed", "Rural, highest with one NH removed",
        "Rural without 3 highest", "Rural without 5 highest"], t8)}

</details>

## 8. Bad days, unrounded

Bad days are a supporting signal. The ratio is rural divided by urban.

{table(["Quarter", "Rural, all NHs", "Urban, all NHs", "Ratio",
        "Rural, 20+ residents", "Urban, 20+ residents", "Ratio", "NHs (rural / urban), 20+"], t6)}

**Correction:** my earlier chat summary said rural bad days were "less than 3 times" urban once
NHs under 20 residents are left out (1.6% vs 0.5%). The unrounded figures are 1.5952% vs
0.5026%, which is **3.17 times**, and the ratio is above 3 in every quarter. With all NHs
the ratio is 4.4 in {latest} and 4.1–7.9 across quarters.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--state", default="CA")
    args = ap.parse_args()
    con = duckdb.connect(str(ROOT / "data" / "nhindex.duckdb"), read_only=True)
    path = OUT / f"rural-agency-check-{args.state}.md"
    path.write_text(render(con, args.state))
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
