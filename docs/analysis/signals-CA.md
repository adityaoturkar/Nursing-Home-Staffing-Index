# Staffing signals: CA

*Calculated December 28, 2026. These are the figures behind the published site,
https://adityaoturkar.github.io/Nursing-Home-Staffing-Index/. NH = nursing home.*

## The four signals

All four use **hands-on nurse hours**: registered nurses, licensed practical nurses and
nurse aides (including aides in training and medication aides). The director of nursing
and admin nurses are not counted. HPRD = hours per resident per day.

| Signal | What it measures | How it is calculated |
|---|---|---|
| **Weekend drop** (lead signal, ranked) | How much thinner staffing is on Saturdays and Sundays | `1 − weekend HPRD ÷ weekday HPRD` |
| **Agency use** (ranked) | How much NHs rely on temporary agency staff | contract hands-on hours ÷ all hands-on hours |
| **Bad days** (supporting, not ranked) | How often an NH falls well below its own usual level | share of counted days below 80% of the NH's own average HPRD over all its counted days in the quarter |
| **HPRD trend** (supporting, not ranked) | Whether staffing is rising or falling | hands-on HPRD ÷ HPRD in the same quarter a year earlier, − 1; only NHs present in both quarters |

**How figures are built:**
- **Hours and residents are added up first, then divided,** so a large NH counts for
  more than a small one. No averages of averages.
- **Unreported days are left out:** days with residents but zero nurse hours.
- **NH-quarters missing more than 10% of their days are left out of all four
  signals.** How many, and why, is in section 7.
- **Counties with fewer than 3 NHs are hidden.** Their NHs still count in
  the state and rural/urban figures.
- **\* 2025Q4 is incomplete:** about 90 California NHs are missing from CMS's file for
  that quarter.

## 1. Weekend drop by county, 2026Q2

![Weekend drop by county](charts/CA-weekend-drop-by-county.png)

Across CA, hands-on staffing per resident is **6.1% lower
on weekends** (1,142 NHs). The black lines on the top 10 counties
show the lowest and highest result when one NH at a time is removed (section 2).

Hidden (fewer than 3 NHs): Amador (1), Calaveras (1), Colusa (1), Del Norte (1), Glenn (1), Imperial (2), Inyo (2), Lassen (1), Mariposa (1), Modoc (2), Plumas (2), San Benito (1), Siskiyou (1), Tehama (2), Trinity (1), Tuolumne (2), Yuba (1).

<details><summary>Table: all 38 counties, 2026Q2</summary>

Ranked by weekend drop (1 = largest drop). Agency use shows its own rank in brackets.
Bad days and HPRD trend are shown as values only.

