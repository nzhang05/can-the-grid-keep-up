"""Can the grid keep up? Dashboard. Run: `uv run streamlit run app/streamlit_app.py`."""

import sys
from pathlib import Path

# Always use the code in this repo, not a previously installed copy of the package (Streamlit
# Cloud keeps the installed package between deploys when the version number doesn't change).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from gridkeepup import adequacy, charts, config, demand, manual, supply  # noqa: E402

st.set_page_config(page_title="Can the grid keep up? Texas data centers vs ERCOT", layout="wide")

REPO = "https://github.com/nzhang05/can-the-grid-keep-up"
DOCS = f"{REPO}/blob/main/docs"
A = adequacy.AdequacyAssumptions.from_config()
F = adequacy.FlexAssumptions.from_config()
STAGES = config.assumptions()["demand"]["stages"]
REVIEWED_GW = sum(float(s["gw"]) for s in STAGES
                  if "Batch Zero" in s["name"] or s["name"] == "Excluded")
LOLE_NOTE = (
    "The model counts a loss-of-load event as a day on which supply falls short of load plus "
    "reserves at least once (the usual LOLE convention), so 0.62 expected events a year is "
    "about 6.2 expected event-days per decade. It is a frequency, not a probability of "
    "blackouts, and on its own says nothing about how long or deep events are; section 4 "
    "reports those separately."
)


def short_or_spare(gw: float) -> str:
    return f"{-gw:.1f} GW short" if gw < 0 else f"{gw:.1f} GW spare"


def mid_mid(df: pd.DataFrame) -> pd.DataFrame:
    return df[(df["demand"] == "mid") & (df["supply"] == "mid")].sort_values("year")


def _intro() -> None:
    """Headline numbers, read from the committed results so they never go stale."""
    peak_gw = manual.reference("record_peak_demand") / 1000
    dc = demand.project(demand.DemandAssumptions.from_config())
    dc_end = dc[dc["scenario"] == "mid"].sort_values("year").iloc[-1]
    year = int(dc_end["year"])
    summ = adequacy.load_results("adequacy_summary")
    head = adequacy.load_results("adequacy_headroom")
    flex = adequacy.load_results("flex_share")
    wx = adequacy.load_results("validation_weather")

    st.title(f"About {dc_end['peak_gw']:.0f} GW of new data centers are likely to plug into "
             f"Texas's grid by {year}. Can it keep up?")
    if summ.empty or head.empty:
        st.markdown("An open, hour-by-hour model of ERCOT's data center boom.")
        return
    mid = mid_mid(summ).iloc[-1]
    gap = mid_mid(head).iloc[-1]
    hl = None
    if not flex.empty:
        last = flex[flex["year"] == flex["year"].max()]
        pick = last[last["flexible_share"].round(6) == round(F.headline_share, 6)]
        hl = pick.iloc[0] if len(pick) else None
    flex_line = (
        f" If half of new data center load can step down in emergencies, mostly by switching "
        f"to backup generators, the grid would be {short_or_spare(hl['headroom_gw'])} instead."
        if hl is not None else ""
    )
    st.markdown(
        f"#### Not on current plans. In the mid case, ERCOT ends {year} about "
        f"**{-gap['headroom_gw']:.0f} GW short** of the firm capacity it needs to meet Texas's "
        f"reliability standard, with most of the risk in winter storms.{flex_line}"
    )
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(f"New data center demand at the {year} peak", f"{dc_end['peak_gw']:.0f} GW",
              f"of {REVIEWED_GW:,.0f} GW requested", delta_color="off", delta_arrow="off")
    c2.metric("Large-load requests ERCOT reviewed", f"{REVIEWED_GW:,.0f} GW",
              f"{REVIEWED_GW / peak_gw:.1f}x Texas's record peak (Sep 2026)",
              delta_color="off", delta_arrow="off")
    rng = wx[(wx["demand"] == "mid") & (wx["supply"] == "mid") & (wx["year"] == year)] \
        if not wx.empty else wx
    rng_text = (f"range {rng['lole_p05'].iloc[0]:.2f}-{rng['lole_p95'].iloc[0]:.2f} across "
                f"weather samples; standard {A.standard}") if len(rng) else f"standard {A.standard}"
    c3.metric(f"Expected loss-of-load events, {year}", f"{mid['lole']:.2f} a year", rng_text,
              delta_color="off", delta_arrow="off")
    if hl is not None:
        c4.metric(f"If half of new data centers step down, {year}",
                  short_or_spare(hl["headroom_gw"]),
                  f"instead of {-gap['headroom_gw']:.1f} GW short",
                  delta_color="off", delta_arrow="off")
    st.caption(
        f"Mid case. {LOLE_NOTE} The range comes from resampling the seven weather years: it "
        "shows how much the result depends on which weather is in the sample, not a full "
        "confidence interval (it leaves out uncertainty in construction, fuel supply, "
        "transmission and future extreme weather). Built from public data (ERCOT, EIA, LBNL, "
        "NERC) and replayed "
        "on the real 2019-2025 weather, including Winter Storm Uri. Every assumption is "
        f"documented and the code is open: [GitHub]({REPO}). Section 6 lets you try your own "
        "assumptions."
    )
    st.divider()


