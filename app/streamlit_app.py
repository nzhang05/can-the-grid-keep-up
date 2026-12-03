"""Can the grid keep up? Dashboard. Run: `uv run streamlit run app/streamlit_app.py`."""

import pandas as pd
import streamlit as st

from gridkeepup import adequacy, charts, config, demand, manual, supply

st.set_page_config(page_title="Can the grid keep up? Texas data centers vs ERCOT", layout="wide")

REPO = "https://github.com/nzhang05/can-the-grid-keep-up"
DOCS = f"{REPO}/blob/main/docs"
A = adequacy.AdequacyAssumptions.from_config()
F = adequacy.FlexAssumptions.from_config()
STAGES = config.assumptions()["demand"]["stages"]
REVIEWED_GW = sum(float(s["gw"]) for s in STAGES
                  if "Batch Zero" in s["name"] or s["name"] == "Excluded")
LOLE_NOTE = (
    "A loss-of-load event is a day when ERCOT would have to order rotating outages. "
    "0.6 expected events a year means about six such days per decade on average over the "
    "weather years modelled; it is not a 60% chance of blackouts in a given year."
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
    c3.metric(f"Expected loss-of-load events, {year}", f"{mid['lole']:.2f} a year",
              f"standard: {A.standard} a year", delta_color="off", delta_arrow="off")
    if hl is not None:
        c4.metric(f"If half of new data centers step down, {year}",
                  short_or_spare(hl["headroom_gw"]),
                  f"instead of {-gap['headroom_gw']:.1f} GW short",
                  delta_color="off", delta_arrow="off")
    st.caption(
        f"Mid case. {LOLE_NOTE} Built from public data (ERCOT, EIA, LBNL, NERC) and replayed "
        "on the real 2019-2025 weather, including Winter Storm Uri. Every assumption is "
        f"documented and the code is open: [GitHub]({REPO})."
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

st.subheader("Texas's standard has three parts")
mm = mid_mid(summary)
if "p_duration" in mm:
    tol = A.exceedance_tolerance
    t = pd.DataFrame({
        "Frequency: expected loss-of-load events a year (limit 0.1)":
            [f"{v:.2f} {'✗' if v > A.standard else '✓'}" for v in mm["lole"]],
        f"Duration: chance an event lasts {A.duration_hours}+ hours (limit {tol:.0%})":
            [f"{v:.2%} {'✗' if v > tol else '✓'}" for v in mm["p_duration"]],
        "Magnitude: chance load shed exceeds what can be safely rotated "
        f"(limit {tol:.0%})": [f"{v:.2%} {'✗' if v > tol else '✓'}" for v in mm["p_magnitude"]],
    }, index=mm["year"].astype(str)).T
    st.dataframe(t, width="stretch")
    st.caption(
        "Mid case. 16 TAC 25.508 requires all three. The rotatable amount follows ERCOT's method "
        f"({A.magnitude_share:.0%} of the 75th-percentile winter base load"
        + (f": {mm['magnitude_mw'].min() / 1000:.1f}-{mm['magnitude_mw'].max() / 1000:.1f} GW "
           "here" if "magnitude_mw" in mm else "")
        + "). The model assumes plant outages hold for the length of an event. The "
        "firm-capacity gap above is measured against the frequency limit only; the duration "
        "limit, driven by long winter storms, is failed by a wider margin."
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
    st.markdown(f"**What it's worth in {yr}.** Each GW of shortfall closed is gas peakers Texas "
                "doesn't have to build:")
    v = pd.DataFrame({
        "Scenario": last["label"],
        "Flexible load (GW)": last["flexible_gw"].round(1),
        "Shortfall closed (GW)": last["gap_closed_gw"].round(1),
        "Peakers avoided (GW)": last["peakers_avoided_gw"].round(1),
        f"Avoided cost at ${F.peaker_cost_kw_year:.0f}/kW-yr ($M/yr)":
            last["peaker_cost_musd"].round(0),
        f"At ${F.peaker_cost_kw_year_high:.0f}/kW-yr ($M/yr)":
            last["peaker_cost_high_musd"].round(0),
        "Per kW of flexible load ($/kW-yr)": last["value_usd_kw_year"].round(0),
        "Hours with cuts": last["curtailed_hours"].round(0),
        "Energy cut (GWh)": (last["curtailed_mwh"] / 1000).round(0),
    })
    st.dataframe(v, hide_index=True, width="stretch")
    st.caption(
        "A capacity value, not an energy price: the cost of the gas peakers that would close "
        "the same gap (Brattle / S&L 2026 ERCOT CONE study, frame CT for 2030 entry: "
        f"${F.peaker_cost_kw_year:.0f}/kW-year level-real; ${F.peaker_cost_kw_year_high:.0f} "
        "assuming constant nominal revenues). A peaker is out of service about 9% of the time, "
        "so each GW of firm capacity takes about 1.1 GW of peakers. 'Per kW of flexible load' "
        "is what that saving is worth per kW that can step down, comparable to a demand "
        "response capacity payment. Not modelled: what stepping down costs the data center "
        "(lost compute, backup fuel, emissions)."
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
