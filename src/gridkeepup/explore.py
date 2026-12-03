"""Precomputed scenario grid for the dashboard's sliders.

Every combination of data center demand (v1 low / mid / high), how much gets built (v2 low,
mid with construction capped at 15.3 or 20 GW a year, mid, high) and the share of new data
center load that can step down (v4) is run through the hourly model for every year, so the
deployed app can answer instantly without the raw data.

Run: `uv run gridkeepup explore`. Writes data/derived/scenario_grid.csv.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from gridkeepup import adequacy as ad
from gridkeepup import config

DEMAND = ("low", "mid", "high")


def supply_options() -> list[str]:
    caps = config.assumptions()["adequacy"].get("build_caps_gw", [])
    return ["low", *[f"mid_cap{float(c):g}" for c in sorted(caps)], "mid", "high"]


def share_options() -> list[float]:
    f = ad.FlexAssumptions.from_config()
    picks = {0.0, f.shares[0]["share"] if f.shares else 0.03, 0.15, f.headline_share, 1.0}
    return sorted(picks)


def _run_cell(args: tuple[int, str, str]) -> list[dict]:
    year, ds, ss = args
    a = ad.AdequacyAssumptions.from_config()
    f = ad.FlexAssumptions.from_config()
    cache: dict = {}
    x = ad.build_inputs(year, ds, ss, a, cache)
    prof = ad.weather_profiles()
    groups = [p for _, p in prof.groupby("weather_year")]
    proj = cache["proj"]
    installed = float(proj[(proj["scenario"] == ss) & (proj["year"] == year)]["capacity_gw"].sum())
    rows = []
    for share in share_options():
        rate = f.share_rate if share > 0 else 0.0
        res = pd.DataFrame([ad.run_weather_year(p, x, a, flex_rate=rate, flexible_share=share)
                            for p in groups])
        e = ad.expected(res, a)
        rare = sum(float(ev["annual_probability"]) * res[f"rare_{k}_lole"].sum()
                   for k, ev in a.rare.items() if f"rare_{k}_lole" in res)
        rows.append({"year": year, "demand": ds, "supply": ss, "flexible_share": share,
                     "lole": e["lole"], "lole_ordinary": res["lole"].mean(), "lole_rare": rare,
                     "lolh": e["lolh"], "eue_gwh": e["eue_gwh"],
                     "p_duration": e.get("p_duration"), "p_magnitude": e.get("p_magnitude"),
                     "datacenter_gw": x.datacenter_mw / 1000, "installed_gw": installed,
                     "curtailed_hours": res["curtailed_hours"].mean()})
    return rows


def write_grid(workers: int = 2) -> pd.DataFrame:
    from gridkeepup.paths import DERIVED_DIR
    a = ad.AdequacyAssumptions.from_config()
    years = range(a.reference_year, config.assumptions()["horizon"]["end_year"] + 1)
    cells = [(y, ds, ss) for y in years for ds in DEMAND for ss in supply_options()]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = [r for chunk in pool.map(_run_cell, cells) for r in chunk]
    out = pd.DataFrame(rows).sort_values(["demand", "supply", "flexible_share", "year"])
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    out.round(5).to_csv(DERIVED_DIR / "scenario_grid.csv", index=False)
    return out
