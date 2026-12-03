"""Can the grid keep up? Dashboard. Run: `uv run streamlit run app/streamlit_app.py`."""

import streamlit as st

from gridkeepup import adequacy, charts, config, demand, manual, supply

st.set_page_config(page_title="Can the grid keep up? Texas data centers vs ERCOT", layout="wide")

REPO = "https://github.com/nzhang05/can-the-grid-keep-up"


def _intro() -> None:
    """Headline numbers, read from the committed results so they never go stale."""
    queue_gw = sum(float(st_["gw"]) for st_ in config.assumptions()["demand"]["stages"])
    peak_gw = manual.reference("record_peak_demand") / 1000
    dc = demand.project(demand.DemandAssumptions.from_config())
    dc_2030 = dc[(dc["scenario"] == "mid")].sort_values("year").iloc[-1]
    summ = adequacy.load_results("adequacy_summary")
    head = adequacy.load_results("adequacy_headroom")
    flex = adequacy.load_results("flex_by_year")
    std = adequacy.AdequacyAssumptions.from_config().standard

    st.title(f"{queue_gw:,.0f} GW of new demand, mostly data centers, wants to plug into "
             "Texas's grid. Can it keep up?")
    if summ.empty or head.empty:
        st.markdown("An open, hour-by-hour model of ERCOT's data center boom.")
        return
    mid = summ[(summ["demand"] == "mid") & (summ["supply"] == "mid")].sort_values("year").iloc[-1]
    gap = head[(head["demand"] == "mid") & (head["supply"] == "mid")].sort_values("year").iloc[-1]
    year = int(mid["year"])
    best = None
    if not flex.empty:
        last = flex[flex["year"] == flex["year"].max()].sort_values("rate")
        best = last.iloc[-1]
    flex_line = (
        f" If most new data centers can pause, or switch to backup power, for about "
        f"{best['curtailed_hours']:.0f} hours a year, that gap closes."
        if best is not None and best["headroom_gw"] > 0 else ""
    )
    st.markdown(
        f"#### Not on current plans. By {year}, ERCOT would be about "
        f"**{-gap['headroom_gw']:.0f} GW short** of Texas's reliability standard, with most "
        f"of the risk in winter.{flex_line}"
    )
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Large-load requests in ERCOT's queue", f"{queue_gw:,.0f} GW",
              f"{queue_gw / peak_gw:.0f}x Texas's record peak", delta_color="off")
    c2.metric(f"Data centers likely to connect by {year}", f"{dc_2030['peak_gw']:.0f} GW",
              "after most requests drop out", delta_color="off")
    c3.metric(f"Rotating-outage risk in {year}", f"{mid['lole']:.2f} a year",
              f"{mid['lole'] / std:.0f}x the 1-in-10-years standard", delta_color="inverse")
    if best is not None:
        c4.metric(f"If data centers can pause, {year}", f"{best['headroom_gw']:.1f} GW spare",
                  f"instead of {-gap['headroom_gw']:.1f} GW short", delta_color="normal")
    st.caption(
        "Mid case. Built from public data (ERCOT, EIA, LBNL, NERC) and tested against the "
        "real 2019-2025 weather, including Winter Storm Uri. Every assumption is documented "
        f"and the code is open: [GitHub]({REPO}). Scroll for the four steps: how much load is "
        "coming, what gets built, how the grid holds up hour by hour, and what flexibility buys."
    )
    st.divider()


_intro()

st.header("1. How much data center load is coming?")
st.plotly_chart(charts.story_demand_funnel(), width="stretch")
a = demand.DemandAssumptions.from_config()
st.caption(
    f"Each ERCOT queue stage x a connection probability x the data center share "
    f"({a.datacenter_share:.0%}), connecting from {a.first_new_connection_year} and ramping "
    f"over {a.ramp_years:.0f} years; {a.peak_factor:.0%} of nameplate drawn at peak. "
    "Assumptions and sources: docs/demand-assumptions.md."
)
with st.expander("Demand scenarios over time"):
    st.plotly_chart(charts.v1_demand_scenarios(), width="stretch")
    st.dataframe(demand.project(a), hide_index=True, width="stretch")
