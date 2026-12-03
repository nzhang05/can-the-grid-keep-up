# Flexible data centers (v4)

Status: **proposed 2026-12-03**, for review. Values live in
[`config/assumptions.yaml`](../config/assumptions.yaml) under `flexibility`; every assumption is in
the [register](assumptions.md) (section I). Run `uv run gridkeepup flex`; results are saved to
`data/derived/flex_*.csv`.

## The question

v3 found the mid case short of Texas's reliability standard every year, by about 9 GW of firm
capacity in 2030. v4 asks: if new data centers pause in the few riskiest hours of the year, how
much of that gap closes, how many hours does it take, and what is it worth compared with
building gas peakers?

## Result (mid case)

Expected rotating-outage events a year (standard 0.1), split into ordinary weather and a
Uri-like storm (weighted at its 2% yearly chance):

| Curtailment allowed | 2026 | 2027 | 2028 | 2029 | 2030 |
| --- | --- | --- | --- | --- | --- |
| None: ordinary + Uri-like | 0.05 + 0.09 | 0.19 + 0.10 | 0.08 + 0.10 | 0.27 + 0.10 | 0.50 + 0.12 |
| 0.25% of the year | 0.04 + 0.09 | 0.05 + 0.10 | 0.00 + 0.10 | 0.01 + 0.10 | 0.01 + 0.12 |
| 0.5% | 0.04 + 0.09 | 0.05 + 0.09 | 0.00 + 0.08 | 0.01 + 0.10 | 0.01 + 0.12 |
| 1% | 0.04 + 0.09 | 0.05 + 0.09 | 0.00 + 0.06 | 0.01 + 0.07 | 0.01 + 0.08 |

Firm capacity missing (-) or to spare (+) against the standard, GW:

| Curtailment allowed | 2026 | 2027 | 2028 | 2029 | 2030 |
| --- | --- | --- | --- | --- | --- |
| None | -1.3 | -3.1 | -1.9 | -5.2 | -8.8 |
| 0.25% | -1.1 | -1.9 | -0.4 | -4.3 | -8.4 |
| 0.5% | -0.9 | -1.3 | +1.2 | -2.3 | -5.4 |
| 1% | -0.9 | -1.3 | +2.4 | +2.0 | +0.8 |

What it says:

- **Flexible data centers wipe out ordinary-weather risk.** Even at 0.25% (data centers pausing
  in about 7 to 8 hours a year to 2029, 19 in 2030), ordinary-weather risk falls to 0.01
  events a year or less from 2028.
- **A Uri-like storm alone uses up the standard.** At its 2% yearly chance it adds 0.08 to 0.12
  events a year on its own, whatever happens in ordinary weather. In such a storm the shortfall
  is larger than all the new data center load, so pausing it helps only at the 1% level.
- **At 1%, the mid case meets the standard from 2028 to 2030.** 2026-2027 stay about 1 GW short:
  there are few new data centers yet, so there is little flexible load to pause.
- **It is worth far more than it costs to provide.** In 2030, pausing up to 1% closes the whole
  8.8 GW gap. Building gas peakers instead would cost about $2.8 billion a year. The data
  centers would give up about 190 GWh a year (pausing in about 32 hours), so the flexibility is worth about
  $14,000 per MWh not used: nearly three times ERCOT's $5,000/MWh price cap. At 0.5% the figures
  are 3.3 GW, $1.1 billion and about $8,400 per MWh.

## How realistic is it?

"Pausing" means cutting what a data center draws from the grid, not switching it off. There
are three ways: hold work that can wait (AI training, batch jobs); move requests that can't wait
(chatbot answers) to data centers in other regions; or run on-site backup generators. Field
trials (EPRI DCFlex with Emerald AI, Phoenix 2025 and London 2026) cut a GPU cluster's power by
25% for three hours and by up to 40% with urgent work still running. Google had signed 1 GW of
data center demand response with US utilities by March 2026.

The headline assumes all new data center load can step down, which is the optimistic end.
Ember (Oct 2026) estimates about 87% of 2030 data center capacity runs latency-sensitive work
such as inference, and finds backup generation a far bigger lever than shifting work. So the
model also runs smaller flexible shares (1% budget, firm gap in GW):

| Flexible share | 2026 | 2027 | 2028 | 2029 | 2030 |
| --- | --- | --- | --- | --- | --- |
| None | -1.3 | -3.1 | -1.9 | -5.2 | -8.8 |
| 15% | -1.3 | -2.7 | -1.3 | -4.1 | -7.2 |
| 50% | -1.1 | -2.1 | +0.2 | -1.3 | -3.5 |
| 100% | -0.9 | -1.3 | +2.4 | +2.0 | +0.8 |

What matters is how many megawatts can come off, not for how many hours: at 15% or 50%,
doubling the budget to 2% changes nothing in 2030. A fair reading: flexibility closes the gap
only if most new data centers can step down, and backup power is the likelier way they do.

## How it works

The v3 hourly model, with one change: in each weather year, new data center load can come off in
the riskiest hours.

1. **Who is flexible.** All new data center load connected from 2026 (`flexible_share` 1.0).
   Texas's SB 6 (2025) requires loads of 75 MW or more connecting from 2026 to accept
   curtailment in firm load shed, and sets up a voluntary program where they ramp down or switch
   to backup generation when ERCOT asks.
2. **How much.** A budget: the share of that load's yearly energy (at full uptime) that may be
   cut. Three levels, the ones Duke's Nicholas Institute used in "Rethinking Load Growth" (2025):
   0.25%, 0.5% and 1% (22, 44 and 88 hours a year at full curtailment).
3. **When.** After batteries, the hours where need most exceeds what plants can cover with high
   confidence are cut first, until the budget runs out (the model knows the year's weather in
   advance; ERCOT forecasts tight days a day or more ahead).
4. **Firm gap.** The firm capacity (a perfectly reliable plant) still needed to reach 0.1
   events a year, with data centers flexible.
5. **Value.** Gap closed x ERCOT's 2026 cost of a new gas peaker ($288 per kW a year, Brattle /
   Sargent & Lundy), grossed up for peaker outages (9.2%); divided by the energy the data
   centers give up = the value per MWh not used.

For comparison, Duke's study found 10 GW of new load could join ERCOT at 0.5% curtailment.
This model asks a different question (closing a reliability gap rather than filling headroom
against today's peak), so the numbers are not directly comparable.

## Key inputs

| Input | Value | Source |
| --- | --- | --- |
| Flexible share of new data center load | 100% | SB 6 (2025): loads of 75 MW+ connecting from 2026 |
| Curtailment budgets | 0.25%, 0.5%, 1% of yearly energy | Duke Nicholas Institute, Rethinking Load Growth (2025) |
| Peaker cost | $288 per kW a year (2026 dollars, 2030 entry) | Brattle / S&L, 2026 ERCOT CONE study |
| Price cap for comparison | $5,000 per MWh | PUCT, 16 TAC 25.509 |

## What this does not cover

- What data centers actually lose when they pause (compute revenue, backup fuel, emissions):
  the value per MWh is a ceiling on what flexibility is worth, not its cost.
- Notice and duration limits on each event (the budget is yearly only).
- Flexibility of existing large loads (crypto mining already curtails and is in the load
  history) and of other new large loads (about 10% of the queue).
- Backup generators' permits and fuel limits during long storms.