_intro()

# ---------------------------------------------------------------- 1. demand
st.header("1. How much data center load is coming?")
st.plotly_chart(charts.story_demand_funnel(), width="stretch")
a = demand.DemandAssumptions.from_config()
st.caption(
    "ERCOT reviewed 496 GW of large-load requests for its Batch Zero study (Sep 2026): it "
    "conditionally included 194 GW (not approved or committed) and excluded 302 GW. Since the "
    "Governor's 3 Aug 2026 directive, ERCOT has paused energizing new data centers of 75 MW+ "
    "pending a verification audit; final classification is due in December 2026. The model "
    f"connects no new projects before {a.first_new_connection_year}, and section 4 tests a "
    f"pause one year longer. Each stage x a connection probability x the data center share "
    f"({a.datacenter_share:.0%}), ramping over {a.ramp_years:.0f} years; {a.peak_factor:.0%} "
    "of nameplate drawn at peak. Sources: ERCOT Batch Zero update (Sep 2026), ERCOT monthly "
    f"reports. [Assumptions]({DOCS}/demand-assumptions.md)."
)
with st.expander("Demand scenarios over time"):
    st.plotly_chart(charts.v1_demand_scenarios(), width="stretch")
    st.dataframe(demand.project(a), hide_index=True, width="stretch")
with st.expander("The queue over time vs Texas's record peak"):
    st.plotly_chart(charts.v0_queue_vs_peak(), width="stretch")
    st.caption("A request is not a data center: most are early-stage and many will never "
               "connect. Snapshots from ERCOT board and Senate materials; Sep 2026 is the sum "
               "of the Batch Zero categories.")
with st.expander("Sources for the numbers above"):
    queue = manual.large_load_queue()
    st.dataframe(
        queue[["as_of_month", "total_large_load_gw", "datacenter_share_pct", "source", "url",
               "verified"]],
        hide_index=True, width="stretch",
        column_config={"url": st.column_config.LinkColumn("link")},
    )
    n = manual.unverified_count()
    if n:
        st.warning(f"{n} hand-entered figures are not yet checked against the original source.")

# ---------------------------------------------------------------- 2. supply
st.header("2. What gets built")
st.plotly_chart(charts.story_supply_bridge(), width="stretch")
st.caption(
    "Today's ERCOT fleet (EIA-860M, Oct 2026) minus announced retirements, plus planned "
    "projects weighted by their chance of being built: EIA-860M to 2027, ERCOT's generation "
    "queue from 2028, timed by how long ERCOT projects have historically taken. Queue wind and "
    "solar not yet under construction are cut by 0 / 50 / 100% (high / mid / low) for the end "
    "of federal tax credits. Gas not yet committed can't come online before 2032 (turbine "
    "backlog, Brattle / S&L 2026). The mid case adds 21-27 GW a year in 2028-2030, above "
    "ERCOT's record 15.3 GW (2025); section 4 tests capping construction at that record. "
    "Installed GW, not what each fuel delivers at peak. "
    f"[Assumptions]({DOCS}/supply-assumptions.md)."
)
with st.expander("Capacity by fuel and scenario over time"):
    st.plotly_chart(charts.v2_supply_by_fuel(), width="stretch")
    st.dataframe(supply.totals(supply.project_or_snapshot()), width="stretch")

summary = adequacy.load_results("adequacy_summary")
if summary.empty:
    st.info("Run `uv run gridkeepup adequacy` to produce the hourly results.")
    st.stop()

# ---------------------------------------------------------------- 3. hourly
st.header("3. Hour by hour: why installed GW isn't enough")
st.plotly_chart(charts.story_stressed_day(), width="stretch")
st.caption(
    "The ordinary day with the most expected unserved energy in the final year (mid case), "
    "replayed hour by hour. Gas, coal and nuclear are shown at their expected availability "
    "after random and storm outages; batteries discharge in the tightest hours and run out."
)
st.plotly_chart(charts.story_evening_ramp(), width="stretch")
st.caption(
    "Solar pushes midday net load down and the evening peak up: the gap that gas, coal, "
    "nuclear and batteries must fill each summer evening grows every year."
)