| Rank | County | NHs | Left out | Weekend drop | Weekend drop, all staff | Agency use (rank) | Bad days | HPRD trend |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Nevada | 5 |  | 13.9% | 19.2% | 3.9% (11) | 3.30% | -0.1% |
| 2 | Santa Barbara | 14 |  | 13.9% | 18.5% | 4.4% (10) | 2.28% | +3.1% |
| 3 | Napa | 6 |  | 11.6% | 16.9% | 9.5% (4) | 1.47% | +8.6% |
| 4 | El Dorado | 4 |  | 10.9% | 17.2% | 2.1% (19) | 1.10% | -4.1% |
| 5 | San Francisco | 17 |  | 10.1% | 17.8% | 6.2% (6) | 4.46% | -9.8% |
| 6 | Lake | 3 |  | 8.3% | 14.1% | 0.1% (35) | 0.73% | -1.9% |
| 7 | San Mateo | 14 |  | 7.9% | 14.2% | 4.7% (9) | 2.59% | +1.7% |
| 8 | Merced | 10 |  | 7.8% | 15.6% | 0.1% (37) | 1.87% | -0.3% |
| 9 | Ventura | 19 |  | 7.6% | 13.1% | 0.4% (31) | 0.12% | +2.3% |
| 10 | Shasta | 10 |  | 7.5% | 15.3% | 11.1% (2) | 1.21% | -1.4% |
| 11 | Sonoma | 17 |  | 7.4% | 14.4% | 0.2% (34) | 0.45% | -1.0% |
| 12 | Mendocino | 4 |  | 7.0% | 15.8% | 6.0% (7) | 1.37% | +2.3% |
| 13 | Santa Cruz | 7 |  | 6.7% | 11.6% | 9.7% (3) | 0.16% | +2.9% |
| 14 | Solano | 9 |  | 6.7% | 14.1% | 1.5% (22) | 2.08% | -5.6% |
| 15 | Orange | 70 |  | 6.5% | 12.5% | 0.5% (30) | 0.24% | +1.4% |
| 16 | San Bernardino | 54 |  | 6.4% | 12.1% | 1.1% (23) | 0.85% | +1.4% |
| 17 | Kern | 17 |  | 6.2% | 13.2% | 0.8% (25) | 0.58% | -2.0% |
| 18 | Contra Costa | 30 |  | 6.2% | 12.4% | 4.9% (8) | 0.33% | +0.7% |
| 19 | Tulare | 15 | 1 | 6.2% | 11.4% | 6.7% (5) | 0.37% | +3.0% |
| 20 | Los Angeles | 363 | 1 | 6.1% | 12.3% | 1.5% (21) | 0.42% | +1.4% |
| 21 | Fresno | 30 |  | 5.9% | 12.7% | 0.7% (27) | 0.73% | -1.8% |
| 22 | San Luis Obispo | 6 |  | 5.9% | 11.3% | 0.0% (38) | 0.37% | -8.3% |
| 23 | Riverside | 54 |  | 5.9% | 13.2% | 1.9% (20) | 0.31% | +1.4% |
| 24 | Placer | 10 |  | 5.9% | 12.6% | 0.8% (24) | 0.00% | +1.7% |
| 25 | Stanislaus | 17 |  | 5.8% | 13.1% | 0.6% (28) | 0.39% | -3.1% |
| 26 | Sacramento | 36 |  | 5.6% | 12.4% | 0.6% (29) | 0.06% | -0.8% |
| 27 | San Joaquin | 24 |  | 5.5% | 12.3% | 0.1% (36) | 0.23% | +0.5% |
| 28 | Marin | 11 |  | 5.4% | 13.3% | 2.8% (16) | 2.30% | +1.3% |
| 29 | Butte | 9 |  | 5.1% | 11.6% | 2.8% (17) | 0.12% | +4.4% |
| 30 | Santa Clara | 48 |  | 4.8% | 11.6% | 3.0% (15) | 0.21% | +1.4% |
| 31 | Monterey | 14 |  | 4.8% | 12.2% | 0.7% (26) | 0.47% | -0.8% |
| 32 | San Diego | 81 | 1 | 4.6% | 11.4% | 3.2% (14) | 0.61% | -0.6% |
| 33 | Alameda | 68 |  | 4.1% | 11.3% | 3.6% (12) | 0.37% | +1.3% |
| 34 | Madera | 5 |  | 3.7% | 9.5% | 3.5% (13) | 0.00% | +0.1% |
| 35 | Yolo | 6 |  | 3.7% | 11.0% | 0.3% (33) | 0.18% | +1.6% |
| 36 | Kings | 3 |  | 2.6% | 10.7% | 0.4% (32) | 0.00% | +0.7% |
| 37 | Sutter | 4 |  | 2.5% | 8.7% | 2.1% (18) | 0.00% | +0.1% |
| 38 | Humboldt | 5 |  | 0.7% | 8.9% | 30.9% (1) | 3.96% | +5.2% |

</details>

## 2. Is the top 10 driven by one nursing home?

![Top 10 with one NH removed](charts/CA-top10-one-nh-removed.png)

Each top-10 county's weekend drop is recalculated with each of its NHs removed in turn.
The table gives the lowest and highest result, and which NH's removal causes it. The
**median NH's drop** is the middle value of the NHs' own weekend drops: when it is far
below the county figure, a few NHs drive the county result.

Nursing homes shown here were used only to test the calculations. Nothing here
is a judgment about them.