with st.expander("The queue vs Texas's record peak"):
    st.plotly_chart(charts.v0_queue_vs_peak(), width="stretch")
    st.caption("A queue request is not a data center: most requests are early-stage and many "
               "will never connect.")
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
        st.warning(f"{n} hand-entered figures are not yet checked against the original slide.")

st.header("2. What gets built")
st.plotly_chart(charts.story_supply_bridge(), width="stretch")
st.caption(
    "Today's ERCOT fleet (EIA-860M, Oct 2026) minus announced retirements, plus planned "
    "projects weighted by their chance of being built: EIA-860M to 2027, ERCOT's queue from "
    "2028, timed by how long ERCOT projects have historically taken to come online. Queue "
    "wind and solar not yet under construction are cut by 0 / 50 / 100% (high / mid / low) "
    "for the end of federal tax credits. Gas not yet committed can't come online before 2032 "
    "(turbine backlog). The model does not cap yearly build rates: mid adds 21-27 GW a year "
    "in 2028-2030 vs ERCOT's record 15.3 GW (2025). Installed GW, not what each fuel delivers "
    "at peak. Assumptions: docs/supply-assumptions.md."
)
with st.expander("Capacity by fuel and scenario over time"):
    st.plotly_chart(charts.v2_supply_by_fuel(), width="stretch")
    st.dataframe(supply.totals(supply.project_or_snapshot()), width="stretch")

summary = adequacy.load_results("adequacy_summary")
if summary.empty:
    st.info("Run `uv run gridkeepup adequacy` to produce the hourly results.")
    st.stop()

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

st.header("4. How short, and when")
st.plotly_chart(charts.story_gap(), width="stretch")
st.caption(
    "Every hour of seven weather years (2019-2025), replayed on each future year's grid: "
    "load scaled to today and grown, plus new data centers; wind and solar from each "
    "hour's weather; batteries shaving the tightest hours; gas, coal and nuclear plants "
    "failing at random at their forced outage rates, with extra outages in winter storms. "
    "A Uri-like storm is weighted at its 2% yearly chance. A calibration term (5.75 GW of "
    "resources the model can't see) makes the model match ERCOT's 2019-2025 emergency "
    "record. Assumptions: docs/adequacy-assumptions.md."
)
st.plotly_chart(charts.story_risk_calendar(), width="stretch")
with st.expander("Expected outage events and headroom, every scenario"):
    st.plotly_chart(charts.v3_adequacy(summary), width="stretch")
    room = adequacy.load_results("adequacy_headroom")
    if not room.empty:
        st.caption("GW of flat load the grid could add (+) or would need to drop in risky "
                   "hours (-) to reach 0.1 loss-of-load events a year.")
        st.dataframe(room.pivot_table(index=["demand", "supply"], columns="year",
                                      values="headroom_gw").round(1), width="stretch")