# ---------------------------------------------------------------- 4. adequacy
st.header("4. How short, and when")
st.plotly_chart(charts.story_gap(), width="stretch")
st.caption(
    "Every hour of seven weather years (2019-2025), replayed on each future year's grid: load "
    "scaled to today and grown, plus new data centers; wind and solar from each hour's "
    "weather; batteries shaving the tightest hours; gas, coal and nuclear plants failing at "
    "their forced outage rates (NERC), with extra outages in winter storms. A Uri-like storm "
    f"is weighted at its 2% yearly chance. A calibration term ({A.unmodeled_mw / 1000:.1f} GW "
    "of resources the model can't see, such as imports and emergency demand response) makes "
    "the model match ERCOT's 2019-2025 emergency record; how it holds up out of sample is "
    f"shown below. [Assumptions]({DOCS}/adequacy-assumptions.md)."
)

st.subheader("Reliability in five numbers")
mm = mid_mid(summary)
if "p_duration" in mm:
    tol = A.exceedance_tolerance

    def mark(bad: bool) -> str:
        return " ✗" if bad else " ✓"

    per_hour = (mm["eue_gwh"] * 1000 / mm["lolh"]).where(mm["lolh"] > 0)
    t = pd.DataFrame({
        "How often: expected loss-of-load events a year (standard: 0.1 or less)":
            [f"{v:.2f}{mark(v > A.standard)}" for v in mm["lole"]],
        "How long in total: expected hours short a year":
            [f"{v:.1f}" for v in mm["lolh"]],
        f"Prolonged: chance of an event lasting {A.duration_hours}+ hours "
        f"(standard: {tol:.0%} or less)":
            [f"{v:.2%}{mark(v > tol)}" for v in mm["p_duration"]],
        "How deep: expected load shed, GWh a year (average MW when short)":
            [f"{e:.0f} ({m:,.0f} MW)" for e, m in zip(mm["eue_gwh"], per_hour.fillna(0),
                                                      strict=True)],
        "Too deep to rotate: chance shed exceeds what can be safely rotated "
        f"(standard: {tol:.0%} or less)":
            [f"{v:.2%}{mark(v > tol)}" for v in mm["p_magnitude"]],
    }, index=mm["year"].astype(str)).T
    st.dataframe(t, width="stretch")
    st.caption(
        "Mid case, expected values over the weather years with a Uri-like storm at 2% a year. "
        "Texas's standard (16 TAC 25.508) has three tests, marked ✓/✗: frequency, duration "
        "and magnitude. The rotatable amount follows ERCOT's method "
        f"({A.magnitude_share:.0%} of the 75th-percentile winter base load"
        + (f": {mm['magnitude_mw'].min() / 1000:.1f}-{mm['magnitude_mw'].max() / 1000:.1f} GW "
           "here" if "magnitude_mw" in mm else "")
        + "). Load shed is counted down to the 1.5 GW reserve ERCOT protects. The model assumes "
        "plant outages hold for the length of an event. The firm-capacity gap above is measured "
        "against the frequency test only; the duration test, driven by long winter storms, is "
        "failed by a wider margin."
    )
st.plotly_chart(charts.story_risk_calendar(), width="stretch")