| County | NHs | Weekend drop | Lowest with one NH removed | Highest with one NH removed | Median NH's drop |
|---|---:|---:|---:|---:|---:|
| Nevada | 5 | 13.9% | 9.1% (without 056391) | 16.6% (without 055512) | 11.7% |
| Santa Barbara | 14 | 13.9% | 12.1% (without 555875) | 14.5% (without 555830) | 12.5% |
| Napa | 6 | 11.6% | 10.1% (without 555095) | 12.5% (without 555161) | 10.4% |
| El Dorado | 4 | 10.9% | 8.5% (without 555180) | 12.5% (without 055497) | 10.1% |
| San Francisco | 17 | 10.1% | 6.9% (without 555929) | 10.6% (without 055963) | 6.1% |
| Lake | 3 | 8.3% | 6.3% (without 555222) | 10.6% (without 055499) | 8.9% |
| San Mateo | 14 | 7.9% | 7.0% (without 055466) | 8.8% (without 555034) | 5.4% |
| Merced | 10 | 7.8% | 5.5% (without 05A147) | 8.4% (without 055988) | 5.2% |
| Ventura | 19 | 7.6% | 7.1% (without 555458) | 7.9% (without 055342) | 5.6% |
| Shasta | 10 | 7.5% | 6.5% (without 05A371) | 8.2% (without 056258) | 6.1% |

## 3. All nurse staff or hands-on only?

![All staff vs hands-on](charts/CA-weekend-drop-all-staff-vs-hands-on.png)

Counting all nurse staff, CA's weekend drop in 2026Q2 is
**12.6%**; counting hands-on staff only, it is
**6.1%**. So **about 51% of the all-staff weekend
drop comes from the director of nursing and admin nurses**. Their hours per resident day
are 0.363 on weekdays and 0.046 on weekends. The county table in section 1
shows both versions.

## 4. Rural and urban counties

![Rural vs urban](charts/CA-rural-vs-urban.png)

In 2026Q2, NHs in rural counties used agency staff for
**11.2%** of hands-on hours, against
**2.1%** in urban counties. Their weekend drop was
7.8% against 6.1%. Rural means USDA
Rural-Urban Continuum Codes 2023, codes 4–9 (nonmetro); urban means codes 1–3. Both groups
include every NH, including those in counties too small to show.

<details><summary>Table: rural and urban by quarter</summary>

| Quarter | Group | Counties | NHs | Weekend drop | Weekend drop, all staff | Agency use | Bad days | HPRD trend | Hands-on HPRD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024Q3 | Rural | 18 | 36 | 11.3% | 16.0% | 10.9% | 4.80% |  | 3.876 |
| 2024Q3 | Urban | 37 | 1098 | 6.8% | 12.2% | 3.1% | 0.98% |  | 4.042 |
| 2024Q4 | Rural | 18 | 36 | 9.9% | 15.0% | 9.8% | 3.29% |  | 3.831 |
| 2024Q4 | Urban | 37 | 1103 | 6.4% | 12.0% | 2.9% | 0.80% |  | 4.077 |
| 2025Q1 | Rural | 18 | 36 | 9.5% | 14.8% | 10.9% | 3.83% |  | 3.844 |
| 2025Q1 | Urban | 37 | 1101 | 6.3% | 12.0% | 3.0% | 0.64% |  | 4.089 |
| 2025Q2 | Rural | 18 | 35 | 9.2% | 15.1% | 11.4% | 3.86% |  | 3.817 |
| 2025Q2 | Urban | 37 | 1103 | 6.4% | 12.6% | 2.7% | 0.68% |  | 4.099 |
| 2025Q3 | Rural | 18 | 36 | 8.2% | 14.5% | 10.8% | 3.53% | -1.4% | 3.824 |
| 2025Q3 | Urban | 37 | 1093 | 6.4% | 12.4% | 2.3% | 0.61% | +1.5% | 4.123 |
| 2025Q4* | Rural | 18 | 30 | 9.4% | 15.5% | 7.5% | 3.99% | +0.4% | 3.849 |
| 2025Q4* | Urban | 37 | 1026 | 5.8% | 12.0% | 2.2% | 0.50% | +0.4% | 4.112 |
| 2026Q1 | Rural | 18 | 36 | 7.7% | 14.5% | 11.1% | 2.87% | +0.1% | 3.846 |
| 2026Q1 | Urban | 37 | 1101 | 5.9% | 12.2% | 2.2% | 0.56% | +0.5% | 4.105 |
| 2026Q2 | Rural | 18 | 36 | 7.8% | 15.0% | 11.2% | 2.56% | +2.8% | 3.930 |
| 2026Q2 | Urban | 37 | 1106 | 6.1% | 12.6% | 2.1% | 0.58% | +0.6% | 4.121 |

