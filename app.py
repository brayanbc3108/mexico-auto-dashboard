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

# Events that explain the data, placed on yearly charts: (year, label)
MARKET_EVENTS = [(2020, "Pandemic"), (2022, "Chip shortage"), (2026, "Tariff on non-FTA imports")]
REGISTRY_EVENTS = [(2020, "MG joins"), (2022, "Chirey joins"), (2024, "Geely, GAC join"),
                   (2025, "Chirey, Omoda stop")]

st.set_page_config(page_title="Mexico's Electric Shift", page_icon="🚗", layout="wide")


@st.cache_data
def load():
    return (pd.read_parquet(DATA / "sales.parquet"), pd.read_parquet(DATA / "ev.parquet"),
            pd.read_parquet(DATA / "coverage.parquet"))


sales, ev, cov = load()
LAST = sales["date"].max()
LAST_M = LAST.month
M = f"January to {LAST:%B}"


def style(fig, height=340, legend=True):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=40, b=10),
                      plot_bgcolor="white", showlegend=legend,
                      legend=dict(orientation="h", y=-0.15, title=None),
                      font=dict(family="Helvetica, Arial", size=12, color="#333"))
    fig.update_xaxes(showgrid=False, title=None)
    fig.update_yaxes(gridcolor=LIGHT, title=None, zeroline=False)
    return fig


def mark(fig, events, years, color=GREY):
    """Label the events that fall inside the selected years, staggered so they do not overlap."""
    for i, (yy, label) in enumerate(events):
        if yy in years:
            fig.add_vline(x=yy, line_dash="dot", line_color=color, line_width=1)
            fig.add_annotation(x=yy, y=1.08 - 0.08 * (i % 2), yref="paper", text=label,
                               showarrow=False, font_size=10, bgcolor="rgba(255,255,255,0.85)")
    return fig


def share(part, whole):
    return part.reindex(whole.index, fill_value=0) / whole * 100


# ---------------------------------------------------------------- sidebar filters
st.sidebar.header("Filters")
st.sidebar.caption("Every chart follows these filters. The step titles describe the full "
                   "market, the numbers in the text follow your selection.")
y0, y1 = st.sidebar.slider("Years", 2005, LAST.year, (2016, LAST.year))
y0 = min(y0, y1 - 1)  # every comparison needs at least two years
segments = st.sidebar.multiselect("Segment", sorted(sales["segment"].unique()),
                                  help="Steps 1 to 3: sales.")
techs = st.sidebar.multiselect("Technology", list(TECH_COLORS), default=list(TECH_COLORS),
                               help="Steps 4 and 5: electrified sales.") or list(TECH_COLORS)
states = st.sidebar.multiselect("State", sorted(ev["state"].unique()),
                                help="Step 4 shows only these states, step 5 highlights them.")
panel = st.sidebar.toggle("Only brands that reported every month", help=(
    "Brands join and leave INEGI's registry (MG joined in 2020, Chirey and Omoda left in "
    "2025, BYD never reports), which moves totals even when buyers did not change. This "
    "keeps only brands that reported every month of the selected years. If a trend holds, "
    "it is real. If it disappears, it came from brands entering or leaving."))
st.sidebar.caption(f"Data: INEGI RAIAVL, revised figures through {LAST:%B %Y} "
                   "(release of November 9, 2026).")

years = range(y0, y1 + 1)
s = sales if not segments else sales[sales["segment"].isin(segments)]
if panel:
    win = sales[(sales["date"].dt.year.between(y0, y1)) & (sales["date"] <= LAST) & (sales["units"] > 0)]
    n = win["date"].nunique()
    keep = win.groupby("brand")["date"].nunique().loc[lambda x: x == n].index
    s = s[s["brand"].isin(keep)]
e = ev[ev["tech"].isin(techs)]
e_states = e[e["state"].isin(states)] if states else e