with st.expander("How reliable are these numbers? Out-of-sample tests and sensitivities"):
    hold = adequacy.load_results("validation_holdout")
    uri = adequacy.load_results("validation_uri")
    wx = adequacy.load_results("validation_weather")
    sens = adequacy.load_results("validation_sensitivity")
    st.markdown(
        "The outage maths is exact (a capacity outage probability table, not a Monte Carlo "
        "draw), so there is no simulation noise. The uncertainty is in the inputs and in having "
        "seven weather years. These tests measure it."
    )
    if not hold.empty:
        ho = hold[hold["test"] == "fit 2019-2023, test 2024-2025"]
        st.markdown(
            f"**Out of sample.** Fitted on 2019-2023 only, the calibration term is "
            f"{ho['fitted_mw'].iloc[0] / 1000:.1f} GW; the model then expects "
            + ", ".join(f"{r.model_days:.2f} emergency days in {r.year}" for r in ho.itertuples())
            + " (ERCOT declared none). Leaving out one year at a time:")
        lo = hold[hold["test"] == "leave one year out"][
            ["year", "fitted_mw", "model_days", "actual_days"]].rename(columns={
                "fitted_mw": "term fitted without it (MW)",
                "model_days": "model emergency days", "actual_days": "ERCOT emergency days"})
        st.dataframe(lo.round(2), hide_index=True, width="stretch")
        nc = hold[hold["test"] == "no calibration term"]
        st.caption(f"Without the term the model expects {nc['model_days'].sum():.0f} emergency "
                   f"days over 2019-2025, against {nc['actual_days'].sum():.0f} declared.")
    bench = adequacy.load_results("validation_benchmark")
    if not bench.empty and len(bench) == 3:
        e, m, x = bench.iloc[0], bench.iloc[1], bench.iloc[2]
        st.markdown(
            f"**Against ERCOT's own assessment.** ERCOT's December 2026 probabilistic study "
            f"(46 weather scenarios, about 6,000 simulations a year, as reported in trade "
            f"press) puts 2028 at {e['lole']:.2f} loss-of-load days a year, about "
            f"{e['lolh']:.0f} hours short and {e['eue_gwh']:.0f} GWh unserved. This model's mid "
            f"case gives {m['lole']:.2f} days, {m['lolh']:.1f} hours and {m['eue_gwh']:.0f} GWh. "
            f"Adding {x['extra_load_gw']:.1f} GW of round-the-clock load to the mid case "
            f"matches ERCOT's days, and then also gives {x['lolh']:.1f} hours and "
            f"{x['eue_gwh']:.0f} GWh, close to ERCOT's other two figures. So the two models "
            "agree on how the grid behaves and differ on how much load there will be: ERCOT "
            "uses an updated econometric base forecast plus large loads, while this model "
            "weights each queue stage by its chance of connecting. At that higher load, about "
            f"{x['summer_share']:.0%} of the risk moves to summer evenings."
        )
    if not uri.empty:
        u = uri.iloc[0]
        st.markdown(
            f"**Winter Storm Uri (Feb 2021).** On the 2021 fleet and Uri's rebuilt demand, with "
            f"the model's storm outages ({u['storm_outage_assumed_mw'] / 1000:.0f} GW), the model "
            f"expects {u['uri_week_expected_days']:.1f} days with load shed, "
            f"{u['uri_week_expected_hours']:.0f} hours and {u['uri_week_expected_gwh']:.0f} GWh. "
            "In reality ERCOT ordered rotating outages on 4 days (15-18 Feb) for about 70 hours, "
            "peaking at 20 GW, after losing far more plants than the model assumes. So the model "
            "gets the days right but understates how deep and long such a storm is."
        )
    if not wx.empty:
        w = wx[wx["supply"] == "mid"]
        st.markdown("**Seven weather years.** Resampling them gives this 90% range for "
                    "expected loss-of-load events (mid case):")
        st.dataframe(w[["year", "lole", "lole_p05", "lole_p95", "share_draws_above_standard"]]
                     .rename(columns={"lole": "central", "lole_p05": "5th pct",
                                      "lole_p95": "95th pct",
                                      "share_draws_above_standard": "share above 0.1"})
                     .round(2), hide_index=True, width="stretch")
    if not sens.empty:
        st.markdown("**One change at a time** (mid demand, mid supply):")
        st.dataframe(sens.pivot_table(index="case", columns="year", values="headroom_gw",
                                      sort=False).round(1),
                     width="stretch")
        st.caption("Firm capacity short (-) or spare (+), GW. Construction caps limit all new "
                   "capacity per year, carrying the excess forward.")

with st.expander("Expected loss-of-load events and headroom, every scenario"):
    st.plotly_chart(charts.v3_adequacy(summary), width="stretch")
    room = adequacy.load_results("adequacy_headroom")
    if not room.empty:
        st.caption("GW of flat load the grid could add (+) or would need to drop in risky "
                   "hours (-) to reach 0.1 loss-of-load events a year.")
        st.dataframe(room.pivot_table(index=["demand", "supply"], columns="year",
                                      values="headroom_gw").round(1), width="stretch")