</details>

## 5. California by quarter

<details><summary>Table: state figures by quarter</summary>

| Quarter | NHs | Left out | Weekend drop | Weekend drop, all staff | Agency use | Bad days | HPRD trend | Hands-on HPRD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024Q3 | 1,134 | 6 | 6.9% | 12.3% | 3.3% | 1.10% |  | 4.039 |
| 2024Q4 | 1,139 | 4 | 6.5% | 12.1% | 3.1% | 0.88% |  | 4.072 |
| 2025Q1 | 1,137 | 5 | 6.4% | 12.1% | 3.1% | 0.74% |  | 4.083 |
| 2025Q2 | 1,138 | 3 | 6.4% | 12.6% | 2.9% | 0.78% |  | 4.092 |
| 2025Q3 | 1,129 | 10 | 6.4% | 12.5% | 2.4% | 0.71% | +1.4% | 4.116 |
| 2025Q4* | 1,056 | 3 | 5.9% | 12.1% | 2.3% | 0.60% | +0.4% | 4.107 |
| 2026Q1 | 1,137 | 5 | 5.9% | 12.2% | 2.4% | 0.63% | +0.5% | 4.100 |
| 2026Q2 | 1,142 | 4 | 6.1% | 12.6% | 2.3% | 0.64% | +0.7% | 4.117 |

</details>

## 6. Does the ranking hold from quarter to quarter?

![Ranking stability](charts/CA-ranking-stability.png)

**Rank correlation** measures how much the county order stays the same from one quarter
to the next. 1.0 means exactly the same order; 0 means a complete reshuffle. Above about
0.8, the list is mostly stable.

Weekend drop and agency use mostly keep their order. Bad days and HPRD trend reshuffle
much more, which is why counties are not ranked on them.

![Weekend-drop ranks](charts/CA-weekend-drop-ranks.png)

<details><summary>Table: rank changes for weekend drop and agency use</summary>

| Signal | Quarters | Counties | Rank correlation | Median move (places) | Largest move | Top 10 kept |
|---|---:|---:|---:|---:|---:|---:|
| Weekend drop | 2024Q3 → 2024Q4 | 39 | 0.91 | 2 | 14 | 7 of 10 |
| Agency use | 2024Q3 → 2024Q4 | 39 | 0.81 | 2 | 33 | 7 of 10 |
| Weekend drop | 2024Q4 → 2025Q1 | 39 | 0.94 | 2 | 12 | 9 of 10 |
| Agency use | 2024Q4 → 2025Q1 | 39 | 0.96 | 2 | 11 | 8 of 10 |
| Weekend drop | 2025Q1 → 2025Q2 | 39 | 0.91 | 2 | 13 | 8 of 10 |
| Agency use | 2025Q1 → 2025Q2 | 39 | 0.94 | 1 | 14 | 9 of 10 |
| Weekend drop | 2025Q2 → 2025Q3 | 39 | 0.81 | 3 | 23 | 8 of 10 |
| Agency use | 2025Q2 → 2025Q3 | 39 | 0.87 | 3 | 20 | 6 of 10 |
| Weekend drop | 2025Q3 → 2025Q4* | 37 | 0.78 | 4 | 22 | 8 of 10 |
| Agency use | 2025Q3 → 2025Q4* | 37 | 0.93 | 3 | 11 | 7 of 10 |
| Weekend drop | 2025Q4* → 2026Q1 | 37 | 0.87 | 2 | 14 | 8 of 10 |
| Agency use | 2025Q4* → 2026Q1 | 37 | 0.97 | 2 | 8 | 8 of 10 |
| Weekend drop | 2026Q1 → 2026Q2 | 38 | 0.83 | 3 | 21 | 7 of 10 |
| Agency use | 2026Q1 → 2026Q2 | 38 | 0.87 | 2 | 30 | 8 of 10 |

</details>

## 7. NH-quarters left out (missing more than 10% of days)

A day counts as missing if it had no residents, had residents but no nurse hours
(unreported), or is absent from CMS's file.

| Main reason | 2024Q3 | 2024Q4 | 2025Q1 | 2025Q2 | 2025Q3 | 2025Q4* | 2026Q1 | 2026Q2 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Days with no residents |  |  | 2 | 2 |  | 1 |  |  | 5 |
| Unreported days | 6 | 4 | 3 | 1 | 10 | 2 | 5 | 4 | 35 |
| **All** | **6** | **4** | **5** | **3** | **10** | **3** | **5** | **4** | **40** |

