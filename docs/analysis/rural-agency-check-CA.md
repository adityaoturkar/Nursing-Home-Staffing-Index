# Rural vs urban stress tests, CA, all 8 quarters

*Generated December 28, 2026 by `scripts/rural_agency_check.py`. Main rules only:
hands-on hours, left-out NH-quarters excluded. Rural = USDA codes 4–9.
\* = incomplete quarter (about 90 NHs missing from the CMS file).*

**The finding:** in 2026Q2, agency (contract) staff worked
**11.2%** of hands-on hours in rural NHs, against **2.1%** in urban NHs.

## Short answer

The agency gap is real, but smaller than the headline number suggests.

- **It is broad, not one NH.** 28 of 36 rural NHs (78%) use
  some agency staff, against 444 of 1,106 urban NHs (40%). The median
  rural NH has an agency share of 7.2%; the median
  urban NH uses none.
- **A few heavy users make it look bigger.** In 2026Q2, without the top 3 rural users the
  rural share falls to 7.7%; without the top 5, to 6.4%,
  still 3.0 times urban. But 2026Q2 is the strongest quarter:
  without the top 5, rural is only 1.5–3.0 times urban across the 8 quarters.
- **Size does not explain it.** Rural NHs use more agency staff in every size band.
- **One chain is a third of it, but the gap remains without it.** Without that chain, rural
  is 3.1–4.0 times urban in every quarter. Among NHs with **no chain**, though,
  the gap is small and recent: rural was *below* urban in 2024Q3 and reaches
  2.9 times only in 2026Q2.
- **Hands-on HPRD holds up.** Rural is below urban in every quarter, for the median NH too,
  and still below after removing the 5 lowest rural NHs (section 7).
- **Weekend drop does not hold up.** The pooled rural figure is higher in every quarter, but
  without the 5 rural NHs with the highest drop, rural is between -1.0 and
  +1.8 points of urban, and below urban in 4 of the 8 quarters.
  The median rural NH is 0.5–5.3 points above the median urban NH.
- **Bad days:** my earlier summary said "less than 3 times". That was wrong. Without NHs under 20 residents,
  rural bad days are **3.17 times** urban in 2026Q2 (1.5952% vs 0.5026%), and above 3 times
  in every quarter. It is corrected below.

**Suggested wording:** "In every quarter since mid-2024, most rural California nursing
homes used some agency staff, against fewer than half of urban ones. Rural agency use is
3 to 5 times urban, though a handful of rural NHs account for much of that gap."

## 1–2. How many NHs use any agency staff, and the median NH

![Share of NHs using any agency staff](charts/CA-rural-agency-any.png)

The *median NH's share* is the middle NH's own agency share: it is not pulled up by a few
heavy users. The *pooled share* is all agency hours divided by all hands-on hours.

<details><summary>Table: NHs using any agency staff, median and pooled share</summary>

| Quarter | Rural: NHs using any | Rural median NH | Rural pooled | Urban: NHs using any | Urban median NH | Urban pooled |
|---|---:|---:|---:|---:|---:|---:|
| 2024Q3 | 21 of 36 (58%) | 2.40% | 10.91% | 512 of 1,098 (47%) | 0.00% | 3.10% |
| 2024Q4 | 25 of 36 (69%) | 4.81% | 9.85% | 524 of 1,103 (48%) | 0.00% | 2.90% |
| 2025Q1 | 25 of 36 (69%) | 6.20% | 10.92% | 524 of 1,101 (48%) | 0.00% | 2.95% |
| 2025Q2 | 24 of 35 (69%) | 6.58% | 11.40% | 488 of 1,103 (44%) | 0.00% | 2.72% |
| 2025Q3 | 21 of 36 (58%) | 3.86% | 10.84% | 447 of 1,093 (41%) | 0.00% | 2.27% |
| 2025Q4* | 18 of 30 (60%) | 2.02% | 7.47% | 427 of 1,026 (42%) | 0.00% | 2.25% |
| 2026Q1 | 23 of 36 (64%) | 4.80% | 11.09% | 458 of 1,101 (42%) | 0.00% | 2.17% |
| 2026Q2 | 28 of 36 (78%) | 7.17% | 11.21% | 444 of 1,106 (40%) | 0.00% | 2.11% |


</details>

## 3. One NH removed, then the top 3 and top 5 together

![Rural agency share with the biggest users removed](charts/CA-rural-agency-removed.png)

"Top" means most agency hours in that quarter, so the NHs removed can change by quarter.

<details><summary>Table: rural agency share with NHs removed</summary>