# ---------------------------------------------------------------- 5. flexibility
flex = adequacy.load_results("flex_share")
if not flex.empty:
    st.header("5. What if data centers could step down?")
    st.markdown(
        "Section 4 treated data centers like any other load: always on. But many can **cut "
        "what they draw from the grid for a few hours** when power runs short, without "
        "shutting down. There are three ways, with different limits:"
    )
    w1, w2, w3 = st.columns(3)
    w1.markdown(
        "**Shift work that can wait.** Training AI models and batch jobs can be slowed or "
        "rescheduled. Field trials cut a GPU cluster's power by 25% for three hours and by up "
        "to 40%. But most capacity answers users in real time: Ember (Oct 2026) estimates only "
        "3% of 2030 data center capacity is available for load shifting."
    )
    w2.markdown(
        "**Move work elsewhere.** Requests that can't wait, like chatbot answers, can be sent "
        "to data centers in other regions. It helps only if the operator has spare capacity "
        "outside Texas, so this model does not count it separately."
    )
    w3.markdown(
        "**Run on backup generators.** The computers stay on while the grid load drops. "
        "Ember's Texas example: two large campuses could relieve 0.55 GW by shifting but up to "
        "2.7 GW on on-site generation. Limits: fuel, air permits and emissions."
    )
    st.markdown(
        "**Texas law.** SB 6 (2025) requires new loads of 75 MW or more to be able to be "
        "curtailed during firm load shed, requires sites with backup generation covering at "
        "least half their load to disclose it, and lets ERCOT direct them to run it or curtail "
        "in an emergency. ERCOT is still writing the procedures.\n\n"
        "**What the model does.** The scenarios differ in how much new data center load "
        "(connected from 2026) can step down: from 3% (load shifting only) to 100% (an upper "
        "bound). Each can cut up to "
        f"{F.share_rate * 100:g}% of its yearly energy, in the hours with the highest outage "
        "risk after batteries, planned a day ahead."
    )
    st.plotly_chart(charts.story_flex_risk(flex), width="stretch")
    st.plotly_chart(charts.story_flex_gap(flex), width="stretch")

    last = flex[(flex["year"] == flex["year"].max()) & (flex["flexible_share"] > 0)]
    yr = int(flex["year"].max())
    st.markdown(
        f"**What it's worth in {yr}: for the grid, and for the operator.** The system value is "
        "the cost of the gas peakers that would otherwise be needed to close the same gap. "
        "The operator only captures part of it."
    )
    v = pd.DataFrame({
        "Scenario": last["label"],
        "Flexible load (GW)": last["flexible_gw"].round(1),
        "Shortfall closed (GW)": last["gap_closed_gw"].round(1),
        "Peakers avoided (GW)": last["peakers_avoided_gw"].round(1),
        f"System value at ${F.peaker_cost_kw_year:.0f}/kW-yr ($M/yr)":
            last["peaker_cost_musd"].round(0),
        f"At ${F.peaker_cost_kw_year_high:.0f}/kW-yr ($M/yr)":
            last["peaker_cost_high_musd"].round(0),
        "System value per flexible kW ($/kW-yr)": last["value_usd_kw_year"].round(0),
        "Operator: power not bought, at most ($M/yr)": [
            round(adequacy.operator_scarcity_value_musd(m, F)) for m in last["curtailed_mwh"]],
        "Hours with cuts": last["curtailed_hours"].round(0),
        "Energy cut (GWh)": (last["curtailed_mwh"] / 1000).round(0),
    })
    st.dataframe(v, hide_index=True, width="stretch")
    st.caption(
        "**System value** is an estimated annual opportunity, not guaranteed savings: the "
        "annualized cost of the gas peakers (Brattle / S&L 2026 ERCOT CONE, frame CT for 2030 "
        f"entry: ${F.peaker_cost_kw_year:.0f}/kW-year level-real, "
        f"${F.peaker_cost_kw_year_high:.0f} with constant nominal revenues) that would close the "
        "same gap, with about 1.1 GW of peakers per firm GW because peakers break down about 9% "
        "of the time. It is only real if ERCOT and developers actually build less because the "
        "flexibility is dependable. In ERCOT's energy-only market there is no capacity payment, "
        "so it reaches consumers through lower scarcity prices and less need for new plants.\n\n"
        "**What the operator captures**: (1) power it doesn't buy while stepped down, at most "
        f"the ${F.price_cap_usd_mwh:,.0f}/MWh price cap on every curtailed MWh (the column above; "
        "usually far less); (2) payments from ERCOT demand-response or ancillary services, or a "
        "contract with a utility, not estimated here; (3) a faster or larger grid connection in "
        "exchange for being curtailable, often worth the most to a developer but not priced "
        "here. Not counted: what stepping down costs the operator (lost compute, backup fuel, "
        "emissions)."
    )
    with st.expander("Where each scenario comes from"):
        st.dataframe(pd.DataFrame(F.shares).rename(columns={
            "share": "Share of new load", "label": "Scenario", "basis": "Basis"}),
            hide_index=True, width="stretch")
    rates = adequacy.load_results("flex_by_year")
    with st.expander("How many hours does it take? (all new load flexible)"):
        if not rates.empty:
            st.dataframe(rates.pivot_table(index="rate", columns="year", values="headroom_gw")
                         .rename(index=lambda r: "None" if r == 0 else f"{r * 100:g}% of energy")
                         .round(1), width="stretch")
            hrs = rates[rates["rate"] > 0].groupby("rate")["curtailed_hours"].max()
            st.caption("Firm capacity short (-) or spare (+), GW, by yearly budget. Hours with "
                       "cuts reach at most " + ", ".join(
                           f"{h:.0f} ({r * 100:g}%)" for r, h in hrs.items())
                       + ". What matters most is how many MW can come off, not for how long.")
    st.caption(
        "Sources: Texas SB 6 (2025); EPRI DCFlex / Emerald AI field trials (Phoenix 2025, "
        "London 2026); Google (Mar 2026, 1 GW of data center demand response contracted with "
        "utilities); Ember, Data centres for grids (Oct 2026); Brattle / S&L 2026 ERCOT CONE "
        f"study. [Assumptions]({DOCS}/flexibility-assumptions.md)."
    )

