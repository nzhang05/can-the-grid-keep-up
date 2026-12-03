"""v3/v4 checks: is the reliability model defensible?

- Out-of-sample calibration: fit the unmodeled-resources term on some years, test on others.
- Winter Storm Uri: what the model expects for the real February 2021 week.
- How much the results move with the calibration term, the weather sample, the pace of
  construction and the length of ERCOT's energization pause.

The outage model itself is exact (a capacity outage probability table is a convolution, not a
Monte Carlo draw), so there is no sampling noise or random seed. The uncertainty is in the
inputs and in having only seven weather years; the checks below measure those.

Run: `uv run gridkeepup validate`. Writes data/derived/validation_*.csv.
"""

from __future__ import annotations

import copy
import dataclasses

import numpy as np
import pandas as pd

from gridkeepup import adequacy as ad
from gridkeepup import config, demand, supply
from gridkeepup.fetch import eia860m


def _actual_days(a: ad.AdequacyAssumptions) -> dict[int, float]:
    by_year = a.calibration.get("eea_days_by_year", {})
    return {int(k): float(v) for k, v in by_year.items()}


def holdout(a: ad.AdequacyAssumptions | None = None) -> pd.DataFrame:
    """Fit on 2019-2023, test on 2024-2025; then leave one year out at a time."""
    a = a or ad.AdequacyAssumptions.from_config()
    years = list(a.calibration["years"])
    actual = _actual_days(a)
    rows = []

    def fit(train: list[int]) -> dict:
        target = sum(actual.get(y, 0.0) for y in train)
        b = dataclasses.replace(a, calibration={**a.calibration, "years": train,
                                                "eea_days": target})
        return ad.calibrate(b)

    def predict(mw: float, test: list[int]) -> dict[int, float]:
        b = dataclasses.replace(a, unmodeled_mw=mw)
        reserve = a.calibration["eea_reserve_mw"]
        out = {}
        for y in test:
            start = max(int(k) for k in reserve if int(k) <= y)
            r = float({int(k): v for k, v in reserve.items()}[start])
            out[y] = ad.backtest(y, b, r, mw)["lole"]
        return out

    train = [y for y in years if y <= 2023]
    test = [y for y in years if y > 2023]
    f = fit(train)
    for y, d in predict(f["unmodeled_mw"], test).items():
        rows.append({"test": "fit 2019-2023, test 2024-2025", "year": y,
                     "fitted_mw": f["unmodeled_mw"], "model_days": d,
                     "actual_days": actual.get(y, 0.0)})
    for y in years:
        f = fit([t for t in years if t != y])
        rows.append({"test": "leave one year out", "year": y, "fitted_mw": f["unmodeled_mw"],
                     "model_days": predict(f["unmodeled_mw"], [y])[y],
                     "actual_days": actual.get(y, 0.0)})
    for y, d in predict(0.0, years).items():
        rows.append({"test": "no calibration term", "year": y, "fitted_mw": 0.0,
                     "model_days": d, "actual_days": actual.get(y, 0.0)})
    return pd.DataFrame(rows)


def uri_backtest(a: ad.AdequacyAssumptions | None = None) -> dict:
    """The 2021 fleet and the real (rebuilt) Uri-week load, with the model's storm outages."""
    a = a or ad.AdequacyAssumptions.from_config()
    s = ad.backtest(2021, a)
    return {"uri_week_expected_days": s.get("rare_uri_lole", np.nan),
            "uri_week_expected_hours": s.get("rare_uri_lolh", np.nan),
            "uri_week_expected_gwh": s.get("rare_uri_eue_gwh", np.nan),
            "storm_outage_assumed_mw": float(a.storms.get("uri", {}).get("thermal_out_mw", 0))}


def weather_interval(results: pd.DataFrame, a: ad.AdequacyAssumptions | None = None,
                     n: int = 20000, seed: int = 0) -> pd.DataFrame:
    """Bootstrap the seven ordinary weather years: 5th-95th percentile of expected LOLE.

    The Uri-like storm's contribution (its probability x its outcome) is held fixed.
    """
    a = a or ad.AdequacyAssumptions.from_config()
    rng = np.random.default_rng(seed)
    rows = []
    for (year, ds, ss), g in results.groupby(["year", "demand", "supply"]):
        ordinary = g["lole"].to_numpy()
        rare = sum(float(ev["annual_probability"]) * g[f"rare_{k}_lole"].sum()
                   for k, ev in a.rare.items() if f"rare_{k}_lole" in g)
        draws = rng.choice(ordinary, size=(n, len(ordinary)), replace=True).mean(axis=1) + rare
        rows.append({"year": year, "demand": ds, "supply": ss,
                     "lole": ordinary.mean() + rare,
                     "lole_p05": float(np.percentile(draws, 5)),
                     "lole_p95": float(np.percentile(draws, 95)),
                     "share_draws_above_standard": float((draws > a.standard).mean()),
                     "worst_weather_year": int(g.loc[g["lole"].idxmax(), "weather_year"])})
    return pd.DataFrame(rows)


def _delayed_demand(extra_years: int = 1) -> pd.DataFrame:
    """Demand projection if the energization pause holds every new connection back a year."""
    cfg = copy.deepcopy(config.assumptions())
    d, end = cfg["demand"], cfg["horizon"]["end_year"]
    first = d["first_new_connection_year"]
    for s in d["stages"]:
        if s.get("in_baseline"):
            continue
        yrs = s.get("connect_years") or list(range(first, end + 1))
        if min(yrs) <= cfg["horizon"]["start_year"]:      # already connected: unaffected
            continue
        s["connect_years"] = [y + extra_years for y in yrs if y + extra_years <= end] or [end + 1]
    d["first_new_connection_year"] = first + extra_years
    return demand.project(demand.DemandAssumptions.from_config(cfg))


