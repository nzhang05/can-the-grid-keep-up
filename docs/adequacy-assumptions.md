# Hourly adequacy (v3)

Status: **decided 2026-12-02**; terminology, the full three-part standard and validation added 2026-12-03 after an external review. Values live in
[`config/assumptions.yaml`](../config/assumptions.yaml) under `adequacy`; every assumption is
in the [register](assumptions.md) (section H). Values computed from data are recomputed by
`uv run gridkeepup derive` ([derived-values.md](derived-values.md)). Run
`uv run gridkeepup adequacy`; results are saved to `data/derived/adequacy_*.csv`.

## The question

v1 says how much load data centers add; v2 says how much generation gets built. Neither says
whether the lights stay on at 9 pm on a still August evening, or at 8 am in an ice storm.
v3 replays every hour of real weather on each future year's grid and asks: how often would
ERCOT have to rotate outages?

## Result

Expected loss-of-load events per year (an event = a day ERCOT would have to shed firm load).
Texas's standard is **0.1**: one event in ten years.

| Demand | Supply | 2026 | 2027 | 2028 | 2029 | 2030 |
| --- | --- | --- | --- | --- | --- | --- |
| Mid | Mid | 0.14 | 0.29 | 0.18 | 0.37 | **0.62** |
| Mid | Low | 0.16 | 0.54 | 0.53 | 0.97 | 3.20 |
| Mid | High | 0.14 | 0.24 | 0.12 | 0.19 | 0.34 |
| Low | Mid | 0.14 | 0.17 | 0.08 | 0.09 | 0.10 |
| High | Mid | 0.15 | 0.47 | 0.72 | 3.64 | 21.84 |

Round-the-clock load the grid could add (+) or would have to shed in risky hours (-) to meet
the standard, GW:

| Demand | Supply | 2026 | 2027 | 2028 | 2029 | 2030 |
| --- | --- | --- | --- | --- | --- | --- |
| Mid | Mid | -1.3 | -3.1 | -1.9 | -5.2 | -8.8 |
| Mid | Low | -1.5 | -4.8 | -4.6 | -7.2 | -11.5 |
| Mid | High | -1.3 | -2.7 | -0.9 | -3.3 | -5.4 |
| Low | Mid | -1.3 | -1.9 | +1.2 | +0.4 | -0.5 |
| High | Mid | -1.3 | -4.5 | -6.0 | -13.4 | -22.2 |

What it says:

- **The mid case misses the standard every year, and the gap widens**: from 1-3 GW of load
  that would need to come off in the riskiest hours in 2026-2028 to about 9 GW by 2030.
- **Why it widens: new gas can't arrive in time.** Gas projects not yet committed cannot come
  online before 2032 (turbine backlog, see supply-assumptions.md), while data centers and other
  load keep growing. Batteries (1.7 hours) cover short peaks but not long tight evenings.
- **Winter is most of the risk until 2029** (88-97% in December-February: Elliott-like and
  Uri-like storms); by 2030 summer evenings carry about a third (winter 68%).
- **A Uri-like week** would leave about 250 GWh unserved in 2026 and about 870 GWh by 2030 in
  the mid case (weighted at a 2% chance a year).
