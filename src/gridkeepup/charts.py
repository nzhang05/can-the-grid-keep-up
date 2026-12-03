"""Charts shared by the CLI (HTML export) and the Streamlit app."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from gridkeepup import manual
from gridkeepup.fetch import eia930

QUEUE_COLOR = "#2563eb"
PEAK_COLOR = "#6b7280"


MIN_HOURS_FOR_PEAK = 8700   # skip years with only a few hours of data (e.g. UTC/Texas edges)


def annual_peaks(demand: pd.DataFrame) -> pd.DataFrame:
    """Highest hourly demand per calendar year (Texas time), in GW, for near-complete years."""
    if demand.empty:
        return pd.DataFrame(columns=["year", "peak_gw", "peak_hour"])
    local = demand.assign(ts=demand["timestamp_utc"].dt.tz_convert("US/Central"))
    years = local["ts"].dt.year
    counts = years.value_counts()
    local = local[years.map(counts) >= MIN_HOURS_FOR_PEAK]
    if local.empty:
        return pd.DataFrame(columns=["year", "peak_gw", "peak_hour"])
    idx = local.groupby(local["ts"].dt.year)["value_mwh"].idxmax().dropna()
    peaks = local.loc[idx, ["ts", "value_mwh"]]
    return pd.DataFrame({
        "year": peaks["ts"].dt.year.to_numpy(),
        "peak_gw": peaks["value_mwh"].to_numpy() / 1000,
        "peak_hour": peaks["ts"].to_numpy(),
    })


def load_peaks_snapshot() -> pd.DataFrame:
    from gridkeepup.paths import DERIVED_DIR
    path = DERIVED_DIR / "annual_peaks.csv"
    if not path.exists():
        return pd.DataFrame(columns=["year", "peak_gw", "peak_hour"])
    return pd.read_csv(path)


def v0_queue_vs_peak(queue: pd.DataFrame | None = None,
                     record_peak_mw: float | None = None,
                     demand: pd.DataFrame | None = None) -> go.Figure:
    """ERCOT's large-load queue over time against the grid's all-time peak demand."""
    queue = manual.large_load_queue() if queue is None else queue
    record_peak_mw = manual.reference("record_peak_demand") if record_peak_mw is None \
        else record_peak_mw
    demand = eia930.load("demand") if demand is None else demand
    peak_gw = record_peak_mw / 1000
    try:
        peak_label = f"{manual.reference_date('record_peak_demand'):%b %Y}"
    except (KeyError, IndexError, ValueError):
        peak_label = "record"
    latest = queue.iloc[-1]
    ratio = latest["total_large_load_gw"] / peak_gw

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=queue["as_of"], y=queue["total_large_load_gw"], mode="lines+markers",
        name="Large-load requests tracked by ERCOT",
        line={"color": QUEUE_COLOR, "width": 3}, marker={"size": 8},
        hovertemplate="%{x|%b %Y}: %{y:,.0f} GW<extra></extra>",
    ))
    peaks = annual_peaks(demand) if not demand.empty else load_peaks_snapshot()
    if not peaks.empty:
        fig.add_trace(go.Scatter(
            x=pd.to_datetime(peaks["year"].astype(str) + "-07-01"), y=peaks["peak_gw"],
            mode="markers", name="Actual annual peak demand (EIA-930)",
            marker={"color": PEAK_COLOR, "size": 8, "symbol": "diamond"},
            hovertemplate="%{x|%Y} peak: %{y:,.1f} GW<extra></extra>",
        ))
    fig.add_hline(
        y=peak_gw, line={"color": PEAK_COLOR, "dash": "dash", "width": 1.5},
        annotation_text=f"All-time peak demand: {peak_gw:,.1f} GW ({peak_label})",
        annotation_position="top left",
    )
    fig.update_layout(
        title={
            "text": f"ERCOT's large-load queue is {ratio:.1f}x the grid's all-time peak"
                    f"<br><sup>{latest['total_large_load_gw']:,.0f} GW of requests "
                    f"({latest['as_of']:%b %Y}), mostly data centers</sup>",
            "x": 0.01,
        },
        yaxis_title="GW", xaxis_title=None, template="simple_white",
        legend={"orientation": "h", "y": -0.15}, margin={"t": 90},
        hovermode="x unified",
    )
    fig.update_yaxes(rangemode="tozero", gridcolor="#e5e7eb", showgrid=True)
    return fig


def v1_demand_scenarios(proj: pd.DataFrame | None = None,
                        record_peak_mw: float | None = None) -> go.Figure:
    """New data center load at system peak, 2026 to horizon end: mid line, low-high band."""
    from gridkeepup import demand

    proj = demand.project() if proj is None else proj
    record_peak_mw = manual.reference("record_peak_demand") if record_peak_mw is None \
        else record_peak_mw
    wide = proj.pivot(index="year", columns="scenario", values="peak_gw")
    end = wide.index.max()
    lo, mid, hi = wide.loc[end, "low"], wide.loc[end, "mid"], wide.loc[end, "high"]
    share = mid / (record_peak_mw / 1000)

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=list(wide.index) + list(wide.index[::-1]),
        y=list(wide["high"]) + list(wide["low"][::-1]),
        mode="lines", fill="toself", fillcolor="rgba(37, 99, 235, 0.15)", line={"width": 0},
        name="Low to high scenario", hoverinfo="skip",
    ))
    fig.add_trace(go.Scatter(
        x=wide.index, y=wide["mid"], mode="lines+markers", name="Mid scenario",
        line={"color": QUEUE_COLOR, "width": 3}, marker={"size": 8},
        customdata=wide[["low", "high"]].to_numpy(),
        hovertemplate="%{x}: %{y:.1f} GW (range %{customdata[0]:.1f} to "
                      "%{customdata[1]:.1f})<extra></extra>",
    ))
    for label, value in (("high", hi), ("low", lo)):
        fig.add_annotation(x=end, y=value, text=f"{label}: {value:.0f} GW", showarrow=False,
                           xanchor="left", xshift=10, font={"color": PEAK_COLOR})
    fig.add_annotation(x=end, y=mid, text=f"mid: {mid:.0f} GW", showarrow=False,
                       xanchor="left", xshift=10, font={"color": QUEUE_COLOR})
    fig.update_layout(
        title={
            "text": f"Data centers could add {lo:.0f} to {hi:.0f} GW to ERCOT's peak by {end}"
                    f"<br><sup>Mid case {mid:.0f} GW, about {share:.0%} of today's record "
                    "peak. New load only; excludes crypto and load already drawing power</sup>",
            "x": 0.01,
        },
        yaxis_title="GW added at system peak", xaxis={"dtick": 1, "title": None},
        template="simple_white", legend={"orientation": "h", "y": -0.15},
        margin={"t": 90, "r": 90},
    )
    fig.update_yaxes(rangemode="tozero", gridcolor="#e5e7eb", showgrid=True)
    return fig


FUEL_COLORS = {
    "Nuclear": "#7c3aed", "Coal": "#57534e", "Gas": "#f97316", "Wind": "#0ea5e9",
    "Solar": "#eab308", "Storage": "#10b981", "Hydro": "#1d4ed8", "Other": "#a8a29e",
}


def v2_supply_by_fuel(proj: pd.DataFrame | None = None) -> go.Figure:
    """Mid-scenario installed capacity by fuel (stacked), with low/high totals as markers."""
    from gridkeepup import supply

    proj = supply.project_or_snapshot() if proj is None else proj
    mid = proj[proj["scenario"] == "mid"].pivot(index="year", columns="fuel",
                                                values="capacity_gw")
    tot = supply.totals(proj)
    last = tot.index.max()
    today = pd.Series(proj.attrs.get("today_by_fuel_gw") or mid.loc[tot.index.min()].to_dict())
    today_total = today.sum()
    by_fuel_growth = (mid.loc[last] - today.reindex(mid.columns, fill_value=0.0)) \
        .sort_values(ascending=False)
    top = ", ".join(f"{f.lower()} +{v:.0f}" for f, v in by_fuel_growth.head(3).items() if v >= 1)
    src = proj.attrs.get("sources", "EIA-860M")
    src = "EIA-860M to 2027, ERCOT queue from 2028" if "GIS" in src else "EIA-860M planned projects"

    fig = go.Figure()
    for fuel in [f for f in supply.FUEL_ORDER if f in mid.columns]:
        fig.add_trace(go.Bar(x=mid.index, y=mid[fuel], name=fuel,
                             marker_color=FUEL_COLORS.get(fuel),
                             hovertemplate=f"{fuel} %{{x}}: %{{y:.1f}} GW<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=tot.index, y=tot["high"], mode="markers", name="High scenario total",
        marker={"symbol": "triangle-up", "size": 10, "color": PEAK_COLOR},
        hovertemplate="High total %{x}: %{y:.0f} GW<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=tot.index, y=tot["low"], mode="markers", name="Low scenario total",
        marker={"symbol": "triangle-down", "size": 10, "color": PEAK_COLOR},
        hovertemplate="Low total %{x}: %{y:.0f} GW<extra></extra>"))
    fig.update_layout(
        barmode="stack",
        title={"text": f"ERCOT capacity could grow from {today_total:.0f} GW today to "
                       f"{tot.loc[last, 'mid']:.0f} GW by {last} (mid case)"
                       f"<br><sup>Net summer GW, expected values: {src}. "
                       f"Biggest gains since today: {top} GW</sup>", "x": 0.01},
        yaxis_title="Installed capacity (GW, net summer)", xaxis={"dtick": 1, "title": None},
        template="simple_white", legend={"orientation": "h", "y": -0.15}, margin={"t": 90},
    )
    fig.update_yaxes(gridcolor="#e5e7eb", showgrid=True)
    return fig


SUPPLY_SHADES = {"low": "#93c5fd", "mid": "#2563eb", "high": "#1e3a8a"}   # one hue, ordered


def v3_adequacy(summary: pd.DataFrame | None = None) -> go.Figure:
    """Expected loss-of-load events per year (mid demand), by supply scenario, vs the standard."""
    from gridkeepup import adequacy

    s = adequacy.load_results("adequacy_summary") if summary is None else summary
    a = adequacy.AdequacyAssumptions.from_config()
    s = s[s["demand"] == "mid"]
    mid = s[s["supply"] == "mid"].set_index("year")
    fig = go.Figure()
    for scen in ("low", "mid", "high"):
        d = s[s["supply"] == scen].sort_values("year")
        fig.add_trace(go.Scatter(
            x=d["year"], y=d["lole"], mode="lines+markers", name=f"{scen.title()} supply",
            line={"color": SUPPLY_SHADES[scen], "width": 2 if scen != "mid" else 3},
            marker={"size": 8},
            hovertemplate=f"{scen.title()} supply %{{x}}: %{{y:.2f}} events / year<extra></extra>"))
        last = d.iloc[-1]
        fig.add_annotation(x=last["year"], y=float(np.log10(last["lole"])), xanchor="left",
                           xshift=8, showarrow=False, text=f"{scen.title()} supply",
                           font={"color": "#374151", "size": 12})
    fig.add_hline(y=a.standard, line={"color": PEAK_COLOR, "dash": "dash", "width": 1.5})
    fig.add_annotation(x=s["year"].min(), y=float(np.log10(a.standard)), yshift=-12,
                       xanchor="left", showarrow=False, font={"color": "#374151", "size": 12},
                       text="Texas standard: 0.1 (one event in 10 years)")
    worst = mid["lole"].idxmax()
    share = mid["winter_share"].mean()
    wys = adequacy.load_results("adequacy_by_weather_year")["weather_year"]
    wy = f"{wys.min()}-{wys.max()}" if len(wys) else "2019-2025"
    fig.update_layout(
        title={"text": f"Mid case: {mid['lole'].min():.2f}-{mid['lole'].max():.2f} expected "
                       f"loss-of-load events a year, above Texas's 0.1 standard "
                       f"(tightest: {worst})"
                       f"<br><sup>Mid data center demand. Expected loss-of-load events per "
                       f"year across weather years {wy}; {share:.0%} of the mid-case risk "
                       f"is in winter storms</sup>", "x": 0.01},
        yaxis={"type": "log", "title": "Loss-of-load events per year (log scale)",
               "gridcolor": "#e5e7eb", "tickvals": [0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20],
               "ticktext": ["0.05", "0.1", "0.2", "0.5", "1", "2", "5", "10", "20"]},
        xaxis={"dtick": 1, "title": None, "range": [s["year"].min() - 0.3,
                                                    s["year"].max() + 0.8]},
        template="simple_white", legend={"orientation": "h", "y": -0.15}, margin={"t": 90},
    )
    return fig


# ---------------------------------------------------------------- story charts (one finding each)

STORY_FONT = {"family": "Inter, Helvetica, Arial, sans-serif", "size": 14, "color": "#1f2937"}
INK_2 = "#6b7280"
GRID = "#e5e7eb"
ACCENT = "#2563eb"
SHORT = "#dc2626"


def _wrap(text: str, width: int) -> list[str]:
    """Split ``text`` into lines of at most ``width`` characters (Plotly titles don't wrap)."""
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + ([line] if line else [])


def _story_layout(fig: go.Figure, title: str, subtitle: str, **kw) -> go.Figure:
    """Shared look. Title and subtitle wrap so they are never cut off on narrow screens."""
    t = _wrap(title, 80)
    sub = _wrap(subtitle, 125)
    top = 50 + 26 * len(t) + 18 * len(sub)
    fig.update_layout(
        title={"text": "<br>".join(t), "x": 0.01, "font": {"size": 19},
               "subtitle": {"text": "<br>".join(sub), "font": {"size": 13, "color": INK_2}}},
        template="simple_white", font=STORY_FONT, showlegend=False,
        margin={"t": top, "l": 70, "r": 40, "b": 50}, **kw)
    return fig


def story_demand_funnel(proj: pd.DataFrame | None = None, year: int = 2030) -> go.Figure:
    """From the requests ERCOT reviewed to what the mid case expects at the summer peak."""
    from gridkeepup import config, demand
    stages = config.assumptions()["demand"]["stages"]
    reviewed = sum(float(st["gw"]) for st in stages
                   if "Batch Zero" in st["name"] or st["name"] == "Excluded")
    included = sum(float(st["gw"]) for st in stages if "Batch Zero" in st["name"])
    connected_now = sum(float(st["gw"]) for st in stages
                        if not st.get("in_baseline") and "Batch Zero" not in st["name"]
                        and st["name"] != "Excluded")
    proj = demand.project() if proj is None else proj
    mid = proj[(proj["scenario"] == "mid") & (proj["year"] == year)].iloc[0]
    labels = ["Requests ERCOT reviewed<br>(Batch Zero, Sep 2026)",
              "Conditionally included<br>(not yet approved)",
              f"Expected to connect<br>by {year} (mid case)",
              f"Drawing at the {year}<br>summer peak"]
    values = [reviewed, included, float(mid["connected_gw"]), float(mid["peak_gw"])]
    notes = [f"{reviewed:,.0f} GW", f"{included:,.0f} GW ({reviewed - included:,.0f} GW excluded)",
             f"{values[2]:,.0f} GW (incl. {connected_now:.1f} GW already energized or approved)",
             f"{values[3]:,.0f} GW"]
    fig = go.Figure(go.Bar(
        y=labels, x=values, orientation="h", marker_color=["#bfdbfe", "#93c5fd", "#3b82f6", ACCENT],
        text=notes, textposition="outside", cliponaxis=False,
        hovertemplate="%{y}: %{x:,.1f} GW<extra></extra>"))
    fig.update_yaxes(autorange="reversed", title=None)
    fig.update_xaxes(title="GW", gridcolor=GRID, showgrid=True, range=[0, reviewed * 1.25])
    return _story_layout(
        fig, f"{reviewed:,.0f} GW requested, about {values[3]:.0f} GW drawing at the {year} peak",
        "Large-load requests reviewed by ERCOT (about 90% data centers) vs the mid case. "
        "Source: ERCOT Batch Zero update (Sep 2026); model")


def story_supply_bridge(proj: pd.DataFrame | None = None, year: int = 2030) -> go.Figure:
    """Installed capacity today to ``year`` (mid), step by fuel."""
    from gridkeepup import supply
    proj = supply.project_or_snapshot() if proj is None else proj
    today = pd.Series(proj.attrs["today_by_fuel_gw"])
    end = proj[(proj["scenario"] == "mid") & (proj["year"] == year)]
    end = end.set_index("fuel")["capacity_gw"]
    delta = (end - today.reindex(end.index).fillna(0)).sort_values(ascending=False)
    big = delta[delta.abs() >= 1.0]
    other = delta.drop(big.index).sum()
    steps = list(big.items()) + ([("Other", other)] if abs(other) >= 0.05 else [])
    names = ["Today"] + [("Batteries" if f == "Storage" else f) for f, _ in steps] + [str(year)]
    base, height, colors, text = [0.0], [today.sum()], ["#9ca3af"], [f"{today.sum():.0f}"]
    run = today.sum()
    for f, v in steps:
        base.append(run if v >= 0 else run + v)
        height.append(abs(v))
        colors.append(FUEL_COLORS.get(f, "#a8a29e"))
        text.append(f"{v:+.1f}")
        run += v
    base.append(0.0)
    height.append(run)
    colors.append("#9ca3af")
    text.append(f"{run:.0f}")
    fig = go.Figure(go.Bar(x=names, y=height, base=base, marker_color=colors, text=text,
                           textposition="outside", cliponaxis=False,
                           hovertemplate="%{x}: %{text} GW<extra></extra>"))
    fig.update_yaxes(title="Installed GW", range=[min(base[1:-1] + [today.sum()]) * 0.85,
                                                  run * 1.06], gridcolor=GRID, showgrid=True)
    gas = dict(steps).get("Gas", 0.0)
    return _story_layout(
        fig, f"{today.sum():.0f} GW today to {run:.0f} GW in {year}, mostly batteries and solar",
        f"Change in installed capacity by fuel, mid case; gas adds only {gas:+.1f} GW because "
        "turbines ordered now arrive in 2032 or later. Source: EIA-860M (Oct 2026), ERCOT GIS; "
        "model")


def story_stressed_day(day: pd.DataFrame | None = None) -> go.Figure:
    """The tightest ordinary day of the final year, hour by hour."""
    from gridkeepup import adequacy
    d = adequacy.load_results("adequacy_stressed_day") if day is None else day
    hours = [f"{(h % 12) or 12}{'am' if h < 12 else 'pm'}" for h in d["hour"]]
    fig = go.Figure()
    for col, name, color in (("thermal_gw", "Gas, coal, nuclear (after storm outages)",
                              FUEL_COLORS["Gas"]),
                             ("firm_other_gw", "Industrial plants and other firm", "#a8a29e"),
                             ("renewables_gw", "Wind, solar, hydro", FUEL_COLORS["Wind"]),
                             ("battery_gw", "Batteries", FUEL_COLORS["Storage"])):
        fig.add_trace(go.Scatter(x=hours, y=d[col], name=name, stackgroup="s", mode="lines",
                                 line={"width": 0.5, "color": color}, fillcolor=color,
                                 hovertemplate=f"{name}: %{{y:.1f}} GW<extra></extra>"))
    fig.add_trace(go.Scatter(x=hours, y=d["load_plus_reserve_gw"], name="Load + 1.5 GW reserve",
                             mode="lines", line={"color": "#111827", "width": 2.5},
                             hovertemplate="Load + reserve: %{y:.1f} GW<extra></extra>"))
    short = d["shortfall_gw"]
    fig.add_trace(go.Bar(x=hours, y=short, base=d["load_plus_reserve_gw"] - short,
                         name="Shortfall", marker_color=SHORT, opacity=0.35, width=0.9,
                         hovertemplate="Short by %{y:.1f} GW<extra></extra>"))
    n_short = int((short > 0.05).sum())
    top = (d[["thermal_gw", "firm_other_gw", "renewables_gw", "battery_gw"]].sum(axis=1).max())
    fig.update_yaxes(title="GW", range=[0, max(top, d["load_plus_reserve_gw"].max()) * 1.04],
                     gridcolor=GRID, showgrid=True)
    if short.max() > 0.05:
        t = int(short.to_numpy().argmax())
        fig.add_annotation(x=hours[t], y=float(d["load_plus_reserve_gw"].iloc[t]),
                           text=f"Short by {short.max():.1f} GW", showarrow=True, arrowhead=0,
                           ay=-30, font={"color": SHORT, "size": 12})
    fig.update_xaxes(tickangle=0, nticks=8)
    date = pd.Timestamp(d["weather_date"].iloc[0])
    when = date.strftime("%-d %b %Y")
    a = adequacy.AdequacyAssumptions.from_config()
    storm = next((name.title() for name, w in a.storms.items()
                  if pd.Timestamp(w["start"]).normalize() <= date <= pd.Timestamp(w["end"])), None)
    when += f" (Winter Storm {storm})" if storm else ""
    _story_layout(
        fig, f"A day on the {int(d['year'].iloc[0])} grid: {n_short} hours short, peaking at "
             f"{short.max():.1f} GW",
        f"Available supply by source vs load, weather of {when} on the mid-case "
        f"{int(d['year'].iloc[0])} grid; batteries run out before dawn and after sunset. "
        "Source: EIA-930 weather, EIA-860M fleet; model")
    fig.update_layout(showlegend=True,
                      legend={"orientation": "h", "y": -0.18, "font": {"size": 12}})
    return fig


def story_risk_calendar(cal: pd.DataFrame | None = None) -> go.Figure:
    """Expected unserved energy by month and hour (log colour scale)."""
    from gridkeepup import adequacy
    c = adequacy.load_results("adequacy_risk_calendar") if cal is None else cal
    grid = c.pivot(index="month", columns="hour", values="eue_mwh").reindex(range(1, 13)).fillna(0)
    z = np.log10(grid.to_numpy() + 1)
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    hours = [f"{(h % 12) or 12}{'am' if h < 12 else 'pm'}" for h in grid.columns]
    ticks = [1, 10, 100, 1000]
    fig = go.Figure(go.Heatmap(
        z=z, x=hours, y=months, customdata=grid.to_numpy(), zmin=0, zmax=np.log10(2000),
        colorscale=[[0, "#f3f4f6"], [0.15, "#dbeafe"], [0.5, "#60a5fa"], [1, "#1e3a8a"]],
        xgap=2, ygap=2, hovertemplate="%{y} %{x}: %{customdata:,.0f} MWh a year<extra></extra>",
        colorbar={"title": "MWh a year", "tickvals": [np.log10(t + 1) for t in ticks],
                  "ticktext": [f"{t:,}" for t in ticks], "len": 0.8}))
    fig.update_yaxes(autorange="reversed", title=None)
    fig.update_xaxes(nticks=8, title=None)
    total = grid.to_numpy().sum()
    winter = grid.loc[[12, 1, 2]].to_numpy().sum() / total if total else 0
    year = int(c["year"].iloc[0])
    return _story_layout(
        fig, f"When the lights are at risk: {winter:.0%} in winter storms, the rest on late "
             "summer nights",
        f"Expected unserved energy by month and hour of day, mid case {year} (Uri week excluded; "
        "log scale). Source: model")


def story_gap(room: pd.DataFrame | None = None) -> go.Figure:
    """GW of round-the-clock load that must come off in risky hours to meet the standard."""
    from gridkeepup import adequacy
    r = adequacy.load_results("adequacy_headroom") if room is None else room
    piv = r[r["demand"] == "mid"].pivot(index="year", columns="supply", values="headroom_gw")
    short = (-piv).clip(lower=0)
    years = [str(y) for y in short.index]
    fig = go.Figure(go.Bar(
        x=years, y=short["mid"], marker_color=SHORT, width=0.55,
        error_y={"type": "data", "symmetric": False, "color": "#111827", "thickness": 1.5,
                 "array": (short["low"] - short["mid"]).clip(lower=0),
                 "arrayminus": (short["mid"] - short["high"]).clip(lower=0)},
        text=[f"{v:.1f} GW" for v in short["mid"]], textposition="inside",
        insidetextanchor="start", textfont={"color": "white"},
        customdata=np.stack([short["high"], short["low"]], axis=1),
        hovertemplate="%{x}: %{y:.1f} GW short (range %{customdata[0]:.1f}-%{customdata[1]:.1f})"
                      "<extra></extra>"))
    fig.update_yaxes(title="GW short of the standard", gridcolor=GRID, showgrid=True,
                     rangemode="tozero")
    first, last = short["mid"].iloc[0], short["mid"].iloc[-1]
    return _story_layout(
        fig, f"The grid is {first:.0f}-{short['mid'].iloc[:3].max():.0f} GW short through "
             f"{years[min(2, len(years) - 1)]}, about {last:.0f} GW short by {years[-1]}",
        "Round-the-clock load that would have to come off in risky hours to meet Texas's 0.1 "
        "loss-of-load-events standard; bar = mid supply, line = high to low supply (mid "
        "demand). Source: model")


def story_evening_ramp(net: pd.DataFrame | None = None) -> go.Figure:
    """Average summer net load by hour for each year: the evening ramp grows."""
    from gridkeepup import adequacy
    n = adequacy.load_results("adequacy_net_load_summer") if net is None else net
    years = sorted(n["year"].unique())
    shades = ["#bfdbfe", "#93c5fd", "#3b82f6", "#1d4ed8", "#1e3a8a"]
    shades = shades[-len(years):] if len(years) <= len(shades) else shades
    fig = go.Figure()
    ramps = {}
    for i, y in enumerate(years):
        d = n[n["year"] == y].sort_values("hour")
        hours = [f"{(h % 12) or 12}{'am' if h < 12 else 'pm'}" for h in d["hour"]]
        v = d["net_load_gw"].to_numpy()
        ramps[y] = v[15:23].max() - v[8:16].min()
        last = y == years[-1]
        fig.add_trace(go.Scatter(x=hours, y=v, mode="lines", name=str(y),
                                 line={"color": shades[min(i, len(shades) - 1)],
                                       "width": 3.5 if last else 2, "shape": "spline"},
                                 hovertemplate=f"{y} %{{x}}: %{{y:.1f}} GW<extra></extra>"))
        fig.add_annotation(x=hours[-1], y=v[-1], text=f"{y}", showarrow=False, xshift=24,
                           font={"size": 12, "color": INK_2 if not last else "#111827"})
    fig.update_yaxes(title="Net load, GW", rangemode="tozero", gridcolor=GRID, showgrid=True)
    fig.update_xaxes(nticks=8)
    _story_layout(
        fig, f"The evening ramp gets steeper: {ramps[years[0]]:.0f} GW in {years[0]}, "
             f"{ramps[years[-1]]:.0f} GW by {years[-1]}",
        "Average July-August net load by hour (load minus wind, solar and hydro), mid case: "
        "what gas, coal, nuclear and batteries must pick up between midday and 9 pm. "
        "Source: EIA-930 (2019-2025 weather); model")
    fig.update_layout(margin={"r": 70})
    return fig


def _flex_share(df: pd.DataFrame | None) -> pd.DataFrame:
    from gridkeepup import adequacy
    return adequacy.load_results("flex_share") if df is None else df


def _pct(rate: float) -> str:
    return f"{rate * 100:g}%"


def story_flex_risk(share_df: pd.DataFrame | None = None,
                    share: float | None = None) -> go.Figure:
    """Expected loss-of-load events with and without flexible data centers, split into
    ordinary weather and a Uri-like storm."""
    from gridkeepup import adequacy
    b = _flex_share(share_df)
    f = adequacy.FlexAssumptions.from_config()
    share = f.headline_share if share is None else share
    std = adequacy.AdequacyAssumptions.from_config().standard
    fig = go.Figure()
    groups = ((0.0, "no flexibility", "#9ca3af"),
              (share, f"{share:.0%} of new data center load steps down", ACCENT))
    for sh, label, color in groups:
        d = b[b["flexible_share"].round(6) == round(sh, 6)].sort_values("year")
        years = d["year"].astype(str)
        fig.add_trace(go.Bar(x=years, y=d["lole_ordinary"], name=f"Ordinary weather, {label}",
                             offsetgroup=label, marker_color=color,
                             hovertemplate="%{x} ordinary weather: %{y:.2f}<extra></extra>"))
        fig.add_trace(go.Bar(x=years, y=d["lole_rare"], base=d["lole_ordinary"],
                             name="Uri-like storm (2% a year)", offsetgroup=label,
                             showlegend=sh == 0.0, marker_color="#1f2937",
                             marker_pattern_shape="/", marker_pattern_fgcolor="white",
                             hovertemplate="%{x} Uri-like storm: %{y:.2f}<extra></extra>"))
    fig.add_hline(y=std, line={"color": SHORT, "dash": "dash", "width": 1.5})
    fig.add_annotation(x=1.0, xref="paper", y=std, xanchor="left", showarrow=False,
                       text=f" Standard<br> {std}", font={"color": SHORT, "size": 12})
    last = b["year"].max()
    none = b[(b["year"] == last) & (b["flexible_share"] == 0)].iloc[0]
    flex = b[(b["year"] == last) & (b["flexible_share"].round(6) == round(share, 6))].iloc[0]
    _story_layout(
        fig, f"If {share:.0%} of new data centers step down, {last} ordinary-weather risk falls "
             f"from {none['lole_ordinary']:.2f} to {flex['lole_ordinary']:.2f}",
        f"Expected loss-of-load events a year (LOLE), mid case. A Uri-like storm alone adds "
        f"{b['lole_rare'].min():.2f}-{b['lole_rare'].max():.2f}. Source: model",
        barmode="overlay", bargap=0.35)
    fig.update_layout(showlegend=True, margin={"r": 90},
                      legend={"orientation": "h", "y": -0.16, "font": {"size": 12}})
    fig.update_yaxes(title="Expected events a year", gridcolor=GRID, showgrid=True)
    return fig


def story_flex_gap(share_df: pd.DataFrame | None = None) -> go.Figure:
    """Firm capacity still missing by year, for each share of load that can step down."""
    from gridkeepup import adequacy
    b = _flex_share(share_df)
    f = adequacy.FlexAssumptions.from_config()
    shares = sorted(b["flexible_share"].unique())
    ramp = ["#dbeafe", "#bfdbfe", "#93c5fd", "#3b82f6", "#1e3a8a"]
    fig = go.Figure()
    k = 0
    for sh in shares:
        d = b[b["flexible_share"] == sh].sort_values("year")
        if sh == 0:
            label, color = "No flexibility", "#9ca3af"
        else:
            label, color = f.label(sh), ramp[min(k, len(ramp) - 1)]
            k += 1
        fig.add_trace(go.Bar(x=d["year"].astype(str), y=d["headroom_gw"], name=label,
                             marker_color=color,
                             hovertemplate=f"{label}, %{{x}}: %{{y:+.1f}} GW<extra></extra>"))
    fig.add_hline(y=0, line={"color": "#111827", "width": 1})
    last = b[b["year"] == b["year"].max()]
    none = last[last["flexible_share"] == 0].iloc[0]
    low = last[last["flexible_share"] > 0].sort_values("flexible_share").iloc[0]
    head = last[last["flexible_share"].round(6) == round(f.headline_share, 6)].iloc[0]
    def gap(h: float) -> str:
        return f"{-h:.1f} GW short" if h < 0 else f"{h:.1f} GW spare"

    _story_layout(
        fig, f"{int(none['year'])}: {gap(none['headroom_gw'])} with no flexibility, "
             f"{gap(low['headroom_gw'])} at {low['flexible_share']:.0%}, "
             f"{gap(head['headroom_gw'])} at {head['flexible_share']:.0%}",
        "Firm capacity missing (-) or to spare (+) against Texas's 0.1 LOLE standard, mid case, "
        "by share of new data center load that can step down. Source: model",
        barmode="group", bargap=0.2)
    fig.update_layout(showlegend=True,
                      legend={"orientation": "h", "y": -0.16, "font": {"size": 12}})
    fig.update_yaxes(title="GW (negative = short)", gridcolor=GRID, showgrid=True,
                     zeroline=False)
    return fig


def explore_lole(grid: pd.DataFrame, demand: str, supply: str, share: float) -> go.Figure:
    """Expected loss-of-load events by year for a chosen scenario vs the mid case."""
    from gridkeepup import adequacy
    std = adequacy.AdequacyAssumptions.from_config().standard

    def pick(ds: str, ss: str, sh: float) -> pd.DataFrame:
        return grid[(grid["demand"] == ds) & (grid["supply"] == ss)
                    & (grid["flexible_share"].round(6) == round(sh, 6))].sort_values("year")

    base, mine = pick("mid", "mid", 0.0), pick(demand, supply, share)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=base["year"], y=base["lole"], name="Mid case, no flexibility",
                             mode="lines+markers", line={"color": "#9ca3af", "width": 2,
                                                          "dash": "dot"},
                             hovertemplate="Mid case %{x}: %{y:.2f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=mine["year"], y=mine["lole"], name="Your scenario",
                             mode="lines+markers", line={"color": ACCENT, "width": 3},
                             marker={"size": 9},
                             hovertemplate="Your scenario %{x}: %{y:.2f}<extra></extra>"))
    fig.add_hline(y=std, line={"color": SHORT, "dash": "dash", "width": 1.5})
    fig.add_annotation(x=1.0, xref="paper", y=std, xanchor="left", showarrow=False,
                       text=f" Standard<br> {std}", font={"color": SHORT, "size": 12})
    top = float(max(mine["lole"].max(), base["lole"].max()))
    if top > 3:
        fig.update_yaxes(type="log", tickvals=[0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20],
                         ticktext=["0.05", "0.1", "0.2", "0.5", "1", "2", "5", "10", "20"])
    else:
        fig.update_yaxes(rangemode="tozero")
    last = mine.iloc[-1]
    _story_layout(fig, f"Your scenario: {last['lole']:.2f} expected loss-of-load events in "
                       f"{int(last['year'])} (standard {std})",
                  "Expected loss-of-load events a year, with a Uri-like storm at 2% a year. "
                  "Source: model (precomputed)")
    fig.update_layout(showlegend=True, margin={"r": 90},
                      legend={"orientation": "h", "y": -0.16, "font": {"size": 12}})
    fig.update_yaxes(title="Expected events a year", gridcolor=GRID, showgrid=True)
    fig.update_xaxes(dtick=1)
    return fig


STORY_CHARTS = {
    "story_1_demand_funnel": story_demand_funnel,
    "story_2_supply_bridge": story_supply_bridge,
    "story_3_stressed_day": story_stressed_day,
    "story_4_evening_ramp": story_evening_ramp,
    "story_5_risk_calendar": story_risk_calendar,
    "story_6_gap": story_gap,
    "story_7_flex_risk": story_flex_risk,
    "story_8_flex_gap": story_flex_gap,
}
