"""Signals report: Markdown with charts (PNG) for one state.

Leads with weekend drop. Agency use is also ranked. Bad days and HPRD trend
are supporting signals: their values are shown, but counties are not ranked
on them. Every figure carries its number of nursing homes (NHs).
"""

from __future__ import annotations

import csv
import statistics
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .signals import (BAD_DAY_RATIO, INCOMPLETE_QUARTERS, MIN_HOMES_SHOWN,  # noqa: E402
                      MISSING_LIMIT, PARTIAL_DAY_RATIO)

TOP = 10

# Colours: the validated default palette of the dataviz method (light mode).
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
INK, INK2, GRID, AXIS, BAND = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#f4f4f4"
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

plt.rcParams.update({
    "font.family": ["Arial", "Helvetica", "DejaVu Sans"], "font.size": 10,
    "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.edgecolor": AXIS, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "lines.linewidth": 2, "lines.markersize": 6, "figure.dpi": 150, "savefig.bbox": "tight",
})


# --------------------------------------------------------------------------- helpers

def pct(v, d=1):
    return "" if v is None else f"{100 * v:.{d}f}%"


def signed_pct(v, d=1):
    if v is None:
        return ""
    s = f"{100 * v:+.{d}f}%"
    return "0.0%" if s in ("+0.0%", "-0.0%") else s


def table(headers, rows) -> str:
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---:" if i else "---" for i in range(len(headers))) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out) + "\n"


def fetch(con, sql, params=()):
    cur = con.execute(sql, list(params))
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def ranks(values: dict) -> dict:
    """Rank 1 = highest value. Ties share the average rank."""
    items = sorted(((v, k) for k, v in values.items() if v is not None), key=lambda x: -x[0])
    out, i = {}, 0
    while i < len(items):
        j = i
        while j + 1 < len(items) and items[j + 1][0] == items[i][0]:
            j += 1
        for k in range(i, j + 1):
            out[items[k][1]] = (i + j) / 2 + 1
        i = j + 1
    return out


def spearman(a: dict, b: dict):
    keys = [k for k in a if k in b and a[k] is not None and b[k] is not None]
    n = len(keys)
    if n < 3:
        return None, n
    ra, rb = ranks({k: a[k] for k in keys}), ranks({k: b[k] for k in keys})
    ma, mb = sum(ra.values()) / n, sum(rb.values()) / n
    cov = sum((ra[k] - ma) * (rb[k] - mb) for k in keys)
    va = sum((ra[k] - ma) ** 2 for k in keys) ** 0.5
    vb = sum((rb[k] - mb) ** 2 for k in keys) ** 0.5
    return (cov / (va * vb) if va and vb else None), n


def mark(q):
    return f"{q}*" if q in INCOMPLETE_QUARTERS else q


def shade_incomplete(ax, quarters):
    for q in INCOMPLETE_QUARTERS:
        q_marked = mark(q)
        for name in (q, q_marked):
            if name in quarters:
                i = quarters.index(name)
                ax.axvspan(i - 0.5, i + 0.5, color=BAND, zorder=0)
                ax.text(i, ax.get_ylim()[1], "incomplete", ha="center", va="bottom",
                        fontsize=8, color=INK2)
                break


def end_labels(ax, items, min_gap=0.075):
    """Dot plus a bold label at each line end. Labels closer than `min_gap` (a share of
    the y range) are pushed apart so they never overlap."""
    lo, hi = ax.get_ylim()
    gap = (hi - lo) * min_gap
    items = sorted(items, key=lambda t: t[1])
    placed = []
    for x, y, text, color in items:
        ly = y if not placed or y - placed[-1] >= gap else placed[-1] + gap
        placed.append(ly)
        ax.plot([x], [y], "o", color=color, markersize=6, zorder=3)
        ax.annotate(text, (x, y), xytext=(x + 0.15, ly), textcoords="data", va="center",
                    fontsize=9, color=INK, fontweight="bold")


