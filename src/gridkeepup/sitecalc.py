"""Inputs for the site flexibility calculator: what a duration-limited resource is worth.

A resource that can take P MW off the grid for up to d hours (shifting work for a few hours,
an on-site battery, backup generators with d hours of fuel) is worth less than a perfectly
firm plant, because some shortfalls last longer than d hours. Its **capacity credit** is the
firm capacity it replaces: the change in headroom (`adequacy.headroom`) when it is added,
divided by P. It refills between events. The calculator scales these per-MW results.

Run: `uv run gridkeepup sitecredit`. Writes data/derived/site_credit.csv.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from gridkeepup import adequacy as ad
from gridkeepup import config

DURATIONS = (1, 2, 3, 4, 6, 8, 12, 24, 48, None)     # None = no fuel limit


def credit_table(year: int | None = None, block_mw: float = 1000.0,
                 durations=DURATIONS, tol_mw: float = 25.0) -> pd.DataFrame:
    a = ad.AdequacyAssumptions.from_config()
    year = year or config.assumptions()["horizon"]["end_year"]
    cache: dict = {}
    base = ad.headroom(year, "mid", "mid", a, cache, tol_mw=tol_mw)
    x = ad.build_inputs(year, "mid", "mid", a, cache)
    prof = ad.weather_profiles()
    groups = [p for _, p in prof.groupby("weather_year")]
    rows = []
    for d in durations:
        mwh = block_mw * (d if d else 8760)
        room = ad.headroom(year, "mid", "mid", a, cache, tol_mw=tol_mw, site_mw=block_mw,
                           site_mwh=mwh)
        res = pd.DataFrame([ad.run_weather_year(p, x, a, site_mw=block_mw, site_mwh=mwh)
                            for p in groups])
        rows.append({"year": year, "duration_h": d if d else np.inf,
                     "credit": max(room - base, 0.0) / block_mw,
                     "hours_called": float(res["site_hours"].mean()),
                     "mwh_per_mw": float(res["site_mwh"].mean()) / block_mw,
                     "block_mw": block_mw})
    return pd.DataFrame(rows)


def credit_at(table: pd.DataFrame, hours: float) -> float:
    """Capacity credit for a resource lasting ``hours`` (linear in log-hours between points)."""
    t = table.sort_values("duration_h")
    finite = t[np.isfinite(t["duration_h"])]
    if not np.isfinite(hours) or hours >= finite["duration_h"].max():
        return float(t["credit"].iloc[-1]) if not np.isfinite(hours) else \
            float(finite["credit"].iloc[-1])
    if hours <= finite["duration_h"].min():
        return float(finite["credit"].iloc[0]) * hours / float(finite["duration_h"].min())
    return float(np.interp(np.log(hours), np.log(finite["duration_h"]), finite["credit"]))


def write_credit() -> pd.DataFrame:
    from gridkeepup.paths import DERIVED_DIR
    t = credit_table()
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    t.round(4).to_csv(DERIVED_DIR / "site_credit.csv", index=False)
    return t