def sensitivities(years=None, a: ad.AdequacyAssumptions | None = None) -> pd.DataFrame:
    """Mid case LOLE and headroom under one change at a time."""
    a = a or ad.AdequacyAssumptions.from_config()
    years = years or list(range(a.reference_year, config.assumptions()["horizon"]["end_year"] + 1))
    inv = eia860m.load_latest()
    proj = supply.project(inv)
    caps = config.assumptions()["adequacy"].get("build_caps_gw", [15.3])
    for c in caps:
        proj = supply.capped(proj, "mid", float(c))
    base_cache = {"inventory": inv, "proj": proj, "demand": demand.project()}
    delayed_cache = {"inventory": inv, "proj": proj, "demand": _delayed_demand(1)}
    cases = [("Base (mid demand, mid supply)", a, base_cache, "mid"),
             (f"Calibration term -1 GW ({(a.unmodeled_mw - 1000) / 1000:.1f} GW)",
              dataclasses.replace(a, unmodeled_mw=a.unmodeled_mw - 1000), {}, "mid"),
             (f"Calibration term +1 GW ({(a.unmodeled_mw + 1000) / 1000:.1f} GW)",
              dataclasses.replace(a, unmodeled_mw=a.unmodeled_mw + 1000), {}, "mid"),
             ("Energization pause holds new data centers back one more year", a,
              delayed_cache, "mid")]
    cases += [(f"Construction capped at {c:g} GW a year", a, {}, f"mid_cap{float(c):g}")
              for c in caps]
    prof = ad.weather_profiles()
    rows = []
    for label, b, cache, ss in cases:
        cache = cache or {"inventory": inv, "proj": proj, "demand": base_cache["demand"]}
        for y in years:
            x = ad.build_inputs(y, "mid", ss, b, cache)
            res = pd.DataFrame([ad.run_weather_year(p, x, b) for _, p in
                                prof.groupby("weather_year")])
            e = ad.expected(res, b)
            rows.append({"case": label, "year": y, "lole": e["lole"],
                         "p_duration": e.get("p_duration", np.nan),
                         "p_magnitude": e.get("p_magnitude", np.nan),
                         "datacenter_gw": x.datacenter_mw / 1000,
                         "installed_gw": float(cache["proj"][
                             (cache["proj"]["scenario"] == ss) & (cache["proj"]["year"] == y)
                         ]["capacity_gw"].sum()),
                         "headroom_gw": ad.headroom(y, "mid", ss, b, cache) / 1000})
    return pd.DataFrame(rows)


def write_validation() -> dict[str, pd.DataFrame]:
    from gridkeepup.paths import DERIVED_DIR
    a = ad.AdequacyAssumptions.from_config()
    years = list(range(a.reference_year, config.assumptions()["horizon"]["end_year"] + 1))
    res = ad.run(years, ("mid",), ("low", "mid", "high"), a)
    out = {"validation_holdout": holdout(a),
           "validation_uri": pd.DataFrame([uri_backtest(a)]),
           "validation_weather": weather_interval(res, a),
           "validation_sensitivity": sensitivities(years, a),
           "validation_benchmark": ercot_benchmark(2028, a)}
    DERIVED_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in out.items():
        df.round(4).to_csv(DERIVED_DIR / f"{name}.csv", index=False)
    return out

def ercot_benchmark(year: int = 2028, a: ad.AdequacyAssumptions | None = None) -> pd.DataFrame:
    """Compare with ERCOT's own probabilistic assessment (data/manual/ercot_reference.csv).

    Finds the extra round-the-clock load that makes the mid case match ERCOT's LOLE, then
    reports what the model gives for the other two metrics at that load. If those match too,
    the models agree on the grid and differ on how much load there will be.
    """
    from gridkeepup import manual
    a = a or ad.AdequacyAssumptions.from_config()
    target = manual.reference(f"ercot_{year}_lole_dec2026")
    x = ad.build_inputs(year, "mid", "mid", a, {})
    groups = [p for _, p in ad.weather_profiles().groupby("weather_year")]

    def ev(extra: float) -> dict:
        return ad.expected(pd.DataFrame([ad.run_weather_year(p, x, a, extra) for p in groups]),
                           a)

    lo, hi = 0.0, 40000.0
    for _ in range(14):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if ev(mid)["lole"] < target else (lo, mid)
    base, matched = ev(0.0), ev(hi)
    ercot = {"lole": target, "lolh": manual.reference(f"ercot_{year}_lolh_dec2026"),
             "eue_gwh": manual.reference(f"ercot_{year}_eue_dec2026") / 1000}
    return pd.DataFrame([
        {"case": f"ERCOT assessment (Dec 2026), {year}", "extra_load_gw": np.nan, **ercot},
        {"case": "This model, mid case", "extra_load_gw": 0.0,
         **{k: base[k] for k in ("lole", "lolh", "eue_gwh")}},
        {"case": "This model, mid case + extra round-the-clock load to match ERCOT's LOLE",
         "extra_load_gw": hi / 1000, **{k: matched[k] for k in ("lole", "lolh", "eue_gwh")},
         "summer_share": 1 - matched["winter_lole"] / matched["lole"]},
    ])