<details><summary>By county</summary>

| County | 2024Q3 | 2024Q4 | 2025Q1 | 2025Q2 | 2025Q3 | 2025Q4* | 2026Q1 | 2026Q2 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Alameda | 2 | 2 |  |  |  |  |  |  | 4 |
| Colusa |  |  |  |  |  |  | 1 |  | 1 |
| Fresno |  |  |  |  | 2 |  |  |  | 2 |
| Imperial |  |  |  |  |  |  |  | 1 | 1 |
| Los Angeles | 3 | 1 | 3 |  | 1 | 1 |  | 1 | 10 |
| Merced |  |  |  |  |  |  | 1 |  | 1 |
| Monterey |  |  |  |  |  |  | 1 |  | 1 |
| Orange |  |  |  |  |  | 1 |  |  | 1 |
| Sacramento |  |  |  | 1 |  |  |  |  | 1 |
| San Bernardino |  |  | 2 | 1 |  |  |  |  | 3 |
| San Diego | 1 |  |  | 1 |  |  | 1 | 1 | 4 |
| San Francisco |  | 1 |  |  |  |  |  |  | 1 |
| San Joaquin |  |  |  |  | 1 |  |  |  | 1 |
| Santa Barbara |  |  |  |  | 2 |  |  |  | 2 |
| Sonoma |  |  |  |  |  |  | 1 |  | 1 |
| Stanislaus |  |  |  |  | 2 |  |  |  | 2 |
| Tulare |  |  |  |  |  | 1 |  | 1 | 2 |
| Ventura |  |  |  |  | 1 |  |  |  | 1 |
| Yolo |  |  |  |  | 1 |  |  |  | 1 |

</details>

## 8. Likely partly reported days (included NHs only)

These are counted days below 50% of the NH's own quarter average.
**They are not removed from the
main figures.** This table covers only NHs included in the signals; another 45 such
days fall in left-out NH-quarters.

| Quarter | Included NHs | Counted days | Partly reported days | Share | Next to an unreported day | Share next to one | NHs with any |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2024Q3 | 1,134 | 104,320 | 116 | 0.11% | 7 | 6.0% | 15 |
| 2024Q4 | 1,139 | 104,782 | 81 | 0.08% | 4 | 4.9% | 27 |
| 2025Q1 | 1,137 | 102,310 | 45 | 0.04% | 5 | 11.1% | 14 |
| 2025Q2 | 1,138 | 103,557 | 82 | 0.08% | 1 | 1.2% | 11 |
| 2025Q3 | 1,129 | 103,863 | 52 | 0.05% | 1 | 1.9% | 12 |
| 2025Q4* | 1,056 | 97,146 | 45 | 0.05% | 8 | 17.8% | 13 |
| 2026Q1 | 1,137 | 102,322 | 82 | 0.08% | 1 | 1.2% | 10 |
| 2026Q2 | 1,142 | 103,914 | 79 | 0.08% | 2 | 2.5% | 28 |

Removing them barely changes the county order. Rank correlation with and without them:
1.00 for weekend drop, 1.00 for agency
use, 0.99 for bad days and 1.00 for HPRD
trend.

<details><summary>Table: county results with and without partly reported days, 2026Q2</summary>

