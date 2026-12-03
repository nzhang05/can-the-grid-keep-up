import copy
import math

import numpy as np
import pandas as pd
import pytest

from gridkeepup import adequacy as ad
from gridkeepup import config


def _a(**over):
    a = ad.AdequacyAssumptions.from_config()
    return ad.AdequacyAssumptions(**{**a.__dict__, **over})


def test_copt_matches_binomial():
    # 3 identical 100 MW units with 10% outage: available 0/100/200/300 MW is binomial
    c = ad.COPT.build(np.array([100.0] * 3), np.array([0.1] * 3), step=10)
    probs = {mw: p for mw, p in zip(c.mw, c.pmf, strict=True) if p > 0}
    for k in range(4):
        expected = math.comb(3, k) * 0.9 ** k * 0.1 ** (3 - k)
        assert probs[100 * k] == pytest.approx(expected)
    assert c.mean() == pytest.approx(270.0)


def test_copt_shortfall_probability_and_expected_unserved():
    c = ad.COPT.build(np.array([100.0, 100.0]), np.array([0.5, 0.5]), step=10)
    lolp, eue = c.shortfall(np.array([150.0, 200.0, 0.0]))
    # need 150: short if 0 or 100 available (p 0.25 + 0.5); E[short] = .25*150 + .5*50
    assert lolp[0] == pytest.approx(0.75) and eue[0] == pytest.approx(62.5)
    # need exactly 200: short unless both up (0.75)
    assert lolp[1] == pytest.approx(0.75) and eue[1] == pytest.approx(0.25 * 200 + 0.5 * 100)
    assert lolp[2] == 0 and eue[2] == 0


def test_storage_never_exceeds_power_or_energy_and_shaves_the_peak():
    need = np.array([90.0, 100.0, 130.0, 120.0, 90.0, 80.0])
    safe = np.full(6, 110.0)
    dis, chg = ad.dispatch_storage(need, safe, power=15.0, energy=20.0, round_trip=0.8)
    assert (dis <= 15 + 1e-9).all() and (chg <= 15 + 1e-9).all()
    assert dis.sum() <= 20 + 1e-6
    assert dis[2] > dis[3] > 0                     # the highest hour is shaved most
    assert dis[0] == dis[1] == 0                    # no discharge below the safe level
    assert ((dis > 0) & (chg > 0)).sum() == 0        # never both in one hour


def test_storage_recharges_only_with_safe_room():
    need = np.array([120.0, 50.0, 120.0])
    safe = np.full(3, 100.0)
    dis, chg = ad.dispatch_storage(need, safe, power=30.0, energy=20.0, round_trip=0.5)
    # it sees two risky hours ahead and does not count on recharging: splits 20 MWh 10 / 10
    assert dis[0] == pytest.approx(10.0)
    assert chg[1] == pytest.approx(20.0)            # refills the 10 MWh used (at 50%)
    assert dis[2] == pytest.approx(20.0)


def test_uri_rebuild_raises_load_to_ercot_estimate_and_never_lowers():
    idx = pd.date_range("2021-02-13 00:00", "2021-02-21 00:00", freq="h", tz="UTC")
    load = pd.Series(50_000.0, index=idx)
    load[(idx >= "2021-02-14 06:00") & (idx < "2021-02-15 06:00")] = np.linspace(55, 69, 24) * 1e3
    out = ad.rebuild_uri(load)
    shed = (idx >= "2021-02-15 06:00") & (idx < "2021-02-19 06:00")
    assert out[shed].max() == pytest.approx(76_819)
    assert (out >= load).all() and (out[~shed] == load[~shed]).all()


def test_rare_event_weighted_by_annual_probability():
    a = _a()
    p = a.rare["uri"]["annual_probability"]
    rows = pd.DataFrame({"lole": [0.1, 0.3], "lolh": [1.0, 1.0], "eue_gwh": [1.0, 3.0],
                         "winter_lole": [0.0, 0.2],
                         "rare_uri_lole": [5.0, 0.0], "rare_uri_lolh": [60.0, 0.0],
                         "rare_uri_eue_gwh": [400.0, 0.0]})
    e = ad.expected(rows, a)
    assert e["lole"] == pytest.approx(0.2 + p * 5.0)
    assert e["eue_gwh"] == pytest.approx(2.0 + p * 400.0)
    assert e["winter_lole"] == pytest.approx(0.1 + p * 5.0)


