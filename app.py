"""Who Is Really Driving Mexico's Electric Shift? Streamlit dashboard on INEGI RAIAVL data.

Run: .venv/bin/streamlit run app.py   (after .venv/bin/python clean.py)
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).parent / "data/clean"
NAVY, RED, GREY, LIGHT = "#0B2545", "#C8102E", "#8D99AE", "#D9DEE5"
ORIGIN_COLORS = {"China": RED, "Japan": NAVY, "United States": "#5C7AEA",
                 "Korea": "#13A89E", "Europe": GREY, "Other": LIGHT}
TECH_COLORS = {"HEV (hybrid)": GREY, "PHEV (plug-in hybrid)": "#5C7AEA",
               "BEV (battery electric)": NAVY}

# Events that explain the data. Shaded spans are (start, end), lines are single months.
SPANS = [("2020-03-01", "2020-06-01", "Pandemic"),
         ("2021-03-01", "2022-12-01", "Chip shortage")]
LINES = [("2026-01-01", "Tariff up to 50% on non-FTA imports")]
REGISTRY = [("2020-10-01", "MG joins"), ("2022-07-01", "Chirey joins"),
            ("2024-01-01", "Geely, GAC join"), ("2025-03-01", "Chirey, Omoda stop")]

st.set_page_config(page_title="Mexico's Electric Shift", page_icon="🚗", layout="wide")


@st.cache_data
def load():
    return (pd.read_parquet(DATA / "sales.parquet"), pd.read_parquet(DATA / "ev.parquet"),
            pd.read_parquet(DATA / "coverage.parquet"))


sales, ev, cov = load()
LAST = sales["date"].max()
LAST_M = LAST.month


def style(fig, height=380, legend=True):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=40, b=10),
                      plot_bgcolor="white", hovermode="x unified", showlegend=legend,
                      legend=dict(orientation="h", y=-0.15, title=None),
                      font=dict(family="Helvetica, Arial", size=12, color="#333"))
    fig.update_xaxes(showgrid=False, title=None)
    fig.update_yaxes(gridcolor=LIGHT, title=None, zeroline=False)
    return fig


def add_events(fig, start, end, registry=False):
    """Shade and label the events that sit inside the selected window."""
    for a, b, label in SPANS:
        if pd.Timestamp(b) >= start and pd.Timestamp(a) <= end:
            fig.add_vrect(x0=max(pd.Timestamp(a), start), x1=min(pd.Timestamp(b), end),
                          fillcolor=GREY, opacity=0.15, line_width=0,
                          annotation_text=label, annotation_position="top left",
                          annotation_font_size=10)
    events = LINES + (REGISTRY if registry else [])
    for i, (x, label) in enumerate(events):
        if start <= pd.Timestamp(x) <= end:
            fig.add_vline(x=pd.Timestamp(x).timestamp() * 1000, line_dash="dot",
                          line_color=RED if x in dict(LINES) else GREY, line_width=1)
            fig.add_annotation(x=x, y=1 - 0.07 * (i % 3), yref="paper", text=label,
                               showarrow=False, xanchor="left", font_size=10,
                               bgcolor="rgba(255,255,255,0.8)")
    pad = pd.Timedelta(days=20)  # annotations otherwise stretch the axis past the data
    return fig.update_xaxes(range=[start - pad, end + pad])


def rolling_share(df, col, window_start):
    """12-month rolling share of each value of `col`, computed before the window is cut."""
    m = df.pivot_table(index="date", columns=col, values="units", aggfunc="sum").fillna(0)
    r = m.rolling(12).sum()
    r = r.div(r.sum(axis=1), axis=0).dropna()
    return r[r.index >= window_start]


def ytd(df, year):
    return df[(df["date"].dt.year == year) & (df["date"].dt.month <= LAST_M)]["units"].sum()


# ---------------------------------------------------------------- sidebar filters
st.sidebar.header("Filters")
st.sidebar.caption("They apply to the Explore the data tab. The story tab uses all the data.")
years = st.sidebar.slider("Time window", 2005, LAST.year, (2016, LAST.year))
start, end = pd.Timestamp(f"{years[0]}-01-01"), min(pd.Timestamp(f"{years[1]}-12-01"), LAST)
segments = st.sidebar.multiselect("Segment", sorted(sales["segment"].unique()),
                                  help="Applies to every sales chart.")
origins = st.sidebar.multiselect("Brand origin", list(ORIGIN_COLORS),
                                 help="Applies to market size and the brand ranking.")
states = st.sidebar.multiselect("State (electrified section)", sorted(ev["state"].unique()))
techs = st.sidebar.multiselect("Technology (electrified section)", list(TECH_COLORS),
                               default=list(TECH_COLORS)) or list(TECH_COLORS)
panel = st.sidebar.toggle("Constant panel only", help=(
    "Keep only brands that reported every month of the window, so changes in who "
    "reports to INEGI cannot move the totals."))
st.sidebar.caption(f"Data: INEGI RAIAVL, revised figures through {LAST:%B %Y} "
                   "(release of November 9, 2026).")

s = sales if not segments else sales[sales["segment"].isin(segments)]
if panel:
    n_months = len(pd.date_range(start, end, freq="MS"))
    in_window = sales[(sales["date"] >= start) & (sales["date"] <= end) & (sales["units"] > 0)]
    keep = in_window.groupby("brand")["date"].nunique().loc[lambda x: x == n_months].index
    s = s[s["brand"].isin(keep)]
s_win = s[(s["date"] >= start) & (s["date"] <= end)]
e = ev[ev["tech"].isin(techs)]
if states:
    e = e[e["state"].isin(states)]



def story_tab():
    """Guided story: one message per step, fixed data (the sidebar filters do not apply)."""
    y, py = LAST.year, LAST.year - 1
    jo = sales[sales["date"].dt.month <= LAST_M]  # January to the last month, every year
    jo = jo[jo["date"].dt.year >= 2016]
    yr = jo["date"].dt.year
    total = jo.groupby(yr)["units"].sum()
    cn_brand = jo[jo["brand_origin"] == "China"].groupby(yr)["units"].sum().reindex(total.index, fill_value=0) / total * 100
    cn_built = jo[jo["built_in"] == "China"].groupby(yr)["units"].sum().reindex(total.index, fill_value=0) / total * 100
    evj = ev[(ev["date"].dt.month <= LAST_M)]
    tech = evj.groupby([evj["date"].dt.year, "tech"])["units"].sum().unstack()
    elec_share = tech.sum(axis=1) / total * 100
    gm = jo[(jo["built_in"] == "China") & (jo["brand"] == "General Motors") & (yr == y)]["units"].sum()
    st26 = ev[ev["date"].dt.year == y].groupby("state")["units"].sum()
    st26 = st26.drop("Not specified", errors="ignore") / st26.sum() * 100
    top3 = st26.nlargest(3)
    m = f"January to {LAST:%B}"

    st.info(
        f"**The short answer.** Mexico is a good market to enter in 2027. Buyers are open to "
        f"new brands, they are moving to plug-in hybrids, and almost half of that demand sits in "
        f"three states. The catch is that a lot of what sells here is shipped from China, and "
        f"the January 2026 tariff makes that route more expensive. The six steps below show "
        f"why, one finding at a time.")

    def step(n, title, fig, so_what, note=None):
        st.subheader(f"{n}. {title}")
        c1, c2 = st.columns([3, 2], vertical_alignment="center")
        c1.plotly_chart(style(fig, 330, legend=fig.layout.showlegend is not False),
                        use_container_width=True)
        c2.markdown(f"**What this means for the client**\n\n{so_what}")
        if note:
            c2.caption(note)
        st.divider()

    # 1. Market size
    colors = [GREY if yy in (2020, 2021, 2022) else (NAVY if yy == y else LIGHT) for yy in total.index]
    fig = go.Figure(go.Bar(x=total.index, y=total.values, marker_color=colors,
                           text=[f"{v / 1e6:.2f}M" for v in total.values], textposition="outside",
                           hovertemplate="%{x}: %{y:,.0f}<extra></extra>"))
    fig.add_annotation(x=2021, y=total.max() * 1.12, text="Pandemic and chip shortage",
                       showarrow=False, font_size=11)
    fig.update_layout(showlegend=False)
    fig.update_yaxes(range=[0, total.max() * 1.2], showticklabels=False)
    step(1, "The market is back, and bigger than before", fig,
         f"From {m} {y}, Mexicans bought **{total[y]:,.0f}** new light vehicles, "
         f"{total[y] / total[py] - 1:+.1%} against {py} and above the same months of 2016. "
         f"A new brand arrives in a market that is growing, not one that is shrinking.",
         f"Each bar covers {m} of that year, so years compare like with like.")

    # 2. Chinese brands
    fig = go.Figure(go.Bar(x=cn_brand.index, y=cn_brand.values, marker_color=RED,
                           text=[f"{v:.1f}%" if v >= 0.5 else "" for v in cn_brand.values],
                           textposition="outside", hovertemplate="%{x}: %{y:.1f}%<extra></extra>"))
    fig.update_layout(showlegend=False)
    fig.update_yaxes(range=[0, cn_brand.max() * 1.25], ticksuffix="%")
    step(2, "Buyers switch to brands they did not know five years ago", fig,
         f"Chinese brands went from **zero in 2016 to {cn_brand[y]:.1f}%** of sales. MG, Geely, "
         f"JAC and others won that share in a few years. Mexican buyers are not loyal to the "
         f"old names, so a new entrant can win customers quickly.",
         "Share of sales by Chinese-headquartered brands.")

    # 3. Built in China
    fig = go.Figure()
    fig.add_scatter(x=cn_built.index, y=cn_built.values, name="Built in China (any brand)",
                    line=dict(color=NAVY, width=4), mode="lines+markers")
    fig.add_scatter(x=cn_brand.index, y=cn_brand.values, name="Sold by a Chinese brand",
                    line=dict(color=RED, width=4), mode="lines+markers")
    fig.add_annotation(x=y, y=cn_built[y], text=f"{cn_built[y]:.0f}% after the tariff",
                       ax=-60, ay=-30, font_size=11)
    fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    step(3, "The bigger shift is where cars are built: one in four comes from China", fig,
         f"**{cn_built[y]:.1f}%** of the cars sold in {y} were built in China, twice the share "
         f"of Chinese brands. General Motors alone sold **{gm:,.0f}** China-built cars. The "
         f"January 2026 tariff did not stop it, the share went up from {cn_built[py]:.1f}%. "
         f"Importing from China works today, but it now costs more for everyone.")

    # 4. Electrified
    fig = go.Figure()
    for t in ["HEV (hybrid)", "PHEV (plug-in hybrid)", "BEV (battery electric)"]:
        fig.add_bar(x=tech.index, y=tech[t], name=t, marker_color=TECH_COLORS[t],
                    hovertemplate="%{x}: %{y:,.0f}<extra>" + t + "</extra>")
    fig.update_layout(barmode="stack")
    phev = tech["PHEV (plug-in hybrid)"]
    step(4, "Electrification is taking off, and plug-in hybrids lead the growth", fig,
         f"Electrified cars went from {elec_share[2016]:.1f}% of sales in 2016 to "
         f"**{elec_share[y]:.1f}%** in {y}. Plug-in hybrids grew **{phev[y] / phev[py] - 1:+.0%}** "
         f"in one year. They do not need public chargers, which are still scarce, so they are "
         f"the easiest way in for a brand that sells electrified cars.",
         f"Units sold from {m} of each year.")

    # 5. States
    bars = pd.concat([top3, pd.Series({"Rest of Mexico (29 states)": 100 - top3.sum()})])
    fig = go.Figure(go.Bar(x=bars.values, y=bars.index, orientation="h",
                           marker_color=[NAVY] * 3 + [LIGHT],
                           text=[f"{v:.0f}%" for v in bars.values], textposition="outside"))
    fig.update_layout(showlegend=False)
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(range=[0, bars.max() * 1.2], showticklabels=False)
    step(5, "Almost half of that demand sits in three states", fig,
         f"{', '.join(top3.index[:2])} and {top3.index[2]} buy **{top3.sum():.0f}%** of all "
         f"electrified cars. A launch there reaches almost half the buyers with a small dealer network "
         f"and lets chargers follow the customers.",
         f"Share of hybrid and electric cars sold in {y}.")

    # 6. Caveat
    st.subheader("6. One warning: the real numbers are bigger")
    st.warning(
        "BYD, one of the largest electric car sellers in Mexico, does not report to INEGI, "
        "and Chirey and Omoda stopped reporting in March 2025. Every Chinese-brand and "
        "electrified number above is a floor, not a ceiling. The competition the client will "
        "face is stronger than the registry shows.", icon="⚠️")
    st.divider()

    st.subheader("What we recommend")
    r1, r2, r3 = st.columns(3)
    r1.markdown("**What to sell**\n\nLead with plug-in hybrid SUVs and compacts. Add "
                "battery electric models once the brand is known.")
    r2.markdown(f"**Where to start**\n\nOpen in {', '.join(top3.index[:2])} and "
                f"{top3.index[2]} first. Expand as chargers spread.")
    r3.markdown("**How to supply it**\n\nImporting from China still works, but study local "
                "assembly or a country with a trade agreement before year two.")
    st.caption("Want the details behind each step? Open the Explore the data tab, where "
               "every chart can be filtered.")


# ---------------------------------------------------------------- header
st.title("Who Is Really Driving Mexico's Electric Shift?")
st.markdown("##### Chinese brands, China-built imports and electrified cars are rewriting "
            "the Mexican car market. Where should a new brand enter?")
story, explore = st.tabs(["The story (start here)", "Explore the data"])
with story:
    story_tab()

with explore:
    with st.expander("Role, stakeholders and the questions behind this dashboard", expanded=True):
        c1, c2 = st.columns(2)
        c1.markdown(
            "**My role:** strategy consultant hired by the Mexico market-entry team of a "
            "European or Chinese automaker that sells hybrids and electric cars.\n\n"
            "**The decision:** whether to enter Mexico in 2027, with which technology and "
            "segments, through which states first, and whether to import or build locally "
            "now that the January 2026 tariff makes imports from China more expensive.")
        c2.markdown(
            "**Questions guiding the analysis**\n"
            "1. Has the market recovered from the pandemic and the chip shortage?\n"
            "2. How fast are Chinese brands taking share, and in which segments?\n"
            "3. Where are the cars Mexicans buy actually built?\n"
            "4. How fast is electrification growing, with which technology, and where?\n"
            "5. What does the registry not show, and how much does that change the answer?")
        st.caption("Tables used: Ventas al público (brand, model, segment, country of origin, "
                   "2005 to 2026) crossed with Híbridos y eléctricos (technology by state, "
                   "2016 to 2026). Production and exports are left out on purpose: the "
                   "stakeholder is deciding where to sell, not where to export from.")

    # ---------------------------------------------------------------- KPIs
    y, py = LAST.year, LAST.year - 1
    k = st.columns(4)
    tot, ptot = ytd(sales, y), ytd(sales, py)
    k[0].metric(f"Sales Jan to {LAST:%b} {y}", f"{tot:,.0f}", f"{tot / ptot - 1:+.1%} vs {py}")
    cn, pcn = (ytd(sales[sales["brand_origin"] == "China"], yy) / ytd(sales, yy) for yy in (y, py))
    k[1].metric("Chinese brands' share", f"{cn:.1%}", f"{(cn - pcn) * 100:+.1f} pts")
    mc, pmc = (ytd(sales[sales["built_in"] == "China"], yy) / ytd(sales, yy) for yy in (y, py))
    k[2].metric("Share built in China", f"{mc:.1%}", f"{(mc - pmc) * 100:+.1f} pts")
    el, pel = (ytd(ev, yy) / ytd(sales, yy) for yy in (y, py))
    k[3].metric("Electrified share of sales", f"{el:.1%}", f"{(el - pel) * 100:+.1f} pts")
    st.caption("Year to date against the same months of the previous year, so seasonality "
               "does not distort the comparison. Electrified = HEV + PHEV + BEV.")
    st.warning("**Coverage:** BYD, one of the largest electric car sellers in Mexico, does "
               "not report to INEGI. Every Chinese-brand and electrified figure here is a "
               "lower bound.", icon="⚠️")

    # ---------------------------------------------------------------- 1. market size
    st.header("1. The market is bigger than before the pandemic")
    m = s.copy()
    if origins:
        m = m[m["brand_origin"].isin(origins)]
    monthly = m.groupby("date")["units"].sum()
    roll = monthly.rolling(12).sum() / 12
    fig = go.Figure()
    w = monthly[monthly.index >= start]
    fig.add_bar(x=w.index, y=w.values, name="Monthly units", marker_color=LIGHT)
    fig.add_scatter(x=w.index, y=roll[roll.index >= start], name="12-month average",
                    line=dict(color=NAVY, width=3))
    st.plotly_chart(add_events(style(fig), start, end, registry=True), use_container_width=True)

    yoy = monthly.pct_change(12)
    st.markdown(
        f"Sales fell 28% in 2020 and stayed low while the chip shortage "
        f"limited supply. By {LAST:%B %Y} the 12-month average is **{roll.iloc[-1]:,.0f} "
        f"units a month**, and {LAST:%B} was **{yoy.iloc[-1]:+.1%}** against the same month "
        f"of {py}. **Why it matters:** a new entrant arrives in a growing market, not a "
        f"shrinking one, so it can win volume without only taking it from incumbents.")
    if panel:
        st.info(f"Constant panel: {s['brand'].nunique()} brands that reported every month "
                "of the window.")

    # ---------------------------------------------------------------- 2. brand origin
    st.header("2. Chinese brands went from zero to one car in eight")
    share = rolling_share(s, "brand_origin", start)
    fig = px.area(share * 100, color_discrete_map=ORIGIN_COLORS,
                  category_orders={"brand_origin": list(ORIGIN_COLORS)})
    fig.update_traces(line_width=0.5, hovertemplate="%{y:.1f}%")
    fig.update_yaxes(ticksuffix="%", range=[0, 100])
    st.plotly_chart(add_events(style(fig, 420), start, end, registry=True),
                    use_container_width=True)
    st.markdown(
        "Share of sales by where the brand is headquartered, 12-month rolling total. "
        "Japanese brands still lead. Between 2019 and 2026 Chinese brands gained about 11 "
        "points, and European brands lost the most (about 5 points), ahead of American and "
        "Japanese brands (about 3 each). **Why it matters:** a European entrant would be "
        "fighting the trend, and a Chinese one would be riding it. Buyers have already "
        "shown they will switch to a brand they did not know five years ago.")
    st.warning("**Breaks in the series:** MG joined the registry in October 2020, Chirey "
               "and Omoda reported from 2022 to March 2025 and then stopped, GAC reports data "
               "back to January 2024, and MOTORNATION stopped in June 2026 and leaves in "
               "November 2026. Part of each jump or drop is a change in who reports, not in "
               "what people bought. Use the constant panel toggle to remove it.", icon="⚠️")

    c1, c2 = st.columns([3, 2])
    seg = s[(s["date"].dt.month <= LAST_M) & (s["date"].dt.year >= max(start.year, 2019))]
    seg = seg[seg["segment"] != "Not specified"]
    heat = (seg.assign(cn=seg["units"].where(seg["brand_origin"] == "China", 0))
            .groupby(["segment", seg["date"].dt.year])[["cn", "units"]].sum())
    heat = (heat["cn"] / heat["units"] * 100).unstack()
    fig = px.imshow(heat.round(1), text_auto=True, aspect="auto",
                    color_continuous_scale=["white", RED], labels=dict(color="% share"))
    fig.update_layout(coloraxis_showscale=False)
    c1.subheader("Chinese brands' share by segment")
    c1.plotly_chart(style(fig, 330, legend=False), use_container_width=True)
    c1.caption(f"January to {LAST:%B} of each year, to compare like with like.")

    top = s_win.copy()
    if origins:
        top = top[top["brand_origin"].isin(origins)]
    top = top[top["date"].dt.year == end.year].groupby(["brand", "brand_origin"])["units"].sum()
    top = top.nlargest(15).reset_index().sort_values("units")
    fig = px.bar(top, x="units", y="brand", color="brand_origin", orientation="h",
                 color_discrete_map=ORIGIN_COLORS)
    fig.update_yaxes(categoryorder="total ascending")
    c2.subheader(f"Top 15 brands, {end.year}")
    c2.plotly_chart(style(fig, 330, legend=False), use_container_width=True)
    c2.caption("Red bars are Chinese brands.")

    # ---------------------------------------------------------------- 3. built in
    st.header("3. One car in four sold in Mexico is now built in China")
    china = {col: rolling_share(s, col, start).reindex(columns=["China"], fill_value=0)["China"]
             for col in ("built_in", "brand_origin")}  # the constant panel has no Chinese brand
    both = pd.DataFrame({"Built in China (any brand)": china["built_in"],
                         "Sold by a Chinese brand": china["brand_origin"]}).fillna(0) * 100
    fig = px.line(both, color_discrete_sequence=[NAVY, RED])
    fig.update_traces(line_width=3, hovertemplate="%{y:.1f}%")
    fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    c1, c2 = st.columns([3, 2])
    c1.plotly_chart(add_events(style(fig), start, end), use_container_width=True)

    made = s[(s["built_in"] == "China") & (s["date"].dt.year == end.year)]
    made = made.groupby(["brand", "brand_origin"])["units"].sum().nlargest(10).reset_index()
    fig = px.bar(made.sort_values("units"), x="units", y="brand", orientation="h",
                 color="brand_origin", color_discrete_map=ORIGIN_COLORS)
    fig.update_yaxes(categoryorder="total ascending")
    c2.plotly_chart(style(fig, legend=False), use_container_width=True)
    c2.caption(f"Who sells the China-built cars, {end.year}.")
    gm = ytd(sales[(sales["built_in"] == "China") & (sales["brand"] == "General Motors")], y)
    st.markdown(
        f"The gap between the two lines is the surprise: **General Motors alone sold "
        f"{gm:,.0f} China-built cars** from January to {LAST:%B} {y}, more than any Chinese "
        f"brand. And the January 2026 tariff did not stop the trend. The China-built "
        f"share went **up**, from {pmc:.1%} to {mc:.1%}. **Why it matters:** "
        f"the tariff has not closed the import route yet, but it raises the cost for every "
        f"importer. A brand that plans to stay should price in local assembly or a supplier "
        f"in a country with a trade agreement.")

    # ---------------------------------------------------------------- 4. electrified
    st.header("4. Electrified sales are growing fast, led by hybrids")
    em = e.groupby(["date", "tech"])["units"].sum().unstack().fillna(0)
    em_roll = (em.rolling(12).sum() / 12)
    em_roll = em_roll[em_roll.index >= max(start, pd.Timestamp("2016-12-01"))]
    fig = px.area(em_roll, color_discrete_map=TECH_COLORS)
    fig.update_traces(line_width=0.5, hovertemplate="%{y:,.0f}")
    c1, c2 = st.columns([3, 2])
    c1.plotly_chart(add_events(style(fig, 400), start, end), use_container_width=True)
    c1.caption("Units a month, 12-month average. The series starts in 2016, when INEGI "
               "began publishing this table.")

    sy = st.select_slider("Year for the state ranking", options=list(range(2016, LAST.year + 1)),
                          value=LAST.year)
    # The ranking ignores the state filter (a single state would always be 100%) and
    # highlights the selected states instead
    et = ev[(ev["tech"].isin(techs)) & (ev["date"].dt.year == sy)]
    by_state = et[et["state"] != "Not specified"].groupby("state")["units"].sum()
    by_state = (by_state / et["units"].sum() * 100).nlargest(10).sort_values()
    colors = [RED if st_ in states else NAVY for st_ in by_state.index]
    fig = px.bar(by_state, orientation="h")
    fig.update_traces(marker_color=colors)
    fig.update_traces(hovertemplate="%{x:.1f}%")
    fig.update_xaxes(ticksuffix="%")
    c2.subheader(f"Top 10 states, share of electrified sales, {sy}")
    c2.plotly_chart(style(fig, 340, legend=False), use_container_width=True)

    ev_y = ev[(ev["date"].dt.year.isin([y, py])) & (ev["date"].dt.month <= LAST_M)]
    g = ev_y.groupby([ev_y["date"].dt.year, "tech"])["units"].sum().unstack(0)
    g = (g[y] / g[py] - 1)
    bev_cdmx = (ev[(ev["date"].dt.year == y) & (ev["tech"].str.startswith("BEV"))]
                .groupby("state")["units"].sum())
    st.markdown(
        f"From January to {LAST:%B} {y}, plug-in hybrids grew **{g['PHEV (plug-in hybrid)']:+.0%}**, "
        f"battery electric cars **{g['BEV (battery electric)']:+.0%}** and regular hybrids "
        f"**{g['HEV (hybrid)']:+.0%}** against {py}. Demand is concentrated: Mexico City "
        f"buys **{bev_cdmx['Mexico City'] / bev_cdmx.sum():.0%}** of all battery electric "
        f"cars. **Why it matters:** Mexican buyers are moving to electrification through "
        f"plug-in hybrids, which do not depend on public chargers. A launch led by PHEVs in "
        f"Mexico City, the State of Mexico and Nuevo León reaches the core of the demand.")
    st.warning("**Coverage:** this table reports technology by state but not by brand, so "
               "it cannot say which companies sell these cars. BYD is missing here too.",
               icon="⚠️")

    # ---------------------------------------------------------------- 5. coverage
    st.header("5. Who reports to the registry")
    c = cov.copy()
    c["status"] = c["still_reporting"].map({True: "Reporting", False: "Stopped"})
    recent = c[(c["first_month"] >= "2017-01-01") | (~c["still_reporting"] & (c["last_month"] >= "2019-01-01"))]
    fig = px.timeline(recent, x_start="first_month", x_end="last_month", y="brand",
                      color="brand_origin", color_discrete_map=ORIGIN_COLORS)
    fig.update_yaxes(autorange="reversed")
    st.plotly_chart(style(fig, 450, legend=False), use_container_width=True)
    st.caption("Months each brand appears in the sales table, for brands that entered or "
               "left after 2017. Red is a Chinese brand. BYD never appears.")

    # ---------------------------------------------------------------- 6. so what
    st.header("Recommendations")
    st.markdown(
        "1. **Enter now, the market is growing.** January to October sales are above the "
        "same months of 2016, the previous peak, and Chinese "
        "brands have shown that Mexican buyers switch brands quickly.\n"
        "2. **Lead with plug-in hybrids, then add battery electric cars.** PHEVs are the "
        "fastest-growing technology and fit a country where charging is still thin "
        "outside the big cities.\n"
        "3. **Launch in Mexico City, the State of Mexico and Nuevo León.** They concentrate "
        "most electrified demand, so dealers and chargers can follow the buyers.\n"
        "4. **Compete in SUVs and compacts.** These are the segments where Chinese brands "
        "already hold the most share, which shows buyers accept new brands there.\n"
        "5. **Plan for the tariff.** Imports from China still grow, but the 2026 tariff "
        "makes a supply route from a country with a trade agreement or local assembly "
        "worth studying before the second year.")

    st.header("What the registry cannot see")
    st.markdown(
        "- **Brands that do not report**, above all BYD. Chinese-brand and electrified "
        "shares are therefore understated, and totals move when brands join or leave.\n"
        "- **Prices and incentives.** The data counts units, not what buyers paid, so it "
        "cannot show how much of the Chinese brands' growth comes from lower prices.\n"
        "- **Technology by brand.** Sales by brand and electrified sales by state come from "
        "different tables, so they cannot be crossed at brand level.\n"
        "- **Plant-level output.** Production is reported by brand, not by plant or state.\n"
        "- **Revisions.** Figures are revised for three years and become final each "
        f"February. This version uses revised figures through {LAST:%B %Y}.")
    st.caption("Source: INEGI, Registro Administrativo de la Industria Automotriz de "
               "Vehículos Ligeros (RAIAVL). Built with Streamlit and Plotly.")