| County | NHs | Weekend drop: with | Weekend drop: without | Agency use: with | Agency use: without | Bad days: with | Bad days: without | HPRD trend: with | HPRD trend: without |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Nevada | 5 | 13.9% | 13.9% | 3.9% | 3.9% | 3.30% | 3.30% | -0.1% | -0.1% |
| Santa Barbara | 14 | 13.9% | 13.9% | 4.4% | 4.4% | 2.28% | 2.28% | +3.1% | +3.1% |
| Napa | 6 | 11.6% | 11.6% | 9.5% | 9.5% | 1.47% | 1.47% | +8.6% | +8.6% |
| El Dorado | 4 | 10.9% | 10.9% | 2.1% | 2.1% | 1.10% | 1.10% | -4.1% | -4.1% |
| San Francisco | 17 | 10.1% | 9.2% | 6.2% | 6.2% | 4.46% | 2.20% | -9.8% | -9.6% |
| Lake | 3 | 8.3% | 8.3% | 0.1% | 0.1% | 0.73% | 0.73% | -1.9% | -1.9% |
| San Mateo | 14 | 7.9% | 7.9% | 4.7% | 4.7% | 2.59% | 2.59% | +1.7% | +1.7% |
| Merced | 10 | 7.8% | 7.8% | 0.1% | 0.1% | 1.87% | 1.87% | -0.3% | -0.3% |
| Ventura | 19 | 7.6% | 7.6% | 0.4% | 0.4% | 0.12% | 0.12% | +2.3% | +2.3% |
| Shasta | 10 | 7.5% | 7.5% | 11.1% | 11.1% | 1.21% | 1.21% | -1.4% | -1.4% |
| Sonoma | 17 | 7.4% | 7.4% | 0.2% | 0.2% | 0.45% | 0.45% | -1.0% | -1.0% |
| Mendocino | 4 | 7.0% | 7.0% | 6.0% | 6.0% | 1.37% | 1.37% | +2.3% | +2.3% |
| Santa Cruz | 7 | 6.7% | 6.7% | 9.7% | 9.7% | 0.16% | 0.16% | +2.9% | +2.9% |
| Solano | 9 | 6.7% | 6.7% | 1.5% | 1.5% | 2.08% | 2.08% | -5.6% | -5.6% |
| Orange | 70 | 6.5% | 6.5% | 0.5% | 0.5% | 0.24% | 0.22% | +1.4% | +1.5% |
| San Bernardino | 54 | 6.4% | 6.2% | 1.1% | 1.1% | 0.85% | 0.73% | +1.4% | +1.5% |
| Kern | 17 | 6.2% | 6.2% | 0.8% | 0.8% | 0.58% | 0.58% | -2.0% | -2.0% |
| Contra Costa | 30 | 6.2% | 6.2% | 4.9% | 4.9% | 0.33% | 0.33% | +0.7% | +0.7% |
| Tulare | 15 | 6.2% | 6.2% | 6.7% | 6.7% | 0.37% | 0.37% | +3.0% | +3.0% |
| Los Angeles | 363 | 6.1% | 6.1% | 1.5% | 1.5% | 0.42% | 0.41% | +1.4% | +1.4% |
| Fresno | 30 | 5.9% | 5.9% | 0.7% | 0.7% | 0.73% | 0.73% | -1.8% | -1.9% |
| San Luis Obispo | 6 | 5.9% | 5.9% | 0.0% | 0.0% | 0.37% | 0.37% | -8.3% | -8.3% |
| Riverside | 54 | 5.9% | 5.9% | 1.9% | 1.9% | 0.31% | 0.31% | +1.4% | +1.4% |
| Placer | 10 | 5.9% | 5.9% | 0.8% | 0.8% | 0.00% | 0.00% | +1.7% | +1.7% |
| Stanislaus | 17 | 5.8% | 5.9% | 0.6% | 0.6% | 0.39% | 0.39% | -3.1% | -3.1% |
| Sacramento | 36 | 5.6% | 5.6% | 0.6% | 0.6% | 0.06% | 0.03% | -0.8% | -0.7% |
| San Joaquin | 24 | 5.5% | 5.7% | 0.1% | 0.1% | 0.23% | 0.09% | +0.5% | +0.6% |
| Marin | 11 | 5.4% | 5.3% | 2.8% | 2.8% | 2.30% | 2.00% | +1.3% | +1.4% |
| Butte | 9 | 5.1% | 5.1% | 2.8% | 2.8% | 0.12% | 0.12% | +4.4% | +3.4% |
| Santa Clara | 48 | 4.8% | 4.8% | 3.0% | 3.0% | 0.21% | 0.21% | +1.4% | +1.4% |
| Monterey | 14 | 4.8% | 4.8% | 0.7% | 0.7% | 0.47% | 0.47% | -0.8% | -1.0% |
| San Diego | 81 | 4.6% | 4.8% | 3.2% | 3.2% | 0.61% | 0.56% | -0.6% | -0.5% |
| Alameda | 68 | 4.1% | 4.1% | 3.6% | 3.6% | 0.37% | 0.36% | +1.3% | +1.3% |
| Madera | 5 | 3.7% | 3.7% | 3.5% | 3.5% | 0.00% | 0.00% | +0.1% | +0.1% |
| Yolo | 6 | 3.7% | 4.0% | 0.3% | 0.3% | 0.18% | 0.00% | +1.6% | +1.9% |
| Kings | 3 | 2.6% | 2.6% | 0.4% | 0.4% | 0.00% | 0.00% | +0.7% | +0.7% |
| Sutter | 4 | 2.5% | 2.5% | 2.1% | 2.1% | 0.00% | 0.00% | +0.1% | +0.1% |
| Humboldt | 5 | 0.7% | 0.7% | 30.9% | 30.9% | 3.96% | 4.19% | +5.2% | +5.2% |