def test_chp_flag_excludes_non_chp():
    s = pd.Series(["IPP CHP", "IPP Non-CHP", "Industrial CHP", "Electric Utility"])
    assert list(ad.is_chp(s)) == [True, False, True, False]


def test_storm_extra_only_inside_windows_and_net_of_normal_outages():
    a = _a()
    idx = pd.DatetimeIndex(["2022-12-23 12:00", "2022-12-28 12:00"], tz="UTC")
    extra = ad.storm_extra_mw(idx, expected_outage_mw=6000.0, a=a)
    assert extra[0] == pytest.approx(a.storms["elliott"]["thermal_out_mw"] - 6000.0)
    assert extra[1] == 0


def test_config_growth_rates_ordered_and_standard_is_texas():
    a = ad.AdequacyAssumptions.from_config()
    g = a.load_growth
    assert g["low"] < g["mid"] < g["high"]
    assert a.standard == 0.1 and a.reserve_mw == 1500


def test_results_files_have_every_scenario_pair():
    s = ad.load_results("adequacy_summary")
    if s.empty:
        pytest.skip("run `gridkeepup adequacy` first")
    assert len(s.groupby(["demand", "supply"])) == 9
    assert (s["lole"] >= 0).all() and s["winter_share"].between(0, 1).all()
    cfg = copy.deepcopy(config.assumptions())
    assert s["year"].max() == cfg["horizon"]["end_year"]


def test_story_charts_build_from_saved_results():
    from gridkeepup import charts
    if ad.load_results("adequacy_stressed_day").empty:
        pytest.skip("run `gridkeepup adequacy` first")
    for name in ("story_3_stressed_day", "story_4_evening_ramp", "story_5_risk_calendar",
                 "story_6_gap"):
        fig = charts.STORY_CHARTS[name]()
        assert fig.data and any(ch.isdigit() for ch in fig.layout.title.text), name


def test_stressed_day_supply_and_shortfall_are_consistent():
    d = ad.load_results("adequacy_stressed_day")
    if d.empty:
        pytest.skip("run `gridkeepup adequacy` first")
    supply = d[["renewables_gw", "firm_other_gw", "thermal_gw", "battery_gw"]].sum(axis=1)
    gap = (d["load_plus_reserve_gw"] + d["charging_gw"] - supply).clip(lower=0)
    assert (gap - d["shortfall_gw"]).abs().max() < 0.05
    assert len(d) == 24 and d["shortfall_gw"].max() > 0


def test_curtail_takes_riskiest_hours_first_within_budget():
    after = np.array([100.0, 130.0, 120.0, 90.0])
    safe = np.full(4, 110.0)
    cut = ad.curtail(after, safe, flex_mw=15.0, budget_mwh=20.0)
    assert cut[1] == pytest.approx(15.0)             # riskiest hour: capped by flexible MW
    assert cut[2] == pytest.approx(5.0)              # then the next, until the budget runs out
    assert cut[0] == 0 and cut[3] == 0 and cut.sum() == pytest.approx(20.0)
    assert ad.curtail(after, safe, 15.0, 0.0).sum() == 0


def test_flex_value_prices_only_the_gap_actually_closed():
    f = ad.FlexAssumptions.from_config()
    v = ad.flex_value(-3.0, 1.0, 2.0, f, peaker_efor=0.1)    # closes 4 GW, gap was 3, 2 GW flexible
    assert v["gap_closed_gw"] == pytest.approx(3.0)
    assert v["peakers_avoided_gw"] == pytest.approx(3.0 / 0.9)
    assert v["peaker_cost_musd"] == pytest.approx(3.0 / 0.9 * f.peaker_cost_kw_year)
    assert v["peaker_cost_high_musd"] > v["peaker_cost_musd"]
    assert v["value_usd_kw_year"] == pytest.approx(v["peaker_cost_musd"] * 1e6 / 2e6)
    assert ad.flex_value(1.0, 2.0, 2.0, f, 0.1)["gap_closed_gw"] == 0     # no gap, no value