def save(fig, path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path.name


# --------------------------------------------------------------------------- analyses

def leave_one_out(con, state: str, quarter: str, counties: list[str]) -> list[dict]:
    """For each county: weekend drop with each NH removed in turn (lowest, highest),
    and the weekend drop of the median NH."""
    out = []
    for g in counties:
        nhs = fetch(con, """
            SELECT provnum, h_wd, c_wd, h_we, c_we FROM home_quarter_signals
            WHERE variant = 'main' AND included AND state = ? AND quarter = ?
              AND county_name = ? AND c_wd > 0 AND c_we > 0""", [state, quarter, g])
        H_wd, C_wd = sum(r["h_wd"] for r in nhs), sum(r["c_wd"] for r in nhs)
        H_we, C_we = sum(r["h_we"] for r in nhs), sum(r["c_we"] for r in nhs)
        full = 1 - (H_we / C_we) / (H_wd / C_wd)
        drops = []
        for r in nhs:
            wd = (H_wd - r["h_wd"]) / (C_wd - r["c_wd"])
            we = (H_we - r["h_we"]) / (C_we - r["c_we"])
            drops.append((1 - we / wd, r["provnum"]))
        own = [1 - (r["h_we"] / r["c_we"]) / (r["h_wd"] / r["c_wd"]) for r in nhs]
        lo, hi = min(drops), max(drops)
        out.append({"county": g, "nursing_homes": len(nhs), "drop": full,
                    "low": lo[0], "low_without": lo[1], "high": hi[0], "high_without": hi[1],
                    "median_nh": statistics.median(own)})
    return out


# --------------------------------------------------------------------------- charts

def chart_county_drop(rows, top_loo, path):
    rows = sorted(rows, key=lambda r: r["weekend_drop"])
    fig, ax = plt.subplots(figsize=(7.5, 0.24 * len(rows) + 1.2))
    y = range(len(rows))
    ax.barh(y, [100 * r["weekend_drop"] for r in rows], height=0.7, color=BLUE)
    loo = {r["county"]: r for r in top_loo}
    for i, r in enumerate(rows):
        g = r["geo_name"]
        if g in loo:
            ax.plot([100 * loo[g]["low"], 100 * loo[g]["high"]], [i, i], color=INK, lw=1.5)
        ax.text(100 * max(r["weekend_drop"], loo[g]["high"] if g in loo else 0) + 0.3, i,
                f"{pct(r['weekend_drop'])}  ({r['nursing_homes']} NHs)",
                va="center", fontsize=8, color=INK2)
    ax.set_yticks(list(y), [r["geo_name"] for r in rows], fontsize=8.5)
    ax.set_xlabel("Weekend drop in hands-on nurse hours per resident day (%)")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(100 * r["weekend_drop"] for r in rows) * 1.35)
    ax.set_title("Weekend drop by county", loc="left", fontweight="bold", fontsize=12, pad=16)
    ax.text(0, 1.0, "Black line on the top 10: lowest to highest result when one nursing "
            "home is removed at a time", transform=ax.transAxes, fontsize=8, color=INK2,
            va="bottom")
    return save(fig, path)


def chart_top10(top_loo, path):
    rows = list(reversed(top_loo))
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    for i, r in enumerate(rows):
        ax.plot([100 * r["low"], 100 * r["high"]], [i, i], color=AXIS, lw=6,
                solid_capstyle="round", zorder=1)
        ax.plot(100 * r["drop"], i, "o", color=BLUE, markersize=9, zorder=3)
        ax.plot(100 * r["median_nh"], i, "D", color="white", markeredgecolor=INK,
                markersize=7, zorder=3)
    ax.set_yticks(range(len(rows)),
                  [f"{r['county']} ({r['nursing_homes']} NHs)" for r in rows], fontsize=9)
    ax.set_xlabel("Weekend drop (%)")
    ax.grid(axis="y", visible=False)
    ax.set_title("Top 10 counties: how much one nursing home matters", loc="left",
                 fontweight="bold", fontsize=12)
    ax.plot([], [], "o", color=BLUE, markersize=9, label="County weekend drop")
    ax.plot([], [], color=AXIS, lw=6, label="Range with one NH removed")
    ax.plot([], [], "D", color="white", markeredgecolor=INK, markersize=7,
            label="Median nursing home's own drop")
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.13), ncol=3, frameon=False,
              fontsize=8.5)
    return save(fig, path)


