# Hourly adequacy (v3)

Status: **decided 2026-12-02**. Values live in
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