# Same months of every year (January to the last published month) so years compare fairly
jo = s[(s["date"].dt.month <= LAST_M) & s["date"].dt.year.between(y0, y1)]
yr = jo["date"].dt.year
total = jo.groupby(yr)["units"].sum().reindex(years, fill_value=0)
cn_brand = share(jo[jo["brand_origin"] == "China"].groupby(yr)["units"].sum(), total)
cn_built = share(jo[jo["built_in"] == "China"].groupby(yr)["units"].sum(), total)
evj = e_states[(e_states["date"].dt.month <= LAST_M) & e_states["date"].dt.year.between(y0, y1)]
tech = evj.groupby([evj["date"].dt.year, "tech"])["units"].sum().unstack().reindex(columns=techs)
all_sales = sales[sales["date"].dt.month <= LAST_M].groupby(sales["date"].dt.year)["units"].sum()
elec_share = tech.sum(axis=1) / all_sales.reindex(tech.index) * 100
py = y1 - 1

# ---------------------------------------------------------------- header
st.title("Who Is Really Driving Mexico's Electric Shift?")
st.markdown("##### Chinese brands, China-built imports and electrified cars are rewriting "
            "the Mexican car market. Where should a new brand enter?")

with st.expander("Role, stakeholders and the questions behind this dashboard"):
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

st.info(
    "**The short answer.** Mexico is a good market to enter in 2027. Buyers are open to "
    "new brands, they are moving to plug-in hybrids, and almost half of that demand sits in "
    "three states. The catch is that a lot of what sells here is shipped from China, and "
    "the January 2026 tariff makes that route more expensive. The six steps below show "
    "why, one finding at a time.")
st.caption("⚠️ Coverage: BYD does not report to INEGI and several Chinese brands joined or "
           "left the registry, so Chinese-brand and electrified numbers are lower bounds. "
           "Step 6 shows who reports.")
if segments or states or panel or techs != list(TECH_COLORS) or (y0, y1) != (2016, LAST.year):
    st.caption("Filters are on: charts and numbers follow your selection.")


def step(n, title, fig, so_what, note=None, extra=None):
    st.subheader(f"{n}. {title}")
    c1, c2 = st.columns([3, 2], vertical_alignment="center")
    c1.plotly_chart(fig, width="stretch")
    c2.markdown(f"**What this means for the client**\n\n{so_what}")
    if note:
        c2.caption(note)
    if extra:
        extra()
    st.divider()


# 1. Market size
colors = [NAVY if yy == y1 else (GREY if yy in (2020, 2021, 2022) else LIGHT) for yy in total.index]
fig = go.Figure(go.Bar(x=list(total.index), y=total.values, marker_color=colors,
                       text=[f"{v / 1e6:.2f}M" for v in total.values], textposition="outside",
                       hovertemplate="%{x}: %{y:,.0f}<extra></extra>"))
fig.update_yaxes(range=[0, max(total.max(), 1) * 1.25], showticklabels=False)
mark(style(fig, legend=False), MARKET_EVENTS, years)
step(1, "The market is back, and bigger than before", fig,
     f"From {M} {y1}, buyers took home **{total[y1]:,.0f}** new light vehicles, "
     f"{total[y1] / total[py] - 1:+.1%} against {py}. A new brand arrives in a market "
     f"that is growing, not one that is shrinking.",
     f"Each bar covers {M} of that year, so years compare like with like. Grey bars are "
     f"the pandemic and chip shortage years.")


# 2. Chinese brands
def segment_detail():
    with st.expander("Which segments are Chinese brands winning?"):
        d = jo[(jo["date"].dt.year == y1) & (jo["segment"] != "Not specified")]
        seg = share(d[d["brand_origin"] == "China"].groupby("segment")["units"].sum(),
                    d.groupby("segment")["units"].sum()).sort_values()
        f = go.Figure(go.Bar(x=seg.values, y=seg.index, orientation="h", marker_color=RED,
                             text=[f"{v:.1f}%" for v in seg.values], textposition="outside"))
        f.update_xaxes(range=[0, max(seg.max(), 1) * 1.25], ticksuffix="%")
        st.plotly_chart(style(f, 280, legend=False), width="stretch")
        st.caption(f"Chinese brands' share of each segment, {M} {y1}. Their share is highest "
                   f"in SUVs, compacts and minivans, where buyers already accept new names.")


