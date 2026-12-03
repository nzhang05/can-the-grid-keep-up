# Can the grid keep up?

**How much power will Texas's planned data centers need, where will it come from, and can
the ERCOT grid serve them in every hour?** An open, reproducible model, built in public.

**Live dashboard: [can-the-grid-keep-up.streamlit.app](https://can-the-grid-keep-up.streamlit.app/)**

ERCOT is tracking several hundred gigawatts of large-load connection requests, mostly data
centers, against an all-time peak demand of about 85 GW. Most of those requests will never
connect. This project estimates how much will, what generation gets built to serve it, and
whether supply covers demand hour by hour, in normal and extreme weather.

## Status

| Version | Scope | Status |
| --- | --- | --- |
| v0 | Data foundations: fetchers, cleaning, manual inputs, first chart | done |
| v1 | Demand: low / mid / high data center GW by year to 2030, cross-checked against Epoch AI | done |
| v2 | Supply: what gets built, by fuel, to 2030 (EIA-860M + ERCOT queue timed by completion history) | done |
| v3 | Hourly adequacy: expected rotating-outage events and headroom, every hour of seven weather years | done |
| v4 | Flexibility analysis and dashboard launch | done ([live](https://can-the-grid-keep-up.streamlit.app/)) |
| v4.1 | Review fixes (queue, Ember, full Texas standard, validation), scenario explorer, site flexibility calculator | done |

## Quick start

Requires [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/nzhang05/can-the-grid-keep-up.git
cd can-the-grid-keep-up
uv sync
cp .env.example .env          # then paste your free EIA API key after EIA_API_KEY=
uv run gridkeepup check       # what's configured, what's on disk
uv run gridkeepup fetch all   # EIA-930 hourly data + EIA-860M generator inventory
uv run gridkeepup build       # load everything into data/grid.duckdb
uv run gridkeepup quality     # data quality report
uv run gridkeepup demand      # v1 demand scenarios
uv run gridkeepup crosscheck  # v1 vs Epoch AI's Texas data centers
uv run gridkeepup supply      # v2 capacity by fuel and year
uv run gridkeepup adequacy    # v3 hourly test (about 2 minutes)
uv run gridkeepup chart v1    # writes outputs/v1_demand_scenarios.html
uv run --with kaleido gridkeepup chart story   # the six story charts, HTML + PNG
uv run streamlit run app/streamlit_app.py
```

The dashboard reads only the committed results in `data/derived/`, so it runs without the raw
data or an EIA key. To publish it: on Streamlit Community Cloud, create an app from this repo
with `app/streamlit_app.py` as the main file (`requirements.txt` installs the package).

Get an EIA API key (free, instant) at <https://www.eia.gov/opendata/register.php>.
Your `.env` file is git-ignored, so the key never leaves your machine.

## The story in eight charts

| # | Chart | Finding (mid case) |
| --- | --- | --- |
| 1 | Demand funnel | 496 GW of large-load requests reviewed by ERCOT (194 GW conditionally included); about 12 GW draws at the 2030 summer peak |
| 2 | Supply bridge | 176 GW installed today to 273 GW in 2030, mostly batteries and solar; gas only +6 GW |
| 3 | A day on the 2030 grid | An Elliott-like cold day comes up short for 11 hours as batteries run out |
| 4 | Evening ramp | What gas, coal, nuclear and batteries must pick up each summer evening grows from 40 to 59 GW |
| 5 | Risk calendar | 97% of expected unserved energy is in winter storms, the rest on late-summer nights |
| 6 | The gap | 1-3 GW short of Texas's reliability standard through 2028, about 9 GW by 2030; the 12-hour duration limit is failed by a wider margin |
| 7 | Flexible data centers | If half of new data center load can step down (mostly backup generators), 2030 ordinary-weather risk falls from 0.50 to 0.07 events a year |
| 8 | Firm gap with flexibility | 2030 gap: 8.8 GW with none, 8.6 GW with load shifting only (Ember's 3%), 3.5 GW at 50% |

All six are drawn from `data/derived/` (committed), so they need no raw data: `src/gridkeepup/charts.py`
(`STORY_CHARTS`), shown on the dashboard.

## Data

| Source | Used for |
| --- | --- |
| [EIA-930 Hourly Electric Grid Monitor](https://www.eia.gov/electricity/gridmonitor/) | ERCOT hourly demand and generation by fuel, 2019 onwards |
| [EIA-860M](https://www.eia.gov/electricity/data/eia860m/) | Operating, planned and retiring generators in ERCOT |
| ERCOT large-load reports | The large-load queue by study stage (hand-entered, see [`data/manual`](data/manual)) |
| [Epoch AI data centers](https://epoch.ai/data/ai-data-centers) | Site-level AI data center power, used as a v1 cross-check (CC BY; download by hand into `data/raw/epoch/`) |
| [ERCOT GIS report](https://www.ercot.com/gridinfo/resource) | ERCOT's interconnection queue: project stages and projected online dates (v2; download by hand into `data/raw/ercot_gis/`) |
| [LBNL Queued Up](https://emp.lbl.gov/queues) | ERCOT completion rates computed from project-level history (v2; CC BY 4.0; download by hand into `data/raw/lbnl/`) |

Every assumption, including the ones in code, is listed with its value, rationale and status
in the [assumptions register](docs/assumptions.md); configurable values live in
[`config/assumptions.yaml`](config/assumptions.yaml). A test fails if a config assumption is
missing from the register.

## Limits

This is a system-level adequacy model. It does not model transmission or local grid
constraints (network models are not public), prices, or water use.

**Behind-the-meter generation is not yet modelled.** Some campuses (e.g. Stargate Abilene)
pair a grid connection with large on-site gas plants, so they can draw much less from the grid
than their facility power, especially at peak. v2/v3 treat it as both a demand reducer and a
supply source.

**Crypto mining is out of scope.** It is a large share of the large loads already connected
in Texas, but miners switch off in tight hours, so they add little at peak. Existing crypto
load is part of the historical demand baseline; new demand counts data centers only (about
90% of ERCOT's large-load queue). Flip `include_crypto` in the config to count it.

## Layout

```
config/assumptions.yaml   every modelling assumption, with sources
data/manual/              hand-entered figures with source URLs (committed)
data/raw/                 downloaded files (git-ignored, rebuilt by `fetch`)
src/gridkeepup/           fetchers, storage, models, charts, CLI
app/streamlit_app.py      dashboard
tests/                    unit tests (no network needed)
```