| Quarter | Rural NHs | Rural, all | Lowest, one NH removed | Highest, one NH removed | Without top 3 | Without top 5 | Urban, all | Rural ÷ urban |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024Q3 | 36 | 10.91% | 8.64% (without 555736) | 11.63% (without 056391) | 6.05% | 4.59% | 3.10% | 3.51× |
| 2024Q4 | 36 | 9.85% | 8.01% (without 555736) | 10.48% (without 056391) | 6.38% | 5.27% | 2.90% | 3.39× |
| 2025Q1 | 36 | 10.92% | 9.73% (without 555736) | 11.61% (without 056391) | 7.65% | 6.06% | 2.95% | 3.70× |
| 2025Q2 | 35 | 11.40% | 10.24% (without 555736) | 12.14% (without 056391) | 8.33% | 6.53% | 2.72% | 4.19× |
| 2025Q3 | 36 | 10.84% | 9.60% (without 055003) | 11.53% (without 056391) | 7.59% | 5.70% | 2.27% | 4.78× |
| 2025Q4* | 30 | 7.47% | 6.21% (without 056198) | 8.06% (without 056391) | 4.36% | 3.47% | 2.25% | 3.33× |
| 2026Q1 | 36 | 11.09% | 9.48% (without 056361) | 11.74% (without 056391) | 6.78% | 5.59% | 2.17% | 5.11× |
| 2026Q2 | 36 | 11.21% | 9.66% (without 056361) | 11.85% (without 056391) | 7.70% | 6.36% | 2.11% | 5.32× |


</details>

<details><summary>Table: the 5 biggest rural agency users, 2026Q2</summary>

| Facility ID | Nursing home | County | Residents | Agency share | Share of all rural agency hours | Chain |
|---|---:|---:|---:|---:|---:|---:|
| 056361 | Fortuna Rehabilitation And Wellness Center, Lp | Humboldt | 88 | 51.1% | 17.1% | one chain |
| 056198 | Kit Carson Nursing & Rehabilitation Center | Amador | 59 | 34.4% | 10.8% | chain 3 |
| 055003 | Eureka Rehabilitation & Wellness Center, Lp | Humboldt | 79 | 35.2% | 10.8% | one chain |
| 056296 | Crescent City Care Center | Del Norte | 81 | 30.9% | 9.5% | chain 4 |
| 555736 | Golden Sonora Care Center | Tuolumne | 188 | 10.7% | 7.6% | chain 2 |


</details>

## 4. Rural and urban NHs of similar size

![Agency use by NH size](charts/CA-rural-agency-by-size.png)

Rural NHs are smaller (median 62 residents vs
86 urban), so the comparison is made within size bands.
Size bands use each NH's average daily residents in the quarter. Some rural bands are small.

<details><summary>Table: all 8 quarters together (NHs counted once per band)</summary>

| Residents | Urban NHs | Urban pooled | Urban median NH-quarter | Rural NHs | Rural pooled | Rural median NH-quarter |
|---|---:|---:|---:|---:|---:|---:|
| Under 30 | 76 | 2.3% | 0.0% | 8 | 7.5% | 5.5% |
| 30–59 | 333 | 2.9% | 0.1% | 16 | 7.2% | 3.7% |
| 60–99 | 500 | 2.3% | 0.0% | 19 | 11.7% | 7.0% |
| 100+ | 335 | 2.7% | 0.0% | 2 | 12.8% | 5.5% |


</details>

<details><summary>Table: 2026Q2 only</summary>

| Residents | Urban NHs | Urban share | Rural NHs | Rural share |
|---|---:|---:|---:|---:|
| Under 30 | 56 | 1.4% | 6 | 8.7% |
| 30–59 | 282 | 2.0% | 11 | 13.5% |
| 60–99 | 458 | 1.8% | 17 | 11.7% |
| 100+ | 310 | 2.4% | 2 | 6.5% |


</details>

## 5. Do a few owners or chains explain it?

In part. One chain runs 4 rural NHs, all in Humboldt County, and they account for
34.5% of rural agency hours in 2026Q2. But:

- Its 35 urban NHs had an agency share of 0.9% in 2026Q2,
  against 2.1% for other urban NHs.
- Without that chain, rural is still 8.3% vs 2.1% urban.
- Among NHs with **no chain**, rural is 9.3% vs 3.2% urban.
- In 12 of 18 rural counties, at least one NH has an agency share above 5%.

Chains come from CMS's current Provider Information (November 2026) and are not named
here. A NH may have had a different owner in earlier quarters, so treat the earlier rows as
approximate.