def test_flex_share_scenarios_cite_ember_and_are_ordered():
    f = ad.FlexAssumptions.from_config()
    shares = [x["share"] for x in f.shares]
    assert shares == sorted(shares) and shares[0] == pytest.approx(0.03)
    assert "Ember" in f.shares[0]["basis"] and "3%" in f.shares[0]["basis"]
    assert f.headline_share in shares


def test_flex_share_results_more_flexibility_never_hurts():
    b = ad.load_results("flex_share")
    if b.empty:
        pytest.skip("run `gridkeepup flex` first")
    for _, g in b.groupby("year"):
        g = g.sort_values("flexible_share")
        assert g["lole"].is_monotonic_decreasing
        assert g["headroom_gw"].round(3).is_monotonic_increasing


def test_three_part_standard_reported_and_bounded():
    s = ad.load_results("adequacy_summary")
    for col in ("p_duration", "p_magnitude", "magnitude_mw"):
        assert col in s
    assert s["p_duration"].between(0, 1).all() and s["p_magnitude"].between(0, 1).all()
    assert s["magnitude_mw"].between(10_000, 30_000).all()     # ~20% of winter base load


def test_build_cap_limits_yearly_additions():
    from gridkeepup import supply
    p = supply.project_or_snapshot()
    c = supply.capped(p, "mid", 15.3)
    tot = c.pivot_table(index="year", columns="scenario", values="capacity_gw", aggfunc="sum")
    grow = tot["mid_cap15.3"].diff().dropna()
    assert (grow <= 15.3 + 1e-6).all()
    assert (tot["mid_cap15.3"] <= tot["mid"] + 1e-6).all()


def test_flex_results_cover_every_year_and_rate():
    b = ad.load_results("flex_by_year")
    if b.empty:
        pytest.skip("run `gridkeepup flex` first")
    f = ad.FlexAssumptions.from_config()
    assert set(b["rate"].round(6)) == {0.0, *[round(r, 6) for r in f.rates]}
    for _, g in b.groupby("year"):                     # more flexibility never adds risk
        assert g.sort_values("rate")["lole"].is_monotonic_decreasing


def test_scenario_grid_mid_case_matches_main_results():
    g = ad.load_results("scenario_grid")
    s = ad.load_results("adequacy_summary")
    if g.empty or s.empty:
        pytest.skip("run `gridkeepup explore` and `gridkeepup adequacy` first")
    a = g[(g["demand"] == "mid") & (g["supply"] == "mid") & (g["flexible_share"] == 0)]
    b = s[(s["demand"] == "mid") & (s["supply"] == "mid")]
    m = a.merge(b, on="year", suffixes=("_grid", "_main"))
    assert (m["lole_grid"] - m["lole_main"]).abs().max() < 1e-3
    for _, cell in g.groupby(["year", "demand", "supply"]):      # flexibility never adds risk
        assert cell.sort_values("flexible_share")["lole"].round(6).is_monotonic_decreasing


def test_site_credit_interpolates_and_is_bounded():
    from gridkeepup import sitecalc
    t = pd.DataFrame({"duration_h": [1, 4, 48, np.inf], "credit": [0.3, 0.6, 0.9, 0.95]})
    assert sitecalc.credit_at(t, 4) == pytest.approx(0.6)
    assert 0.3 < sitecalc.credit_at(t, 2) < 0.6
    assert sitecalc.credit_at(t, 0.5) == pytest.approx(0.15)
    assert sitecalc.credit_at(t, float("inf")) == pytest.approx(0.95)
    real = ad.load_results("site_credit")
    if not real.empty:
        assert real["credit"].between(0, 1.05).all()
        assert real.sort_values("duration_h")["credit"].round(2).is_monotonic_increasing