</details>

## 9. Bad days: checks on the rule

![Main rule vs side check](charts/CA-bad-days-main-vs-side-check.png)

The **main rule** compares each day with the NH's average over all its days. The **side
check** compares weekdays with the NH's weekday average, and weekend days with its weekend
average. Rank correlation between the two: 0.78. Where the main rule is much
higher, many of the county's bad days are weekend days.

![With and without small NHs](charts/CA-bad-days-without-small-nhs.png)

22 included NHs averaged fewer than 20 residents in 2026Q2. Rank correlation
with and without them: 0.74.

<details><summary>Table: bad days by county, 2026Q2</summary>

| County | NHs | Bad days: main rule | Bad days: side check | Bad days: without NHs under 20 residents |
|---|---:|---:|---:|---:|
| San Francisco | 17 | 4.46% | 4.14% | 4.47% |
| Humboldt | 5 | 3.96% | 4.18% | 0.00% |
| Nevada | 5 | 3.30% | 0.44% | 3.30% |
| San Mateo | 14 | 2.59% | 0.24% | 2.59% |
| Marin | 11 | 2.30% | 1.50% | 0.00% |
| Santa Barbara | 14 | 2.28% | 0.16% | 2.28% |
| Solano | 9 | 2.08% | 0.49% | 2.08% |
| Merced | 10 | 1.87% | 0.22% | 1.87% |
| Napa | 6 | 1.47% | 0.92% | 1.47% |
| Mendocino | 4 | 1.37% | 0.55% | 1.37% |
| Shasta | 10 | 1.21% | 0.11% | 1.21% |
| El Dorado | 4 | 1.10% | 0.27% | 1.10% |
| San Bernardino | 54 | 0.85% | 0.57% | 0.55% |
| Lake | 3 | 0.73% | 0.00% | 0.73% |
| Fresno | 30 | 0.73% | 0.59% | 0.73% |
| San Diego | 81 | 0.61% | 0.38% | 0.45% |
| Kern | 17 | 0.58% | 0.06% | 0.58% |
| Monterey | 14 | 0.47% | 0.16% | 0.42% |
| Sonoma | 17 | 0.45% | 0.19% | 0.45% |
| Los Angeles | 363 | 0.42% | 0.18% | 0.38% |
| Stanislaus | 17 | 0.39% | 0.26% | 0.39% |
| Alameda | 68 | 0.37% | 0.27% | 0.38% |
| Tulare | 15 | 0.37% | 0.07% | 0.37% |
| San Luis Obispo | 6 | 0.37% | 0.37% | 0.00% |
| Contra Costa | 30 | 0.33% | 0.07% | 0.33% |
| Riverside | 54 | 0.31% | 0.16% | 0.21% |
| Orange | 70 | 0.24% | 0.06% | 0.24% |
| San Joaquin | 24 | 0.23% | 0.18% | 0.23% |
| Santa Clara | 48 | 0.21% | 0.02% | 0.21% |
| Yolo | 6 | 0.18% | 0.18% | 0.18% |
| Santa Cruz | 7 | 0.16% | 0.00% | 0.16% |
| Butte | 9 | 0.12% | 0.00% | 0.12% |
| Ventura | 19 | 0.12% | 0.00% | 0.12% |
| Sacramento | 36 | 0.06% | 0.03% | 0.06% |
| Placer | 10 | 0.00% | 0.00% | 0.00% |
| Madera | 5 | 0.00% | 0.00% | 0.00% |
| Kings | 3 | 0.00% | 0.00% | 0.00% |
| Sutter | 4 | 0.00% | 0.00% | 0.00% |

</details>