<details><summary>Table: rural agency hours by chain, 2026Q2 (top 6)</summary>

| Chain | Rural NHs | Agency share | Share of all rural agency hours |
|---|---:|---:|---:|
| one chain | 4 | 32.2% | 34.5% |
| (no chain) | 12 | 9.3% | 18.2% |
| chain 2 | 2 | 13.1% | 13.5% |
| chain 3 | 1 | 34.4% | 10.8% |
| chain 4 | 1 | 30.9% | 9.5% |
| chain 5 | 5 | 4.5% | 5.8% |


</details>

<details><summary>Table: rural vs urban, with and without the biggest chain, by quarter</summary>

| Quarter | Rural, all | Rural without the chain | Rural, no chain only | Urban, no chain only | The chain's urban NHs | Urban, all |
|---|---:|---:|---:|---:|---:|---:|
| 2024Q3 | 10.91% | 12.45% | 4.02% | 4.25% | 0.00% | 3.10% |
| 2024Q4 | 9.85% | 9.90% | 5.03% | 4.00% | 0.55% | 2.90% |
| 2025Q1 | 10.92% | 9.05% | 5.04% | 3.76% | 2.72% | 2.95% |
| 2025Q2 | 11.40% | 9.24% | 6.01% | 3.75% | 2.78% | 2.72% |
| 2025Q3 | 10.84% | 7.70% | 5.22% | 3.07% | 2.06% | 2.27% |
| 2025Q4* | 7.47% | 7.47% | 5.87% | 2.88% | 0.00% | 2.25% |
| 2026Q1 | 11.09% | 7.42% | 7.01% | 2.90% | 1.00% | 2.17% |
| 2026Q2 | 11.21% | 8.34% | 9.31% | 3.18% | 0.85% | 2.11% |


In 2025Q4 most of the chain's NHs are missing from the CMS file.

</details>

<details><summary>Table: by ownership type, 2026Q2</summary>

| Ownership | Urban NHs | Urban share | Rural NHs | Rural share |
|---|---:|---:|---:|---:|
| For profit | 971 | 2.0% | 28 | 11.4% |
| Government | 25 | 5.5% | 6 | 15.6% |
| Non profit | 110 | 2.5% | 2 | 0.0% |


</details>

## 6. Rural ÷ urban agency share, by quarter

2024Q3 3.51×; 2024Q4 3.39×; 2025Q1 3.70×; 2025Q2 4.19×; 2025Q3 4.78×; 2025Q4* 3.33×; 2026Q1 5.11×; 2026Q2 5.32×

## 7. Hands-on HPRD and weekend drop: the same tests

![Rural vs urban, extreme NHs removed](charts/CA-rural-hprd-weekend-stress.png)

"Most extreme" means the rural NHs furthest in the direction of the gap: the **lowest**
hands-on HPRD, and the **highest** weekend drop. The median NH is the middle NH's own value.

- **Hands-on HPRD:** rural is below urban in every quarter. Without the 5 lowest rural NHs,
  the gap is +0.056 to +0.210 hours (urban minus rural). Median NHs:
  urban minus rural is +0.049 to +0.180 hours.
- **Weekend drop:** without the 5 highest rural NHs, rural minus urban is
  -1.0 to +1.8 points. Median NHs: rural minus urban is
  +0.5 to +5.3 points.

<details><summary>Table: hands-on HPRD, rural vs urban</summary>

| Quarter | NHs (rural / urban) | Rural | Urban | Rural median NH | Urban median NH | Rural, lowest with one NH removed | Rural, highest with one NH removed | Rural without 3 lowest | Rural without 5 lowest |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024Q3 | 36 / 1,098 | 3.876 | 4.042 | 3.793 | 3.924 | 3.843 (without 555200) | 3.914 (without 056296) | 3.944 | 3.987 |
| 2024Q4 | 36 / 1,103 | 3.831 | 4.077 | 3.825 | 3.942 | 3.805 (without 555200) | 3.866 (without 056296) | 3.905 | 3.938 |
| 2025Q1 | 36 / 1,101 | 3.844 | 4.089 | 3.787 | 3.968 | 3.822 (without 555200) | 3.874 (without 056296) | 3.908 | 3.949 |
| 2025Q2 | 35 / 1,103 | 3.817 | 4.099 | 3.825 | 3.959 | 3.797 (without 555209) | 3.848 (without 056296) | 3.888 | 3.922 |
| 2025Q3 | 36 / 1,093 | 3.824 | 4.123 | 3.824 | 3.969 | 3.800 (without 555209) | 3.845 (without 056296) | 3.882 | 3.913 |
| 2025Q4* | 30 / 1,026 | 3.849 | 4.112 | 3.911 | 3.960 | 3.820 (without 555420) | 3.895 (without 056296) | 3.954 | 3.997 |
| 2026Q1 | 36 / 1,101 | 3.846 | 4.105 | 3.804 | 3.962 | 3.810 (without 555420) | 3.869 (without 056296) | 3.907 | 3.939 |
| 2026Q2 | 36 / 1,106 | 3.930 | 4.121 | 3.856 | 3.978 | 3.893 (without 056198) | 3.956 (without 555777) | 3.995 | 4.025 |