# ---------------------------------------------------------------- 6. explore
grid = adequacy.load_results("scenario_grid")
if not grid.empty:
    st.header("6. Try your own assumptions")
    st.markdown("Change one thing at a time and see what happens to all three parts of Texas's "
                "standard. Every combination was run through the full hourly model.")
    dc = demand.project(demand.DemandAssumptions.from_config())
    dc_end = dc[dc["year"] == dc["year"].max()].set_index("scenario")["peak_gw"]
    sup_end = grid[grid["year"] == grid["year"].max()].groupby("supply")["installed_gw"].first()
    end = int(grid["year"].max())
    demand_opts = {f"Low ({dc_end['low']:.0f} GW by {end})": "low",
                   f"Mid ({dc_end['mid']:.0f} GW)": "mid",
                   f"High ({dc_end['high']:.0f} GW)": "high"}
    supply_names = {"low": "Low", "mid_cap15.3": "Capped at ERCOT's record pace (15.3 GW/yr)",
                    "mid_cap20": "Capped at 20 GW/yr", "mid": "Mid", "high": "High"}
    supply_opts = {f"{supply_names.get(k, k)} ({sup_end[k]:.0f} GW installed)": k
                   for k in sorted(sup_end.index, key=lambda k: sup_end[k])}
    share_names = {0.0: "None", 0.03: "3% (load shifting, Ember)", 0.15: "15%",
                   0.5: "50% (with backup generators)", 1.0: "100% (upper bound)"}
    share_opts = {share_names.get(round(v, 2), f"{v:.0%}"): v
                  for v in sorted(grid["flexible_share"].unique())}
    c1, c2, c3 = st.columns(3)
    d_pick = c1.select_slider("New data center demand at the peak", list(demand_opts),
                              value=[k for k, v in demand_opts.items() if v == "mid"][0])
    s_pick = c2.select_slider(f"How much gets built by {end}", list(supply_opts),
                              value=[k for k, v in supply_opts.items() if v == "mid"][0])
    f_pick = c3.select_slider("Share of new data center load that can step down",
                              list(share_opts), value="None")
    ds, ss, sh = demand_opts[d_pick], supply_opts[s_pick], share_opts[f_pick]
    mine = grid[(grid["demand"] == ds) & (grid["supply"] == ss)
                & (grid["flexible_share"].round(6) == round(sh, 6))].sort_values("year")
    last = mine.iloc[-1]
    tol = A.exceedance_tolerance
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric(f"Events a year, {end}", f"{last['lole']:.2f}",
              "meets 0.1" if last["lole"] <= A.standard else "fails 0.1",
              delta_color="normal" if last["lole"] <= A.standard else "inverse",
              delta_arrow="off")
    m2.metric(f"Chance of a {A.duration_hours}h+ event", f"{last['p_duration']:.1%}",
              f"limit {tol:.0%}", delta_color="off", delta_arrow="off")
    m3.metric("Chance too deep to rotate", f"{last['p_magnitude']:.1%}",
              f"limit {tol:.0%}", delta_color="off", delta_arrow="off")
    m4.metric("Hours short a year", f"{last['lolh']:.1f}")
    m5.metric("Load shed, GWh a year", f"{last['eue_gwh']:.0f}")
    st.plotly_chart(charts.explore_lole(grid, ds, ss, sh), width="stretch")
    t = pd.DataFrame({
        "Events a year (0.1)": [f"{v:.2f}{' ✗' if v > A.standard else ' ✓'}"
                                for v in mine["lole"]],
        "Hours short a year": [f"{v:.1f}" for v in mine["lolh"]],
        f"Chance of {A.duration_hours}h+ event ({tol:.0%})":
            [f"{v:.2%}{' ✗' if v > tol else ' ✓'}" for v in mine["p_duration"]],
        "Load shed, GWh a year": [f"{v:.0f}" for v in mine["eue_gwh"]],
        f"Chance too deep to rotate ({tol:.0%})":
            [f"{v:.2%}{' ✗' if v > tol else ' ✓'}" for v in mine["p_magnitude"]],
        "New data centers at peak (GW)": [f"{v:.1f}" for v in mine["datacenter_gw"]],
        "Installed capacity (GW)": [f"{v:.0f}" for v in mine["installed_gw"]],
    }, index=mine["year"].astype(str)).T
    st.dataframe(t, width="stretch")
    st.caption(
        "Demand and supply options are the v1 and v2 scenarios; the construction caps limit "
        "all new capacity a year and carry the rest forward. Flexible load can cut up to "
        f"{F.share_rate * 100:g}% of its yearly energy in the riskiest hours. Same weather "
        "years, outage rates and calibration as the rest of the page. The firm-capacity gap "
        "is not recomputed here (it needs a search over added load for every combination)."
    )

