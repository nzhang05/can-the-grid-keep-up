# Flexible data centers (v4)

Status: **proposed 2026-12-03, revised the same day after an external review.** Values live in
[`config/assumptions.yaml`](../config/assumptions.yaml) under `flexibility`; every assumption is in
the [register](assumptions.md) (section I). Run `uv run gridkeepup flex`; results are saved to
`data/derived/flex_share.csv` (main) and `flex_by_year.csv` (curtailment budgets).

## What changed after review

- **Ember attribution corrected.** The earlier text called 15% "roughly the share Ember
  considers shiftable". Ember's actual estimate is **3%** of 2030 data center capacity available
  for load shifting (6.5% before adjusting for ~48% utilisation). 15% is now labelled an
  optimistic judgment.
- **Scenarios are now by how much load can step down** (3%, 6.5%, 15%, 50%, 100%), not by
  how many hours. The model showed that megawatts, not hours, are the constraint.
- **Load shifting and backup generation are separated** in the scenario labels and sources.
- **Value is shown as a capacity value** (peakers avoided, $ a year, $ per kW-year of flexible
  load). The earlier "$ per MWh not used vs the $5,000 price cap" comparison divided an
  annual capacity cost by a small amount of energy; it is dropped as misleading.
- **"100% flexible" is no longer the headline.** It is labelled a theoretical maximum. The
  headline is 50% (load shifting plus backup generators), with 3% as the load-shifting-only
  case.

## The question

v3 found the mid case short of Texas's reliability standard every year, by about 9 GW of firm
capacity in 2030. v4 asks: if part of new data center load can step down off the grid in the
riskiest hours, how much of that gap closes, and what is it worth compared with building gas
peakers?

## Three ways to step down

| Way | What it is | Evidence | Limits |
| --- | --- | --- | --- |
| Load shifting | Slow or reschedule work that can wait (AI training, batch jobs) | Field trials (EPRI DCFlex / Emerald AI, Phoenix 2025, London 2026): a GPU cluster cut power 25% for three hours, up to 40% | Most capacity serves users in real time. Ember (Oct 2026): 87% latency-sensitive; 3% of 2030 capacity available for shifting |
| Moving work | Send requests to data centers in other regions | Operator practice | Needs spare capacity elsewhere; not modelled separately |
| Backup generators | Run on-site generation; computers stay on, grid load drops | Ember's Texas example: two campuses (~5.6 GW) could relieve 0.55 GW by shifting vs up to 2.7 GW on on-site generation | Fuel, air permits, emissions, especially in a multi-day storm |

Texas law: SB 6 (2025) requires new loads of 75 MW or more to be able to be curtailed during
firm load shed, requires sites with backup generation covering at least half their load to
disclose it, and lets ERCOT direct them to run it or curtail in an emergency. ERCOT is still
writing the procedures (workshop Oct 2026). Google had contracted 1 GW of data center demand
response with US utilities by March 2026.

## Scenarios

Share of new data center load (connected from 2026) that can step down, each with a budget of
1% of its yearly energy (88 hours at full cut; rarely binding):

| Scenario | Basis |
| --- | --- |
| 3%: load shifting (Ember) | Ember (Oct 2026): 3% of 2030 capacity available for load shifting, after ~48% utilisation |
| 6.5%: load shifting, theoretical | Ember: 6.5% before the utilisation adjustment |
| 15%: optimistic load shifting | Judgment: about all capacity not running latency-sensitive work |
| 50%: load shifting + backup generators (headline) | Ember's Texas example (~58% together); SB 6 disclosure threshold for backup generation (50% of load) |
| 100%: theoretical maximum | Upper bound, not a forecast |

## Result (mid case)

Firm capacity missing (-) or to spare (+) against the 0.1 LOLE standard, GW:

| Share that can step down | 2026 | 2027 | 2028 | 2029 | 2030 |
| --- | --- | --- | --- | --- | --- |
| None | -1.3 | -3.1 | -1.9 | -5.2 | -8.8 |
| 3% | -1.3 | -3.1 | -1.7 | -4.8 | -8.6 |
| 6.5% | -1.3 | -2.9 | -1.5 | -4.6 | -8.2 |
| 15% | -1.3 | -2.7 | -1.3 | -4.1 | -7.2 |
| 50% | -1.1 | -2.1 | +0.2 | -1.3 | -3.5 |
| 100% | -0.9 | -1.3 | +2.4 | +2.0 | +0.8 |

Expected loss-of-load events a year (LOLE), ordinary weather + Uri-like storm:

| Share | 2026 | 2027 | 2028 | 2029 | 2030 |
| --- | --- | --- | --- | --- | --- |
| None | 0.14 | 0.29 | 0.18 | 0.37 | 0.62 |
| 3% | 0.14 | 0.28 | 0.17 | 0.36 | 0.58 |
| 50% | 0.14 | 0.20 | 0.09 | 0.13 | 0.17 |
| 100% | 0.13 | 0.14 | 0.07 | 0.07 | 0.09 |

What it says:

- **Load shifting alone barely helps.** At Ember's 3%, the 2030 gap shrinks from 8.8 to
  8.6 GW.