- **Even high supply misses the standard** after 2027, and high demand reaches 24 GW short by 2030.
- ERCOT's own trial reliability assessment for 2026 also found the standard is not met: its
  consultant estimated 15 GW of perfect capacity needed in 2026, with a much higher load
  forecast than this model's.
  [ERCOT SAWG, Feb 2026](https://www.ercot.com/files/docs/2026/01/30/15.-260204-SAWG-presentation-to-WMS-v1.pdf)

## Terminology

A **loss-of-load event** is counted as a day on which available supply falls short of load
plus 1,500 MW of reserves at least once, the point where ERCOT orders rotating outages (EEA3).
**LOLE** is the expected number of such event-days a year over the weather years (the usual
convention: each day's highest hourly chance, summed). 0.62 means about 6.2 expected
event-days per decade. It is a frequency, not a probability of blackouts, and says nothing on
its own about how long or deep events are, so the model reports five numbers:

| Mid case | 2026 | 2027 | 2028 | 2029 | 2030 |
| --- | --- | --- | --- | --- | --- |
| How often: LOLE, events a year (standard 0.1) | 0.14 | 0.29 | 0.18 | 0.37 | 0.62 |
| How long in total: expected hours short a year (LOLH) | 1.1 | 2.3 | 1.7 | 3.7 | 4.9 |
| Prolonged: chance of an event lasting 12+ hours (standard 1%) | 0.71% | 5.65% | 4.94% | 13.82% | 16.09% |
| How deep: expected load shed, GWh a year (average MW when short) | 5 (4,800) | 8 (3,600) | 7 (3,900) | 15 (4,000) | 30 (6,100) |
| Too deep to rotate: chance shed exceeds the rotatable amount (standard 1%) | 0.18% | 1.03% | 0.52% | 1.98% | 2.00% |

Load shed is counted down to the 1.5 GW reserve ERCOT protects.

## All three parts of the Texas standard (added after review)

16 TAC 25.508(b) requires all three, the last two with a 1% exceedance tolerance:

| Mid case | 2026 | 2027 | 2028 | 2029 | 2030 |
| --- | --- | --- | --- | --- | --- |
| Frequency: LOLE (limit 0.1) | 0.14 | 0.29 | 0.18 | 0.37 | 0.62 |
| Duration: chance an event lasts 12+ hours (limit 1%) | 0.71% | 5.65% | 4.94% | 13.82% | 16.09% |
| Magnitude: chance shed exceeds the rotatable amount (limit 1%) | 0.18% | 1.03% | 0.52% | 1.98% | 2.00% |

- The rotatable amount follows ERCOT's method (report to the PUCT, Feb 2025): 20% of the
  75th-percentile winter base load forecast. Here: 20% of the 75th percentile of the weather
  years' winter peaks of non-data-center load, 16.5 GW in 2026 rising to 18.0 GW in 2030.
- An event lasts 12+ hours if available supply is below every hour's need in some 12-hour
  window. The thermal outage state is held fixed within an event (the same convention as the
  daily LOLE count). Annual chance = 1 - product over days of (1 - that day's chance); the
  Uri-like storm is weighted by its 2% yearly chance.
- **The duration limit is failed by a wider margin than frequency**, driven by long winter
  storms (the 2022 weather year, Elliott). Magnitude is just over its limit in 2027 and from 2029,
  driven by the Uri-like storm. The firm-capacity gap ("headroom") is measured against frequency only, so
  it understates what the full standard would require.

## How reliable are the numbers? (added after review)

Run `uv run gridkeepup validate`; results in `data/derived/validation_*.csv`.

The outage maths is exact (a capacity outage probability table is a convolution, not a Monte
Carlo draw), so there is no simulation noise and no random seed. The uncertainty is in the
inputs and in having seven weather years.

**Out-of-sample calibration.** Fitted on 2019-2023 only, the calibration term is 5.6 GW (vs
5.7 GW on all years). The model then expects 0.32 emergency days in 2024 and 0.01 in 2025;
ERCOT declared none. Leaving out one year at a time, the term stays between 5.45 and 6.6 GW;
predicted days for the left-out year: 2019 0.22 (actual 2), 2020 0.31 (0), 2021 0.02 (0),
2022 0.37 (0), 2023 1.81 (1), 2024 0.32 (0), 2025 0.01 (0). Total 3.05 vs 3 actual, but the
model puts too little risk in 2019 and too much in 2022. Without the term it expects 87 days
against 3.

**Winter Storm Uri.** On the 2021 fleet and Uri's rebuilt demand, with the model's 14 GW of
storm outages, the model expects 4.0 days with load shed, 39 hours and 185 GWh. ERCOT ordered
rotating outages on 4 days (15-18 Feb 2021) for about 70 hours, peaking at 20 GW, after losing
far more plants than the model assumes. The model gets the days right but understates how
deep and long such a storm is, so its Uri-like contribution is if anything low.

**Seven weather years.** Resampling them (the Uri-like storm held at its 2% weight), the 90%
range for mid-case LOLE is 0.09-0.24 in 2026 and 0.15-1.11 in 2030. In 2026, 77% of resamples
are above 0.1; from 2027, all are.

**Against ERCOT's own assessment.** ERCOT's December 2026 probabilistic study (SERVM, 46
weather scenarios, about 6,000 simulations a year; data centers modelled as fully responsive),
as reported in trade press from the 2 Dec 2026 WMS meeting, puts 2028 at 6.89 loss-of-load
days a year (0.38 in its 2024 study), about 21 hours short and about 93 GWh unserved. ERCOT
attributes the rise mainly to higher loads from an updated econometric base forecast.

| 2028 | LOLE (days/yr) | LOLH (h/yr) | Unserved energy (GWh/yr) |
| --- | --- | --- | --- |
| ERCOT, Dec 2026 | 6.89 | ~21 | ~93 |
| This model, mid case | 0.18 | 1.7 | 6.5 |
| This model, mid case + 11.4 GW round-the-clock load | 6.89 | 24.5 | 95 |

Matching ERCOT's LOLE with extra load also lands close to its other two metrics, which this
model was not tuned to. So the two models agree on how the grid behaves and differ on how much
load there will be. At that load, 81% of the risk is in summer (vs 4% in the mid case). Run
`validation.ercot_benchmark()`; ERCOT's figures are in `data/manual/ercot_reference.csv`,
flagged unverified until checked against the meeting materials.

The same meeting reported that queue batteries without signed interconnection agreements have
moved from 2027-2028 to 2029, and that solar targets have slipped about a year. This model
reads the October 2026 GIS report (published 2 Nov 2026), so those dates are already in its
supply timing.

**One change at a time** (mid case, firm capacity short (-) or spare (+), GW):

| Case | 2026 | 2027 | 2028 | 2029 | 2030 |
| --- | --- | --- | --- | --- | --- |
| Base | -1.3 | -3.1 | -1.9 | -5.2 | -8.8 |
| Calibration term -1 GW (4.7 GW) | -2.3 | -4.1 | -2.9 | -6.2 | -9.9 |
| Calibration term +1 GW (6.7 GW) | -0.4 | -2.1 | -0.9 | -4.1 | -7.8 |
| Energization pause one year longer | -1.3 | -2.3 | +0.0 | -2.5 | -6.6 |
| Construction capped at 15.3 GW a year (ERCOT's record) | -1.3 | -3.1 | -4.5 | -7.6 | -11.7 |
| Construction capped at 20 GW a year | -1.3 | -3.1 | -3.3 | -6.4 | -10.1 |

The calibration term moves the result by about 1 GW per GW. A longer pause delays the problem
by about a year. Capping construction at the record pace makes 2030 worse by about 3 GW (LOLE
2.15). None of these brings 2030 under the standard.

## How it works

For each year, scenario pair and weather year (2019-2025), hour by hour:

1. **Load** = that hour's real ERCOT load (EIA-930), scaled to the 2026 level (+2.9% a year,
   ERCOT's peak growth 2019-2026), grown at 1.2 / 2.2 / 3.2% a year to the future year, plus
   new data center load from v1 at its peak value in every hour.
2. **Wind and solar** = that hour's real output per MW installed at the time, times v2's
   capacity for the year. Hydro as it was.
3. **Firm extras**: private use networks at ERCOT's net export (3.2 GW summer, 4.3 GW winter)
   and 5.7 GW of calibrated unmodeled resources (below).
4. **Batteries** shave the tightest hours of the next day with the energy on hand and recharge
   when thermal plants can cover it safely (99.99% confidence). In v4, flexible data centers
   pause next, in the same hours.
5. **Thermal plants** (gas, coal, nuclear) fail at random at their forced outage rates; a
   capacity outage table gives the exact chance that what is left is not enough. Winter storms
   add correlated outages.
6. A shortfall is when load plus 1,500 MW of reserves exceeds supply (ERCOT's point for rotating
   outages).

## Calibration: the model first saw far too much risk

Run on 2019-2025 as they actually happened (each year's real load and fleet), the uncalibrated
model expected **87 emergency days**. ERCOT declared **3** (EEA1 twice in August 2019, EEA2 on
6 September 2023; none in 2024 or 2025), with no rotating outages outside Uri. The model misses
resources that show up in tight hours: imports over DC ties, emergency demand response and load
resources, conservation appeals, and plants that fail less at peak than their annual averages.

Rather than guess each one, the model adds one block of firm supply, **5.7 GW**, fitted so its
expected emergency days in 2019-2025 equal 3 (reserve threshold 2,300 MW to 2023, 2,500 MW from
2024). Model days by year with it: 2019 0.61, 2020 0.27, 2021 0.01, 2022 0.34, 2023 1.47,
2024 0.28, 2025 0.01, so it also puts the risk in the right years (2023 and 2019). With five
years it was 5.6 GW, so adding 2024-2025 barely moved it. It is held constant to 2030. Plus or
minus 1 GW moves mid-case 2030 risk by about plus or minus 0.2 events a year; no reasonable
value brings the mid case under the standard.

## Key inputs

| Input | Value | Source |
| --- | --- | --- |
| Reliability standard | 0.1 loss-of-load events a year | PUCT, 16 TAC 25.508 |
| Reserve at which firm load is shed | 1,500 MW | ERCOT EEA3 procedure |
| Forced outage rates | combined cycle 5.7%, coal 14.1%, other 9.2%, nuclear 3% (judgment) | NERC 2026 State of Reliability |
| Winter storm thermal outages | Elliott 14 GW, Heather 7 GW; Uri at Elliott's level | CSIS citing GridStatus.io |
| Uri demand if served | 76,819 MW peak | ERCOT estimate |
| Uri-like storm chance | 2% a year | Texas state climatologist |
| Battery round trip | 82% | EIA (2019 fleet) |
| Private use network net export | 3,194 MW summer, 4,283 MW winter | ERCOT CDR May 2025 |

## What this does not cover

- Transmission limits inside ERCOT, and gas supply problems beyond the storm outages.
- PUCT's duration and magnitude criteria (only frequency is tested).
- Data centers that can curtail (SB 6 lets ERCOT curtail new large loads in emergencies),
  on-site generation, and other flexibility: **v4**.
- Only seven weather years: rare heat and cold beyond them is represented only by the Uri week.