# ---------------------------------------------------------------- 7. site calculator
credit = adequacy.load_results("site_credit")
if not credit.empty:
    from gridkeepup import sitecalc

    yr = int(credit["year"].iloc[0])
    st.header("7. One data center: what is its flexibility worth?")
    st.markdown(
        f"A data center developer weighing a site in Texas, on the {yr} mid-case grid. Each "
        "resource takes load off the grid for a limited time, so it counts for less than a "
        "power plant: its **capacity credit** is the firm capacity it replaces in the hourly "
        "model, which falls when shortfalls outlast it. **Firm** flexibility is physical and "
        "verified (permitted, tested, fuel-secure); **conditional** flexibility may not be "
        "there when needed, so a grid planner can't count on it."
    )
    left, right = st.columns([1, 1])
    with left:
        site = st.number_input("Site size (MW)", 50, 5000, 500, step=50)
        st.markdown("**Shift work that can wait**")
        shift_mw = st.slider("MW that can be shifted", 0, int(site), int(round(site * 0.03)),
                             help="Ember (Oct 2026): ~3% of 2030 data center capacity is "
                                  "available for load shifting.")
        shift_h = st.slider("For up to (hours)", 1, 12, 3)
        shift_firm = st.checkbox("Contracted and tested (counts as firm)", value=False)
        st.markdown("**On-site battery**")
        bat_mw = st.slider("Battery MW", 0, int(site), 0)
        bat_h = st.slider("Battery hours", 1, 8, 4)
    with right:
        st.markdown("**Backup generators**")
        gen_mw = st.slider("Generator MW the grid can call on", 0, int(site),
                           int(round(site * 0.5)))
        fuel = st.select_slider("Fuel", ["8 hours on site", "24 hours on site",
                                         "48 hours on site", "Pipeline gas (no limit)"],
                                value="48 hours on site")
        permitted = st.checkbox("Air permit allows running for grid emergencies", value=True)
        tested = st.checkbox("Tested under full load", value=True)
        secure = st.checkbox("Fuel supply holds in a winter storm", value=False)
        st.markdown("**Costs (illustrative; set your own)**")
        gen_cost = st.number_input("Generator fuel and wear ($/MWh)", 0, 2000, 250, step=25)
        compute_cost = st.number_input("Compute lost when shifting ($/MWh)", 0, 10000, 2000,
                                       step=100)
    gen_h = {"8 hours on site": 8, "24 hours on site": 24, "48 hours on site": 48}.get(
        fuel, float("inf"))
    gen_firm = permitted and tested and secure
    gen_avail = 1 - A.efor["default"]          # generators break down too
    parts = [("Shift work", shift_mw, shift_h, 1.0, shift_firm, compute_cost),
             ("Battery", bat_mw, bat_h, 1.0, True, 0.0),
             ("Backup generators", gen_mw, gen_h, gen_avail, gen_firm, gen_cost)]
    calls = credit.sort_values("duration_h")
    rows = []
    for name, mw, hrs, avail, firm, cost in parts:
        if mw <= 0:
            continue
        cr = sitecalc.credit_at(credit, hrs) * avail
        near = calls.iloc[(calls["duration_h"] - min(hrs, 1e6)).abs().argsort().iloc[0]]
        mwh = mw * near["mwh_per_mw"]
        rows.append({"Resource": name, "MW": mw,
                     "Lasts (h)": "no limit" if hrs == float("inf") else f"{hrs:g}",
                     "Capacity credit": f"{cr:.0%}", "Dependable MW": mw * cr,
                     "Kind": "Firm" if firm else "Conditional",
                     "Hours called a year": near["hours_called"], "MWh a year": mwh,
                     "Running cost ($k/yr)": mwh * cost / 1000})
    if rows:
        r = pd.DataFrame(rows)
        firm_mw = r.loc[r["Kind"] == "Firm", "Dependable MW"].sum()
        cond_mw = r.loc[r["Kind"] == "Conditional", "Dependable MW"].sum()
        per_mw = F.peaker_cost_kw_year * 1000 / (1 - A.efor["default"])   # $/MW-yr firm
        sys_value = firm_mw * per_mw
        upside = cond_mw * per_mw
        avoided = r["MWh a year"].sum() * F.price_cap_usd_mwh
        running = r["Running cost ($k/yr)"].sum() * 1000
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Firm dependable MW", f"{firm_mw:,.0f}")
        k2.metric("Conditional dependable MW", f"{cond_mw:,.0f}")
        k3.metric("System value of the firm part", f"${sys_value / 1e6:,.1f}M a year",
                  f"+${upside / 1e6:,.1f}M if the conditional part were verified",
                  delta_color="off", delta_arrow="off")
        k4.metric("Operator: power not bought minus running cost, at most",
                  f"${(avoided - running) / 1e6:,.1f}M a year",
                  f"${avoided / 1e6:,.1f}M at the price cap - ${running / 1e6:,.1f}M",
                  delta_color="off", delta_arrow="off")
        st.dataframe(r.round({"Dependable MW": 0, "Hours called a year": 0, "MWh a year": 0,
                              "Running cost ($k/yr)": 0}), hide_index=True, width="stretch")

        def strategy(sh_mw, sh_h, b_mw, b_h, g_mw, g_h, g_firm):
            out = 0.0
            for mw, hrs, av, firm in ((sh_mw, sh_h, 1.0, False), (b_mw, b_h, 1.0, True),
                                      (g_mw, g_h, gen_avail, g_firm)):
                if mw > 0 and firm:
                    out += mw * sitecalc.credit_at(credit, hrs) * av
            return out

        presets = {
            "Shift 3% for 3 h": (site * 0.03, 3, 0, 0, 0, 0, False),
            "Battery 20% for 4 h": (0, 0, site * 0.2, 4, 0, 0, False),
            "Generators 50%, 48 h fuel, verified": (0, 0, 0, 0, site * 0.5, 48, True),
            "Generators 50%, 48 h fuel, not verified": (0, 0, 0, 0, site * 0.5, 48, False),
            "All three (generators verified)": (site * 0.03, 3, site * 0.2, 4, site * 0.5,
                                                48, True),
        }
        comp = pd.DataFrame([{"Strategy": k, "Firm dependable MW": round(strategy(*v)),
                              "System value ($M/yr)": round(strategy(*v) * per_mw / 1e6, 1)}
                             for k, v in presets.items()])
        st.markdown(f"**Compared, for a {site:,} MW site:**")
        st.dataframe(comp, hide_index=True, width="stretch")
        st.caption(
            f"Capacity credit: firm MW added per MW in the {yr} mid-case hourly model, by how "
            "long the resource lasts (it refills between events); generators also break down "
            f"{A.efor['default']:.0%} of the time. Value of firm MW: Brattle / S&L 2026 ERCOT "
            f"CONE (${F.peaker_cost_kw_year:.0f}/kW-yr) grossed up for peaker outages. Shifting "
            "is conditional unless contracted and tested; generators are firm only if permitted, "
            "tested and fuel-secure. Hours called and energy come from the model's dispatch of "
            "a resource of that duration. The operator figure is an upper bound (every MWh at "
            f"the ${F.price_cap_usd_mwh:,.0f}/MWh cap); demand-response payments and the value "
            "of a faster connection are not included. One site is small next to the grid, so "
            "its credit is assumed not to depend on its size."
        )