- **Backup generators are what could matter.** If half of new data center load can step down,
  the 2030 gap falls to 3.5 GW and ordinary-weather risk from 0.50 to 0.07 events a year.
- **A Uri-like storm alone still uses up most of the standard** (0.06-0.12 events a year on its
  own): in such a storm the shortfall is larger than the flexible load.
- **Megawatts, not hours, are the constraint.** With all new load flexible, a 0.25% budget
  (~20 hours a year in 2030) already removes most ordinary-weather risk; with less load
  flexible, doubling the budget changes nothing.

## What it's worth (2030): for the grid, and for the operator

| Scenario | Flexible GW | Shortfall closed | Peakers avoided | System value, $M/yr at $288 | at $340 | System value per flexible kW, $/kW-yr | Operator: power not bought, at most $M/yr | Hours with cuts |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 3% | 0.4 | 0.2 | 0.2 | 62 | 73 | 177 | 48 | 28 |
| 6.5% | 0.8 | 0.6 | 0.6 | 186 | 219 | 245 | 101 | 28 |
| 15% | 1.8 | 1.6 | 1.7 | 496 | 585 | 283 | 210 | 28 |
| 50% | 5.8 | 5.3 | 5.8 | 1,673 | 1,975 | 286 | 556 | 28 |
| 100% | 11.7 | 8.8 | 9.6 | 2,775 | 3,276 | 238 | 971 | 32 |

**System value** is an estimated annual opportunity, not guaranteed savings. Shortfall closed
(capped at the gap) / (1 - 9.2% peaker outage rate) = GW of gas peakers avoided; x the
Brattle / S&L 2026 ERCOT CONE for a frame CT entering in 2030 ($288/kW-year level-real in 2026
dollars; $340 assuming constant nominal revenues over 20 years). 8.8 GW x $288 = $2.53
billion; the gross-up for peaker outages makes it $2.78 billion. It is only real if ERCOT and
developers actually build less because the flexibility is dependable. ERCOT has no capacity
payment, so the value reaches consumers through lower scarcity prices and fewer new plants.

**What the operator captures** is a separate, smaller question:

1. Power it does not buy while stepped down. Upper bound: every curtailed MWh at the
   $5,000/MWh price cap (HCAP; PUCT 16 TAC 25.505), the column above. Real prices in most of
   those hours are lower.
2. Payments from ERCOT demand-response or ancillary services, or a contract with a utility.
   Not estimated.
3. A faster or larger grid connection in exchange for being curtailable. Often worth the most
   to a developer; not priced.

Not counted: what stepping down costs the operator (lost compute, backup fuel, emissions).

## How it works

The v3 hourly model, with one change: in each weather year, after batteries, the flexible part
of new data center load comes off in the hours where need most exceeds what plants cover with
99.99% confidence, until its yearly budget runs out. The model knows each year's weather in
advance (ERCOT forecasts tight days a day or more ahead), so this is an upper bound on how well
cuts are targeted. The firm gap is the firm capacity still needed to reach 0.1 events a year
with data centers flexible and any extra load firm.

The budget runs (`flex_by_year.csv`, all new load flexible, 0.25% / 0.5% / 1% of yearly energy,
the levels in Duke's "Rethinking Load Growth", 2025): 2030 firm gap -8.4 / -5.4 / +0.8 GW.

## What this does not cover

- What data centers lose when they step down (compute revenue, backup fuel, emissions).
- Notice and duration limits on each event (the budget is yearly only).
- Flexibility of existing large loads (crypto mining already curtails and is in the load
  history) and of other new large loads (about 10% of the queue).
- Backup generators' permits and fuel limits during long storms; whether gas supply to them
  holds in a Uri-like freeze.

## One site: the calculator (dashboard section 7)

For a single data center the dashboard combines three resources, each with its own duration:
shifting work (default 3% of the site for 3 hours), an on-site battery and backup generators
(default 50% of the site, 48 hours of fuel). Each counts for its **capacity credit**: the firm
MW it replaces on the 2030 mid-case grid, from the change in headroom when a 1,000 MW resource
of that duration is added after batteries (`gridkeepup sitecredit`):

| Lasts | 1 h | 2 h | 4 h | 6 h | 8 h | 12 h | 24 h | 48 h | No limit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Capacity credit | 5% | 7% | 10% | 15% | 32% | 56% | 56% | 93% | 93% |
| Hours called a year | 10 | 11 | 13 | 15 | 16 | 17 | 20 | 23 | 32 |

Short resources count for little on a 2030 grid that already has about 68 GW of batteries:
the shortfalls left are long winter-storm events. Generators with two days of fuel count for
almost as much as a plant. Credits are resolved to about 2.5 percentage points.

**Firm vs conditional.** A battery is firm. Shifting work is conditional unless contracted and
tested. Generators are firm only if permitted for grid emergencies, tested under full load and
fuel-secure in a winter storm, and they break down 9.2% of the time. Only firm MW gets the
system value; conditional MW is shown as the upside if it were verified. Running costs
(generator fuel and wear, lost compute) are illustrative inputs the user sets.