fig = go.Figure(go.Bar(x=list(cn_brand.index), y=cn_brand.values, marker_color=RED,
                       text=[f"{v:.1f}%" if v >= 0.5 else "" for v in cn_brand.values],
                       textposition="outside", hovertemplate="%{x}: %{y:.1f}%<extra></extra>"))
fig.update_yaxes(range=[0, max(cn_brand.max(), 1) * 1.3], ticksuffix="%")
mark(style(fig, legend=False), REGISTRY_EVENTS, years)
step(2, "Buyers switch to brands they did not know five years ago", fig,
     f"Chinese brands went from **{cn_brand[y0]:.1f}% in {y0} to {cn_brand[y1]:.1f}%** of "
     f"sales in {y1}. MG, Geely, JAC and others won that share in a few years. Mexican "
     f"buyers are not loyal to the old names, so a new entrant can win customers quickly.",
     "Share of sales by Chinese-headquartered brands. The labels mark brands joining or "
     "leaving INEGI's registry: part of each jump is a change in who reports, not in what "
     "people bought. Turn on \"Only brands that reported every month\" to remove it.",
     segment_detail)

# 3. Built in China
fig = go.Figure()
fig.add_scatter(x=list(cn_built.index), y=cn_built.values, name="Built in China (any brand)",
                line=dict(color=NAVY, width=4), mode="lines+markers")
fig.add_scatter(x=list(cn_brand.index), y=cn_brand.values, name="Sold by a Chinese brand",
                line=dict(color=RED, width=4), mode="lines+markers")
fig.update_yaxes(ticksuffix="%", rangemode="tozero")
mark(style(fig), MARKET_EVENTS[2:], years, RED)
gm = jo[(jo["built_in"] == "China") & (jo["brand"] == "General Motors") & (yr == y1)]["units"].sum()
step(3, "The bigger shift is where cars are built: one in four comes from China", fig,
     f"**{cn_built[y1]:.1f}%** of the cars sold in {y1} were built in China, against "
     f"{cn_brand[y1]:.1f}% sold by Chinese brands. General Motors alone sold **{gm:,.0f}** "
     f"China-built cars. Between {py} and {y1} the China-built share moved from "
     f"{cn_built[py]:.1f}% to {cn_built[y1]:.1f}%, so the January 2026 tariff has not "
     f"stopped it. Importing from China works today, but it now costs more for everyone.")

# 4. Electrified
if tech.empty:  # the electrified table starts in 2016
    st.subheader("4. Electrification is taking off, and plug-in hybrids lead the growth")
    st.info("INEGI publishes electrified sales from 2016. Move the year filter to 2016 or "
            "later to see steps 4 and 5.")
    st.stop()
fig = go.Figure()
for t in techs:
    fig.add_bar(x=list(tech.index), y=tech[t], name=t, marker_color=TECH_COLORS[t],
                hovertemplate="%{x}: %{y:,.0f}<extra>" + t + "</extra>")
fig.update_layout(barmode="stack")
mark(style(fig), MARKET_EVENTS, years)
growth = (tech.loc[y1] / tech.loc[py] - 1) if py in tech.index else pd.Series(dtype=float)
lead = growth.idxmax() if len(growth) else techs[0]
where = f" in {', '.join(states)}" if states else ""
step(4, "Electrification is taking off, and plug-in hybrids lead the growth", fig,
     f"Electrified cars{where} went from {elec_share.iloc[0]:.1f}% of national sales in "
     f"{tech.index[0]} to **{elec_share.iloc[-1]:.1f}%** in {y1}. The fastest-growing "
     f"technology in {y1} is **{lead}** ({growth.get(lead, 0):+.0%}). Plug-in hybrids do "
     f"not need public chargers, which are still scarce, so they are the easiest way in "
     f"for a brand that sells electrified cars.",
     f"Units sold from {M} of each year. INEGI publishes this table from 2016.")