def chart_lines(quarters, series, path, title, ylabel, fmt=lambda v: f"{v:.1f}%"):
    """series: list of (label, values, colour)."""
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    x = range(len(quarters))
    ends = []
    for label, vals, color in series:
        pts = [(i, v) for i, v in zip(x, vals) if v is not None]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color=color)
        ax.plot([p[0] for p in pts], [p[1] for p in pts], "o", color=color, markersize=4)
        ends.append((pts[-1][0], pts[-1][1], f"{label} {fmt(pts[-1][1])}", color))
    ax.set_xticks(list(x), quarters, fontsize=8.5)
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, ax.get_ylim()[1] * 1.12)
    end_labels(ax, ends)
    ax.set_xlim(-0.5, len(quarters) + 1.8)
    shade_incomplete(ax, quarters)
    ax.set_title(title, loc="left", fontweight="bold", fontsize=12, pad=14)
    return save(fig, path)


def chart_rural_urban(quarters, ru, path):
    panels = [("agency_share", "Agency use (%)", 100, "{:.1f}%"),
              ("weekend_drop", "Weekend drop (%)", 100, "{:.1f}%"),
              ("hands_on_hprd", "Hands-on HPRD (hours)", 1, "{:.2f}")]
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4))
    x = list(range(len(quarters)))
    for ax, (col, title, k, f) in zip(axes, panels):
        ends = []
        for grp, color in (("urban", BLUE), ("rural", ORANGE)):
            vals = [ru.get((q, grp), {}).get(col) for q in quarters]
            vals = [None if v is None else k * v for v in vals]
            ax.plot(x, vals, color=color)
            ends.append((x[-1], vals[-1], f"{grp.title()} {f.format(vals[-1])}", color))
        ax.set_xticks(x, [q[2:] for q in quarters], fontsize=7.5, rotation=45)
        ax.set_ylim(0, ax.get_ylim()[1] * 1.15)
        end_labels(ax, ends)
        ax.set_xlim(-0.5, len(quarters) + 2.6)
        shade_incomplete(ax, quarters)
        ax.set_title(title, loc="left", fontweight="bold", fontsize=10.5, pad=12)
    n_r = ru[(quarters[-1], "rural")]["nursing_homes"]
    n_u = ru[(quarters[-1], "urban")]["nursing_homes"]
    fig.suptitle(f"Rural ({n_r} NHs) and urban ({n_u:,} NHs) counties, {quarters[-1]}",
                 x=0.01, ha="left", fontweight="bold", fontsize=12, y=1.06)
    fig.tight_layout()
    return save(fig, path)


def chart_stability(pairs, stab, path):
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    x = list(range(len(pairs)))
    styles = [("Weekend drop", BLUE, "-"), ("Agency use", AQUA, "-"),
              ("Bad days", ORANGE, "--"), ("HPRD trend", YELLOW, "--")]
    ends = []
    for label, color, ls in styles:
        vals = [stab.get((label, p)) for p in pairs]
        pts = [(i, v) for i, v in zip(x, vals) if v is not None]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color=color, ls=ls)
        ends.append((pts[-1][0], pts[-1][1], f"{label} {pts[-1][1]:.2f}", color))
    ax.set_ylim(0, 1.05)
    end_labels(ax, ends)
    ax.axhline(0.8, color=INK2, lw=0.8, ls=":")
    ax.text(-0.4, 0.81, "0.8: mostly the same order", fontsize=8, color=INK2, va="bottom")
    ax.set_xticks(x, [p.replace(" → ", "→\n") for p in pairs], fontsize=7.5)
    ax.set_ylim(0, 1.05)
    ax.set_xlim(-0.5, len(pairs) + 1.6)
    ax.set_ylabel("Rank correlation")
    ax.set_title("Does the county order hold from one quarter to the next?", loc="left",
                 fontweight="bold", fontsize=12)
    return save(fig, path)


def chart_rank_heatmap(quarters, hist, order, path):
    fig, ax = plt.subplots(figsize=(7.5, 0.24 * len(order) + 1.2))
    n_max = max(v for g in order for v in hist[g].values())
    for i, g in enumerate(order):
        for j, q in enumerate(quarters):
            r = hist[g].get(q)
            if r is None:
                continue
            step = min(int((n_max - r) / n_max * len(SEQ)), len(SEQ) - 1)
            ax.add_patch(plt.Rectangle((j - 0.48, i - 0.46), 0.96, 0.92, color=SEQ[step]))
            ax.text(j, i, f"{r:g}", ha="center", va="center", fontsize=7,
                    color="white" if step >= 4 else INK)
    ax.set_xlim(-0.5, len(quarters) - 0.5)
    ax.set_ylim(len(order) - 0.5, -0.5)
    ax.set_xticks(range(len(quarters)), [mark(q) for q in quarters], fontsize=8)
    ax.set_yticks(range(len(order)), order, fontsize=8)
    ax.xaxis.tick_top()
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("Weekend-drop rank of each county (1 = largest drop; darker = higher)",
                 loc="left", fontweight="bold", fontsize=11, pad=24)
    return save(fig, path)