</details>

<details><summary>Table: weekend drop, rural vs urban</summary>

| Quarter | NHs (rural / urban) | Rural | Urban | Rural median NH | Urban median NH | Rural, lowest with one NH removed | Rural, highest with one NH removed | Rural without 3 highest | Rural without 5 highest |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024Q3 | 36 / 1,098 | 11.25% | 6.76% | 8.68% | 5.86% | 10.01% (without 056391) | 12.00% (without 555736) | 9.75% | 8.60% |
| 2024Q4 | 36 / 1,103 | 9.88% | 6.43% | 7.87% | 5.45% | 8.79% (without 056391) | 10.77% (without 555736) | 8.47% | 7.58% |
| 2025Q1 | 36 / 1,101 | 9.46% | 6.30% | 7.11% | 5.35% | 8.16% (without 056391) | 10.17% (without 555736) | 7.03% | 6.03% |
| 2025Q2 | 35 / 1,103 | 9.17% | 6.38% | 9.46% | 5.37% | 8.02% (without 056391) | 9.89% (without 555736) | 7.35% | 6.63% |
| 2025Q3 | 36 / 1,093 | 8.23% | 6.39% | 7.93% | 5.39% | 7.23% (without 056391) | 8.81% (without 555736) | 6.33% | 5.73% |
| 2025Q4* | 30 / 1,026 | 9.37% | 5.81% | 10.13% | 4.87% | 8.14% (without 056391) | 10.22% (without 555736) | 7.22% | 6.48% |
| 2026Q1 | 36 / 1,101 | 7.68% | 5.86% | 7.03% | 4.96% | 7.10% (without 056391) | 8.34% (without 555736) | 6.57% | 5.24% |
| 2026Q2 | 36 / 1,106 | 7.78% | 6.11% | 5.57% | 5.11% | 6.83% (without 056391) | 8.54% (without 555736) | 6.12% | 5.15% |


</details>

## 8. Bad days, unrounded

Bad days are a supporting signal. The ratio is rural divided by urban.

| Quarter | Rural, all NHs | Urban, all NHs | Ratio | Rural, 20+ residents | Urban, 20+ residents | Ratio | NHs (rural / urban), 20+ |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2024Q3 | 4.8036% | 0.9781% | 4.91× | 3.0505% | 0.8964% | 3.40× | 31 / 1,078 |
| 2024Q4 | 3.2911% | 0.8002% | 4.11× | 2.4194% | 0.7441% | 3.25× | 31 / 1,084 |
| 2025Q1 | 3.8272% | 0.6389% | 5.99× | 3.0108% | 0.5922% | 5.08× | 31 / 1,081 |
| 2025Q2 | 3.8619% | 0.6775% | 5.70× | 2.4105% | 0.5910% | 4.08× | 31 / 1,084 |
| 2025Q3 | 3.5326% | 0.6136% | 5.76× | 1.9635% | 0.5349% | 3.67× | 31 / 1,073 |
| 2025Q4* | 3.9855% | 0.5022% | 7.94× | 3.2609% | 0.4152% | 7.85× | 26 / 1,008 |
| 2026Q1 | 2.8704% | 0.5551% | 5.17× | 1.6129% | 0.4878% | 3.31× | 31 / 1,082 |
| 2026Q2 | 2.5641% | 0.5823% | 4.40× | 1.5952% | 0.5026% | 3.17× | 31 / 1,089 |


**Correction:** my earlier chat summary said rural bad days were "less than 3 times" urban once
NHs under 20 residents are left out (1.6% vs 0.5%). The unrounded figures are 1.5952% vs
0.5026%, which is **3.17 times**, and the ratio is above 3 in every quarter. With all NHs
the ratio is 4.4 in 2026Q2 and 4.1–7.9 across quarters.