# 5. States
st_y = e[e["date"].dt.year == y1].groupby("state")["units"].sum()
st_y = st_y.drop("Not specified", errors="ignore") / st_y.sum() * 100
top = st_y.nlargest(8).sort_values()
top3 = st_y.nlargest(3)
fig = go.Figure(go.Bar(x=top.values, y=top.index, orientation="h",
                       marker_color=[RED if x in states else (NAVY if x in top3.index else LIGHT)
                                     for x in top.index],
                       text=[f"{v:.0f}%" for v in top.values], textposition="outside"))
fig.update_xaxes(range=[0, top.max() * 1.2], showticklabels=False)
step(5, "Almost half of that demand sits in three states", style(fig, legend=False),
     f"{', '.join(top3.index[:2])} and {top3.index[2]} buy **{top3.sum():.0f}%** of all "
     f"electrified cars in {y1}. A launch there reaches almost half the buyers with a "
     f"small dealer network and lets chargers follow the customers.",
     f"Share of the selected technologies sold in {y1}, top 8 states. States you pick in "
     f"the filter are shown in red.")

# 6. Coverage
st.subheader("6. One warning: the real numbers are bigger")
st.warning(
    "BYD, one of the largest electric car sellers in Mexico, does not report to INEGI, "
    "and Chirey and Omoda stopped reporting in March 2025. Every Chinese-brand and "
    "electrified number above is a floor, not a ceiling. The competition the client will "
    "face is stronger than the registry shows.", icon="⚠️")
c = cov[(cov["first_month"] >= "2017-01-01") | (~cov["still_reporting"] & (cov["last_month"] >= "2019-01-01"))]
fig = px.timeline(c, x_start="first_month", x_end="last_month", y="brand",
                  color="brand_origin", color_discrete_map=ORIGIN_COLORS)
fig.update_yaxes(autorange="reversed")
st.plotly_chart(style(fig, 420, legend=False), width="stretch")
st.caption("Months each brand appears in the sales table, for brands that joined or left "
           "after 2017. Red bars are Chinese brands. BYD never appears. MOTORNATION stopped "
           "in June 2026 and leaves the registry in November 2026.")
st.divider()

# ---------------------------------------------------------------- so what
st.subheader("What we recommend")
r1, r2, r3 = st.columns(3)
r1.markdown("**What to sell**\n\nLead with plug-in hybrid SUVs and compacts. Add battery "
            "electric models once the brand is known.")
r2.markdown(f"**Where to start**\n\nOpen in {', '.join(top3.index[:2])} and "
            f"{top3.index[2]} first. Expand as chargers spread.")
r3.markdown("**How to supply it**\n\nImporting from China still works, but study local "
            "assembly or a country with a trade agreement before year two.")

with st.expander("What the registry cannot see"):
    st.markdown(
        "- **Brands that do not report**, above all BYD. Chinese-brand and electrified "
        "shares are understated, and totals move when brands join or leave.\n"
        "- **Prices and incentives.** The data counts units, not what buyers paid, so it "
        "cannot show how much of the Chinese brands' growth comes from lower prices.\n"
        "- **Technology by brand.** Sales by brand and electrified sales by state come from "
        "different tables, so they cannot be crossed at brand level.\n"
        "- **Plant-level output.** Production is reported by brand, not by plant or state.\n"
        "- **Revisions.** Figures are revised for three years and become final each "
        f"February. This version uses revised figures through {LAST:%B %Y}.")
st.caption("Source: INEGI, Registro Administrativo de la Industria Automotriz de "
           "Vehículos Ligeros (RAIAVL). Built with Streamlit and Plotly.")