flex = adequacy.load_results("flex_by_year")
if not flex.empty:
    st.header("5. What if data centers could pause?")
    fa = adequacy.FlexAssumptions.from_config()
    hours = flex[flex["rate"] > 0].groupby("rate")["curtailed_hours"]
    lo_rate, hi_rate = min(fa.rates), max(fa.rates)
    st.markdown(
        "Section 4 treated data centers like any other load: always on. But unlike a "
        "hospital or a home, many can **cut what they draw from the grid for a few hours** "
        "when power runs short, without shutting down:"
    )
    w1, w2, w3 = st.columns(3)
    w1.markdown(
        "**Hold work that can wait.** Training AI models, batch jobs and video processing "
        "can be slowed or rescheduled. Field trials have cut a GPU cluster's power by 25% "
        "for three hours, and by up to 40%, while urgent work kept running."
    )
    w2.markdown(
        "**Move work elsewhere.** Requests that can't wait, like chatbot answers, can be "
        "sent to data centers in other regions where power is plentiful."
    )
    w3.markdown(
        "**Switch to backup power.** Data centers already have on-site generators. Running "
        "them keeps the computers on while taking the load off the grid."
    )
    st.markdown(
        "**Why it matters in Texas.** Since 2025, state law (SB 6) requires new loads of "
        "75 MW or more to accept being cut in a grid emergency, and lets ERCOT ask sites with "
        "backup generators to switch to them. Elsewhere, Google has signed 1 GW of such "
        "agreements with US utilities.\n\n"
        "**What the model assumes.** New data centers (connected from 2026) step down in the "
        "hours with the highest outage risk, after batteries, within a yearly budget: "
        f"{lo_rate * 100:g}% to {hi_rate * 100:g}% of their yearly energy. At "
        f"{hi_rate * 100:g}%, that is at most {hi_rate * 8760:.0f} hours a year at full cut; "
        f"in practice partial cuts spread over about {hours.min().min():.0f}-"
        f"{hours.max().max():.0f} hours a year. Tight days are forecast a day or more ahead, "
        "so cuts are planned, not sudden."
    )
    st.plotly_chart(charts.story_flex_risk(flex), width="stretch")
    st.plotly_chart(charts.story_flex_gap(flex), width="stretch")
    last = flex[flex["year"] == flex["year"].max()]
    rows = last[last["rate"] > 0].sort_values("rate")
    st.markdown(f"**What it's worth.** Each GW of shortfall closed is a gas peaker Texas "
                f"doesn't have to build ({int(last['year'].iloc[0])}):")
    cols = st.columns(len(rows))
    for col, (_, r) in zip(cols, rows.iterrows(), strict=True):
        col.metric(f"Pause up to {r['rate'] * 100:g}% in {int(r['year'])}",
                   f"${r['peaker_cost_musd'] / 1000:.1f}B a year",
                   f"{r['gap_closed_gw']:.1f} GW of peakers avoided", delta_color="off")
        col.caption(f"About {r['curtailed_hours']:.0f} hours and "
                    f"{r['curtailed_mwh'] / 1000:,.0f} GWh curtailed a year: worth "
                    f"${r['break_even_usd_mwh']:,.0f} per MWh not used (ERCOT's price cap is "
                    "$5,000/MWh).")
    share = adequacy.load_results("flex_share")
    with st.expander("How realistic is this? What if only some data centers can pause"):
        st.markdown(
            "The charts above assume **all** new data center load can step down. That is the "
            "optimistic end. Most AI capacity now answers user requests in real time "
            "(inference), which can't simply wait: Ember (2026) estimates about 87% of 2030 "
            "data center capacity is latency-sensitive. Backup generators are the bigger "
            "lever, but they have permit and fuel limits, especially in a multi-day winter "
            "storm. Data centers also promise customers near-perfect uptime, so flexibility "
            "has to be written into contracts."
        )
        if not share.empty:
            t = share.pivot_table(index="flexible_share", columns="year",
                                  values="headroom_gw")
            none = share.groupby("year")["no_flex_headroom_gw"].first()
            t.loc[0.0] = none
            t = t.sort_index()
            t.index = ["None" if x == 0 else f"{x:.0%}" for x in t.index]
            t.index.name = "Share of new data center load that can step down"
            st.markdown(f"Firm capacity short (-) or spare (+), GW, with up to "
                        f"{share['rate'].iloc[0] * 100:g}% of the year:")
            st.dataframe(t.style.format("{:+.1f}"), width="stretch")
            st.caption(
                "What matters is how many megawatts can come off, not for how many hours: "
                "with a smaller flexible share, a bigger yearly budget barely helps. 15% is "
                "roughly the share Ember considers shiftable."
            )
    st.caption(
        "Sources: Texas SB 6 (2025); EPRI DCFlex / Emerald AI field trials (Phoenix 2025, "
        "London 2026); Google (Mar 2026); Ember, Data centres for grids (Oct 2026). Peakers "
        "priced at ERCOT's 2026 cost of new entry ($288/kW-year, Brattle). Every assumption: "
        "docs/flexibility-assumptions.md."
    )