def chart_paired(rows, a_label, b_label, path, title):
    """Dumbbell per county: value a (blue) and value b (orange), named in the legend."""
    rows = list(reversed(rows))
    fig, ax = plt.subplots(figsize=(7.5, 0.24 * len(rows) + 1.4))
    for i, (g, a, b) in enumerate(rows):
        if a is None or b is None:
            continue
        ax.plot([100 * a, 100 * b], [i, i], color=AXIS, lw=1.5, zorder=1)
        ax.plot(100 * a, i, "o", color=BLUE, markersize=6, zorder=3)
        ax.plot(100 * b, i, "o", color=ORANGE, markersize=6, zorder=3)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows], fontsize=8)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Bad days (% of counted days)")
    ax.plot([], [], "o", color=BLUE, label=a_label)
    ax.plot([], [], "o", color=ORANGE, label=b_label)
    ax.legend(loc="lower right", frameon=False, fontsize=8.5)
    ax.set_title(title, loc="left", fontweight="bold", fontsize=11)
    return save(fig, path)


# --------------------------------------------------------------------------- report

def render(con, state: str, out_dir: Path) -> str:
    charts = out_dir / "charts"
    quarters = [q for (q,) in con.execute("SELECT DISTINCT quarter FROM signals ORDER BY 1")
                .fetchall()]
    latest = quarters[-1]

    def sig(level, variant="main"):
        return fetch(con, "SELECT * FROM signals WHERE level = ? AND variant = ? AND state = ? "
                          "ORDER BY quarter, geo_name", [level, variant, state])

    st = sig("state")
    st_latest = st[-1]
    all_cty = sig("county")
    cty = [r for r in all_cty if r["quarter"] == latest]
    shown = sorted((r for r in cty if r["shown"]), key=lambda r: -r["weekend_drop"])
    hidden = sorted((r["geo_name"], r["nursing_homes"]) for r in cty if not r["shown"])
    wd_rank = ranks({r["geo_name"]: r["weekend_drop"] for r in shown})
    ag_rank = ranks({r["geo_name"]: r["agency_share"] for r in shown})
    top = [r["geo_name"] for r in shown[:TOP]]
    loo = leave_one_out(con, state, latest, top)

    # ---- charts
    c_county = chart_county_drop(shown, loo, charts / f"{state}-weekend-drop-by-county.png")
    c_top = chart_top10(loo, charts / f"{state}-top10-one-nh-removed.png")
    c_staff = chart_lines(
        [mark(q) for q in quarters],
        [("All nurse staff", [100 * r["weekend_drop_all_staff"] for r in st], ORANGE),
         ("Hands-on only", [100 * r["weekend_drop"] for r in st], BLUE)],
        charts / f"{state}-weekend-drop-all-staff-vs-hands-on.png",
        f"{state} weekend drop: all nurse staff vs hands-on only", "Weekend drop (%)")
    ru = {(r["quarter"], r["geo_id"]): r for r in sig("rural_urban")}
    c_ru = chart_rural_urban(quarters, ru, charts / f"{state}-rural-vs-urban.png") if ru else None

    # ---- stability
    pairs, stab, change_rows = [], {}, []
    by_q = {q: [r for r in all_cty if r["quarter"] == q and r["shown"]] for q in quarters}
    for q0, q1 in zip(quarters, quarters[1:]):
        p = f"{mark(q0)} → {mark(q1)}"
        pairs.append(p)
        for col, label, sign in (("weekend_drop", "Weekend drop", 1),
                                 ("agency_share", "Agency use", 1),
                                 ("bad_day_share", "Bad days", 1),
                                 ("hprd_trend", "HPRD trend", -1)):
            a = {r["geo_name"]: sign * r[col] for r in by_q[q0] if r[col] is not None}
            b = {r["geo_name"]: sign * r[col] for r in by_q[q1] if r[col] is not None}
            rho, n = spearman(a, b)
            if rho is None:
                continue
            stab[(label, p)] = rho
            if label in ("Weekend drop", "Agency use"):
                ra, rb = ranks(a), ranks(b)
                common = [k for k in ra if k in rb]
                moves = sorted(abs(ra[k] - rb[k]) for k in common)
                kept = len({k for k in common if ra[k] <= TOP}
                           & {k for k in common if rb[k] <= TOP})
                change_rows.append([label, p, n, f"{rho:.2f}",
                                    f"{statistics.median(moves):g}", f"{max(moves):g}",
                                    f"{kept} of {TOP}"])
    c_stab = chart_stability(pairs, stab, charts / f"{state}-ranking-stability.png")
    hist = {}
    for q in quarters:
        for g, rv in ranks({r["geo_name"]: r["weekend_drop"] for r in by_q[q]}).items():
            hist.setdefault(g, {})[q] = rv
    order = sorted(hist, key=lambda g: hist[g].get(latest, 999))
    c_heat = chart_rank_heatmap(quarters, hist, order, charts / f"{state}-weekend-drop-ranks.png")

    # ---- bad-day checks (latest quarter)
    def variant_map(variant):
        return {r["geo_name"]: r for r in sig("county", variant)
                if r["quarter"] == latest and r["shown"]}
    main_map = variant_map("main")
    split = variant_map("bad_days_split")
    big = variant_map("bad_days_20plus_residents")
    nopart = variant_map("without_partial_days")
    bd_order = sorted(shown, key=lambda r: -(r["bad_day_share"] or 0))
    c_split = chart_paired([(r["geo_name"], r["bad_day_share"],
                             split.get(r["geo_name"], {}).get("bad_day_share")) for r in bd_order],
                           "Main rule (all-day average)",
                           "Side check (weekday / weekend averages)",
                           charts / f"{state}-bad-days-main-vs-side-check.png",
                           f"Bad days by county, {latest}: main rule vs side check")
    c_small = chart_paired([(r["geo_name"], r["bad_day_share"],
                             big.get(r["geo_name"], {}).get("bad_day_share")) for r in bd_order],
                           "All nursing homes", "Without NHs under 20 residents",
                           charts / f"{state}-bad-days-without-small-nhs.png",
                           f"Bad days by county, {latest}: with and without small NHs")
    rho_split, _ = spearman({g: r["bad_day_share"] for g, r in main_map.items()},
                            {g: r["bad_day_share"] for g, r in split.items()})
    rho_small, _ = spearman({g: r["bad_day_share"] for g, r in main_map.items()},
                            {g: r["bad_day_share"] for g, r in big.items()})
    small_nhs = fetch(con, """SELECT count(*) AS n FROM home_quarter_signals
        WHERE variant = 'main' AND quarter = ? AND included AND avg_residents < 20
          AND state = ?""", [latest, state])[0]["n"]

    # ---- left out
    lo = fetch(con, """SELECT county_name, quarter, count(*) AS n FROM home_quarter_signals
        WHERE variant = 'main' AND NOT included AND state = ? GROUP BY ALL ORDER BY 1, 2""",
               [state])
    lo_by = {}
    for r in lo:
        lo_by.setdefault(r["county_name"], {})[r["quarter"]] = r["n"]
    lo_rows = [[g] + [lo_by[g].get(q, "") for q in quarters] + [sum(lo_by[g].values())]
               for g in sorted(lo_by)]
    reasons = fetch(con, """SELECT quarter, left_out_reason, count(*) AS n
        FROM home_quarter_signals WHERE variant = 'main' AND NOT included AND state = ?
        GROUP BY ALL ORDER BY 1, 2""", [state])
    reason_by = {}
    for r in reasons:
        reason_by.setdefault(r["left_out_reason"], {})[r["quarter"]] = r["n"]
    reason_rows = [[k.capitalize()] + [reason_by[k].get(q, "") for q in quarters]
                   + [sum(reason_by[k].values())] for k in sorted(reason_by)]
    lo_total = [r["nursing_homes_left_out"] for r in st]
    reason_rows.append(["**All**"] + [f"**{n}**" for n in lo_total] + [f"**{sum(lo_total)}**"])

    # ---- partly reported days, included NHs only
    pd = fetch(con, """
        SELECT d.quarter,
               count(*) FILTER (WHERE d.counted) AS counted,
               count(*) FILTER (WHERE d.partial) AS partial,
               count(*) FILTER (WHERE d.partial AND d.next_to_unreported) AS partial_next,
               count(DISTINCT d.provnum) FILTER (WHERE d.partial) AS nhs_with_partial,
               count(DISTINCT d.provnum) AS nhs
        FROM signal_days d JOIN home_quarter_signals h
          ON h.variant = 'main' AND h.provnum = d.provnum AND h.quarter = d.quarter
        WHERE h.included AND d.state = ? GROUP BY 1 ORDER BY 1""", [state])
    pd_out = fetch(con, """
        SELECT count(*) FILTER (WHERE d.partial) AS partial FROM signal_days d
        JOIN home_quarter_signals h ON h.variant = 'main' AND h.provnum = d.provnum
         AND h.quarter = d.quarter WHERE NOT h.included AND d.state = ?""",
                   [state])[0]["partial"]
    pd_rows = [[mark(r["quarter"]), f"{r['nhs']:,}", f"{r['counted']:,}", r["partial"],
                pct(r["partial"] / r["counted"], 2), r["partial_next"],
                pct(r["partial_next"] / r["partial"]) if r["partial"] else "",
                r["nhs_with_partial"]] for r in pd]
    part_rows = []
    for r in shown:
        o = nopart.get(r["geo_name"], {})
        part_rows.append([r["geo_name"], r["nursing_homes"], pct(r["weekend_drop"]),
                          pct(o.get("weekend_drop")), pct(r["agency_share"]),
                          pct(o.get("agency_share")), pct(r["bad_day_share"], 2),
                          pct(o.get("bad_day_share"), 2), signed_pct(r["hprd_trend"]),
                          signed_pct(o.get("hprd_trend"))])
    part_rho = {col: spearman({r["geo_name"]: r[col] for r in shown},
                              {g: o[col] for g, o in nopart.items()})[0]
                for col in ("weekend_drop", "agency_share", "bad_day_share", "hprd_trend")}

    # ---- tables
    state_rows = [[mark(r["quarter"]), f"{r['nursing_homes']:,}", r["nursing_homes_left_out"],
                   pct(r["weekend_drop"]), pct(r["weekend_drop_all_staff"]),
                   pct(r["agency_share"]), pct(r["bad_day_share"], 2),
                   signed_pct(r["hprd_trend"]), f"{r['hands_on_hprd']:.3f}"] for r in st]
    rank_rows = [[f"{wd_rank[r['geo_name']]:g}", r["geo_name"], r["nursing_homes"],
                  r["nursing_homes_left_out"] or "", pct(r["weekend_drop"]),
                  pct(r["weekend_drop_all_staff"]),
                  f"{pct(r['agency_share'])} ({ag_rank[r['geo_name']]:g})",
                  pct(r["bad_day_share"], 2), signed_pct(r["hprd_trend"])] for r in shown]
    loo_rows = [[r["county"], r["nursing_homes"], pct(r["drop"]),
                 f"{pct(r['low'])} (without {r['low_without']})",
                 f"{pct(r['high'])} (without {r['high_without']})",
                 pct(r["median_nh"])] for r in loo]
    admin_share = 1 - st_latest["weekend_drop"] / st_latest["weekend_drop_all_staff"]
    admin_wd, admin_we = con.execute("""
        SELECT sum(nurse_admin_hours) FILTER (WHERE dayofweek(work_date) NOT IN (0, 6))
                 / sum(census) FILTER (WHERE dayofweek(work_date) NOT IN (0, 6)),
               sum(nurse_admin_hours) FILTER (WHERE dayofweek(work_date) IN (0, 6))
                 / sum(census) FILTER (WHERE dayofweek(work_date) IN (0, 6))
        FROM pbj_daily WHERE state = ? AND quarter = ? AND census > 0""",
        [state, latest]).fetchone()
    ru_rows = [[mark(q), g.title(), ru[(q, g)]["counties"], ru[(q, g)]["nursing_homes"],
                pct(ru[(q, g)]["weekend_drop"]), pct(ru[(q, g)]["weekend_drop_all_staff"]),
                pct(ru[(q, g)]["agency_share"]), pct(ru[(q, g)]["bad_day_share"], 2),
                signed_pct(ru[(q, g)]["hprd_trend"]), f"{ru[(q, g)]['hands_on_hprd']:.3f}"]
               for q in quarters for g in ("rural", "urban") if (q, g) in ru]
    inc = ", ".join(INCOMPLETE_QUARTERS)

    ru_section = ""
    if c_ru:
        r_now, u_now = ru[(latest, "rural")], ru[(latest, "urban")]
        ru_section = f"""## 4. Rural and urban counties

![Rural vs urban](charts/{c_ru})

In {latest}, NHs in rural counties used agency staff for
**{pct(r_now['agency_share'])}** of hands-on hours, against
**{pct(u_now['agency_share'])}** in urban counties. Their weekend drop was
{pct(r_now['weekend_drop'])} against {pct(u_now['weekend_drop'])}. Rural means USDA
Rural-Urban Continuum Codes 2023, codes 4–9 (nonmetro); urban means codes 1–3. Both groups
include every NH, including those in counties too small to show.

<details><summary>Table: rural and urban by quarter</summary>

{table(["Quarter", "Group", "Counties", "NHs", "Weekend drop", "Weekend drop, all staff",
        "Agency use", "Bad days", "HPRD trend", "Hands-on HPRD"], ru_rows)}
</details>

"""

    return f"""# Staffing signals: {state}

*Calculated {date.today():%B %d, %Y}. These are the figures behind the published site,
https://adityaoturkar.github.io/Nursing-Home-Staffing-Index/. NH = nursing home.*

## The four signals

All four use **hands-on nurse hours**: registered nurses, licensed practical nurses and
nurse aides (including aides in training and medication aides). The director of nursing
and admin nurses are not counted. HPRD = hours per resident per day.

| Signal | What it measures | How it is calculated |
|---|---|---|
| **Weekend drop** (lead signal, ranked) | How much thinner staffing is on Saturdays and Sundays | `1 − weekend HPRD ÷ weekday HPRD` |
| **Agency use** (ranked) | How much NHs rely on temporary agency staff | contract hands-on hours ÷ all hands-on hours |
| **Bad days** (supporting, not ranked) | How often an NH falls well below its own usual level | share of counted days below {BAD_DAY_RATIO:.0%} of the NH's own average HPRD over all its counted days in the quarter |
| **HPRD trend** (supporting, not ranked) | Whether staffing is rising or falling | hands-on HPRD ÷ HPRD in the same quarter a year earlier, − 1; only NHs present in both quarters |

**How figures are built:**
- **Hours and residents are added up first, then divided,** so a large NH counts for
  more than a small one. No averages of averages.
- **Unreported days are left out:** days with residents but zero nurse hours.
- **NH-quarters missing more than {MISSING_LIMIT:.0%} of their days are left out of all four
  signals.** How many, and why, is in section 7.
- **Counties with fewer than {MIN_HOMES_SHOWN} NHs are hidden.** Their NHs still count in
  the state and rural/urban figures.
- **\\* {inc} is incomplete:** about 90 California NHs are missing from CMS's file for
  that quarter.

## 1. Weekend drop by county, {latest}

![Weekend drop by county](charts/{c_county})

Across {state}, hands-on staffing per resident is **{pct(st_latest['weekend_drop'])} lower
on weekends** ({st_latest['nursing_homes']:,} NHs). The black lines on the top 10 counties
show the lowest and highest result when one NH at a time is removed (section 2).

Hidden (fewer than {MIN_HOMES_SHOWN} NHs): {", ".join(f"{g} ({n})" for g, n in hidden)}.

<details><summary>Table: all {len(shown)} counties, {latest}</summary>

Ranked by weekend drop (1 = largest drop). Agency use shows its own rank in brackets.
Bad days and HPRD trend are shown as values only.

{table(["Rank", "County", "NHs", "Left out", "Weekend drop", "Weekend drop, all staff",
        "Agency use (rank)", "Bad days", "HPRD trend"], rank_rows)}
</details>

## 2. Is the top 10 driven by one nursing home?

![Top 10 with one NH removed](charts/{c_top})

Each top-10 county's weekend drop is recalculated with each of its NHs removed in turn.
The table gives the lowest and highest result, and which NH's removal causes it. The
**median NH's drop** is the middle value of the NHs' own weekend drops: when it is far
below the county figure, a few NHs drive the county result.

Nursing homes shown here were used only to test the calculations. Nothing here
is a judgment about them.

{table(["County", "NHs", "Weekend drop", "Lowest with one NH removed",
        "Highest with one NH removed", "Median NH's drop"], loo_rows)}
## 3. All nurse staff or hands-on only?

![All staff vs hands-on](charts/{c_staff})

Counting all nurse staff, {state}'s weekend drop in {latest} is
**{pct(st_latest['weekend_drop_all_staff'])}**; counting hands-on staff only, it is
**{pct(st_latest['weekend_drop'])}**. So **about {admin_share:.0%} of the all-staff weekend
drop comes from the director of nursing and admin nurses**. Their hours per resident day
are {admin_wd:.3f} on weekdays and {admin_we:.3f} on weekends. The county table in section 1
shows both versions.

{ru_section}## 5. California by quarter

<details><summary>Table: state figures by quarter</summary>

{table(["Quarter", "NHs", "Left out", "Weekend drop", "Weekend drop, all staff",
        "Agency use", "Bad days", "HPRD trend", "Hands-on HPRD"], state_rows)}
</details>

## 6. Does the ranking hold from quarter to quarter?

![Ranking stability](charts/{c_stab})

**Rank correlation** measures how much the county order stays the same from one quarter
to the next. 1.0 means exactly the same order; 0 means a complete reshuffle. Above about
0.8, the list is mostly stable.

Weekend drop and agency use mostly keep their order. Bad days and HPRD trend reshuffle
much more, which is why counties are not ranked on them.

![Weekend-drop ranks](charts/{c_heat})

<details><summary>Table: rank changes for weekend drop and agency use</summary>

{table(["Signal", "Quarters", "Counties", "Rank correlation", "Median move (places)",
        "Largest move", f"Top {TOP} kept"], change_rows)}
</details>

## 7. NH-quarters left out (missing more than {MISSING_LIMIT:.0%} of days)

A day counts as missing if it had no residents, had residents but no nurse hours
(unreported), or is absent from CMS's file.

{table(["Main reason"] + [mark(q) for q in quarters] + ["Total"], reason_rows)}
<details><summary>By county</summary>

{table(["County"] + [mark(q) for q in quarters] + ["Total"], lo_rows)}
</details>

## 8. Likely partly reported days (included NHs only)

These are counted days below {PARTIAL_DAY_RATIO:.0%} of the NH's own quarter average.
**They are not removed from the
main figures.** This table covers only NHs included in the signals; another {pd_out} such
days fall in left-out NH-quarters.

{table(["Quarter", "Included NHs", "Counted days", "Partly reported days", "Share",
        "Next to an unreported day", "Share next to one", "NHs with any"], pd_rows)}
Removing them barely changes the county order. Rank correlation with and without them:
{part_rho['weekend_drop']:.2f} for weekend drop, {part_rho['agency_share']:.2f} for agency
use, {part_rho['bad_day_share']:.2f} for bad days and {part_rho['hprd_trend']:.2f} for HPRD
trend.

<details><summary>Table: county results with and without partly reported days, {latest}</summary>

{table(["County", "NHs", "Weekend drop: with", "Weekend drop: without", "Agency use: with",
        "Agency use: without", "Bad days: with", "Bad days: without", "HPRD trend: with",
        "HPRD trend: without"], part_rows)}
</details>

## 9. Bad days: checks on the rule

![Main rule vs side check](charts/{c_split})

The **main rule** compares each day with the NH's average over all its days. The **side
check** compares weekdays with the NH's weekday average, and weekend days with its weekend
average. Rank correlation between the two: {rho_split:.2f}. Where the main rule is much
higher, many of the county's bad days are weekend days.

![With and without small NHs](charts/{c_small})

{small_nhs} included NHs averaged fewer than 20 residents in {latest}. Rank correlation
with and without them: {rho_small:.2f}.

<details><summary>Table: bad days by county, {latest}</summary>

{table(["County", "NHs", "Bad days: main rule", "Bad days: side check",
        "Bad days: without NHs under 20 residents"],
       [[r["geo_name"], r["nursing_homes"], pct(r["bad_day_share"], 2),
         pct(split.get(r["geo_name"], {}).get("bad_day_share"), 2),
         pct(big.get(r["geo_name"], {}).get("bad_day_share"), 2)] for r in bd_order])}
</details>
"""


def write_csv(con, path: Path) -> None:
    rows = fetch(con, "SELECT * FROM signals ORDER BY variant, level, state, geo_id, quarter")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
