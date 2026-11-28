"""CivicPulse: a plain-language dashboard for air, water, power, projects and plans in any place."""

from __future__ import annotations

import math
import os
from datetime import datetime
from typing import Any, Dict, Optional

import pandas as pd
import streamlit as st

import civic_core as core
import civic_ui as ui

try:
    import altair as alt
    HAVE_ALTAIR = True
except Exception:  # Altair ships with Streamlit, but never let charts break the page
    HAVE_ALTAIR = False

core.load_environment()

st.set_page_config(
    page_title="CivicPulse",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="collapsed" if os.getenv("GEMINI_API_KEY") else "expanded",
)

FONT = "Public Sans, system-ui, sans-serif"

# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,500;6..72,600&family=Public+Sans:wght@400;500;600&display=swap');
:root { --ink:#14303A; --muted:#5B6F78; --paper:#F5F7F8; --panel:#FFFFFF; --line:#D9E2E6; --teal:#0E7C86; --teal-soft:#E3F1F2; }
.stApp { font-family:'Public Sans', system-ui, sans-serif; color:var(--ink); }
.block-container { padding-top:4.5rem; max-width:1240px; }
h1,h2,h3,h4,h5 { font-family:'Newsreader', Georgia, serif !important; color:var(--ink); letter-spacing:-0.01em; }
[data-testid="stSidebar"] { background:#EAF0F2; border-right:1px solid var(--line); }

.masthead { margin-bottom:1.1rem; }
.masthead .name { font-family:'Newsreader', Georgia, serif; font-size:2.7rem; font-weight:600; line-height:1.05; }
.masthead .tag { color:var(--muted); font-size:1.08rem; margin-top:.4rem; max-width:44rem; line-height:1.5; }

.banner { background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:1.1rem 1.3rem; margin-bottom:1rem; }
.banner .place { font-family:'Newsreader', Georgia, serif; font-size:2rem; font-weight:600; line-height:1.15; }
.banner .meta { color:var(--muted); font-size:.92rem; margin-top:.35rem; }
.banner .full { color:var(--muted); font-size:.8rem; margin-top:.15rem; }

.pulse { display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:.8rem; margin:0 0 1.3rem 0; }
@media (max-width:900px) { .pulse { grid-template-columns:repeat(2, minmax(0,1fr)); } }
.tile { background:var(--panel); border:1px solid var(--line); border-left:5px solid var(--c); border-radius:10px; padding:.85rem 1rem; }
.tile .k { font-size:.9rem; color:var(--muted); font-weight:500; }
.tile .v { font-family:'Newsreader', Georgia, serif; font-size:1.55rem; font-weight:600; color:var(--c); line-height:1.2; margin-top:.1rem; }
.tile .h { font-size:.88rem; margin-top:.3rem; line-height:1.4; }

.sechead { display:flex; align-items:center; gap:.7rem; flex-wrap:wrap; margin:.3rem 0 .8rem 0; }
.chip { display:inline-block; padding:.15rem .7rem; border-radius:999px; font-size:.82rem; font-weight:600; color:#fff; background:var(--c); }
.sechead .headline { font-family:'Newsreader', Georgia, serif; font-size:1.35rem; font-weight:500; }

.advice { background:var(--teal-soft); border-left:4px solid var(--teal); border-radius:8px; padding:.8rem 1rem; margin:0 0 1.1rem 0; line-height:1.55; max-width:52rem; }
.advice .at { font-weight:600; color:var(--teal); margin-bottom:.15rem; }

.card { background:var(--panel); border:1px solid var(--line); border-top:4px solid var(--c); border-radius:12px; padding:1rem 1.1rem; height:100%; box-sizing:border-box; }
.card .lab { color:var(--muted); font-size:.9rem; font-weight:500; }
.card .big { font-family:'Newsreader', Georgia, serif; font-size:2.8rem; font-weight:600; color:var(--c); line-height:1.1; margin-top:.15rem; }
.card.aqi .big { font-size:4rem; }
.card .cat { font-weight:600; color:var(--c); }
.card .sub { color:var(--muted); font-size:.84rem; margin-top:.5rem; line-height:1.4; }
.scalewrap { position:relative; margin-top:1rem; }
.scale { display:flex; height:12px; border-radius:7px; overflow:hidden; }
.scale span { display:block; height:100%; }
.mk { position:absolute; top:-5px; width:6px; height:22px; background:var(--ink); border:2px solid #fff; border-radius:3px; transform:translateX(-50%); }
.ticks { display:flex; justify-content:space-between; color:var(--muted); font-size:.72rem; margin-top:.3rem; }
.bar { height:10px; background:#E3EAED; border-radius:6px; overflow:hidden; margin:.7rem 0 .2rem 0; }
.bar span { display:block; height:100%; background:var(--c); border-radius:6px; }

.projects { max-width:52rem; }
.proj { background:var(--panel); border:1px solid var(--line); border-left:5px solid var(--c); border-radius:10px; padding:.75rem .95rem; margin-bottom:.6rem; }
.ptop { display:flex; justify-content:space-between; align-items:center; gap:.6rem; flex-wrap:wrap; }
.pname { font-weight:600; }
.pct { color:var(--muted); font-size:.82rem; }

.timeline { border-left:2px solid var(--line); margin:.5rem 0 1rem .5rem; padding-left:1.4rem; max-width:50rem; }
.tl { position:relative; padding:0 0 1.1rem 0; }
.tl::before { content:""; position:absolute; left:-1.95rem; top:.4rem; width:.75rem; height:.75rem; border-radius:50%; background:var(--teal); border:2px solid var(--paper); }
.tl .yr { font-family:'Newsreader', Georgia, serif; font-size:1.25rem; font-weight:600; color:var(--teal); }
.tl .tx { line-height:1.5; }

.stTabs [data-baseweb="tab-list"] { gap:.25rem; border-bottom:1px solid var(--line); flex-wrap:wrap; }
.stTabs [data-baseweb="tab"] { height:2.8rem; padding:0 .95rem; font-weight:500; }
.stTabs [aria-selected="true"] { color:var(--teal) !important; }
.stTabs [data-baseweb="tab-highlight"] { background-color:var(--teal) !important; }
.stMarkdown p, .stMarkdown li { line-height:1.65; }
.src a { color:var(--teal); text-decoration:none; } .src a:hover { text-decoration:underline; }
.src .dom { color:var(--muted); font-size:.82rem; }
.stButton > button[kind="primary"] { background:var(--teal); border-color:var(--teal); width:100%; }
[data-testid="stSidebar"] .stButton > button { width:100%; }
.hint { color:var(--muted); font-size:.9rem; }
.empty { color:var(--muted); max-width:40rem; line-height:1.65; }
.disclaimer { color:var(--muted); font-size:.8rem; margin-top:1.5rem; max-width:50rem; line-height:1.5; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Constants, state, cached lookups
# ---------------------------------------------------------------------------
MODE_SEARCH = "Search by name"
MODE_COORDS = "Enter latitude & longitude"
TF_NOW, TF_PAST, TF_FUTURE = "Right now", "Past years", "Future plans"
TF_HELP = {
    TF_NOW: "The latest conditions we can verify today.",
    TF_PAST: "How things changed over the years you choose.",
    TF_FUTURE: "Official plans for the next 15 years.",
}
EXAMPLES = ["Indiranagar, Bengaluru", "Pune, Maharashtra", "Austin, Texas"]

st.session_state.setdefault("civic_result", None)


def use_example(name: str) -> None:
    st.session_state["place_mode"] = MODE_SEARCH
    st.session_state["place_query"] = name
    st.session_state["run_now"] = True


@st.cache_data(ttl=3600, show_spinner=False)
def cached_candidates(query: str):
    return core.geocode_candidates(query)  # raises LookupError when the service is down (not cached)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_reverse(lat: float, lon: float) -> str:
    return core.reverse_geocode(lat, lon) or ""


# ---------------------------------------------------------------------------
# Charts (Altair)
# ---------------------------------------------------------------------------
def show_chart(chart: Any) -> None:
    chart = chart.configure_view(strokeWidth=0).configure_axis(
        domain=False, gridColor="#E3EAED", labelColor="#5B6F78", titleColor="#5B6F78",
        labelFontSize=12, titleFontSize=12, labelFont=FONT, titleFont=FONT,
    )
    st.altair_chart(chart, theme=None)


def pollutant_chart(pollutants: Dict[str, float]) -> None:
    rows = []
    for name, value in pollutants.items():
        limit = ui.WHO_24H.get(name)
        if not limit:
            continue
        ratio = value / limit
        level = "Within guideline" if ratio <= 1 else "Above guideline" if ratio <= 3 else "Far above guideline"
        rows.append({
            "Pollutant": ui.POLLUTANT_PLAIN[name], "Ratio": round(ratio, 2),
            "Reading": f"{value:g} µg/m³", "Level": level, "Label": f"{ratio:.1f}×",
        })
    if not rows:
        return
    df = pd.DataFrame(rows)
    xmax = max(1.4, df["Ratio"].max() * 1.3)
    y = alt.Y("Pollutant:N", sort=None, title=None, axis=alt.Axis(labelLimit=240))
    x = alt.X("Ratio:Q", title="Times the WHO safe 24-hour level (the dashed line is 1×)", scale=alt.Scale(domain=[0, xmax]))
    colour = alt.Color(
        "Level:N", legend=None,
        scale=alt.Scale(domain=["Within guideline", "Above guideline", "Far above guideline"],
                        range=["#2F7D4F", "#E07B39", "#B83A2E"]),
    )
    bars = alt.Chart(df).mark_bar(cornerRadiusEnd=5, size=26).encode(
        y=y, x=x, color=colour,
        tooltip=["Pollutant", "Reading", alt.Tooltip("Ratio:Q", title="Times the guideline")],
    )
    labels = alt.Chart(df).mark_text(align="left", dx=6, color=ui.INK, fontWeight=600).encode(
        y=alt.Y("Pollutant:N", sort=None), x="Ratio:Q", text="Label:N"
    )
    rule = alt.Chart(pd.DataFrame({"x": [1.0]})).mark_rule(strokeDash=[5, 4], color=ui.INK, strokeWidth=1.5).encode(x="x:Q")
    show_chart((bars + labels + rule).properties(height=max(110, 62 * len(df)), width="container"))
    st.caption("Compared with the World Health Organization's 24-hour guideline levels (2021).")


def trend_chart(trend, scale: str) -> None:
    df = pd.DataFrame(trend, columns=["Period", "AQI"])
    ymax = max(100, int(math.ceil(df["AQI"].max() * 1.2 / 50.0) * 50))
    bands = pd.DataFrame([
        {"lo": lo, "hi": min(hi, ymax), "colour": colour}
        for lo, hi, _, colour in ui.AQI_BANDS.get(scale, ui.AQI_BANDS["US"]) if lo < ymax
    ])
    domain = alt.Scale(domain=[0, ymax])
    band_layer = alt.Chart(bands).mark_rect(opacity=0.13, clip=True).encode(
        y=alt.Y("lo:Q", scale=domain, title="Air quality index"), y2=alt.Y2("hi:Q"),
        color=alt.Color("colour:N", scale=None, legend=None),
    )
    x = alt.X("Period:N", sort=None, title=None, axis=alt.Axis(labelAngle=0))
    y = alt.Y("AQI:Q", scale=domain, title="Air quality index")
    line = alt.Chart(df).mark_line(color=ui.TEAL, strokeWidth=3, point=alt.OverlayMarkDef(color=ui.TEAL, size=80, filled=True)).encode(
        x=x, y=y, tooltip=["Period", "AQI"]
    )
    text = alt.Chart(df).mark_text(dy=-14, color=ui.INK, fontWeight=600).encode(
        x=alt.X("Period:N", sort=None), y=alt.Y("AQI:Q", scale=domain), text=alt.Text("AQI:Q", format=".0f")
    )
    show_chart((band_layer + line + text).properties(height=300, width="container"))
    st.caption("The coloured background shows the health bands: green is good, red and purple are unhealthy.")


# ---------------------------------------------------------------------------
# Sidebar: settings only
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### Settings")
    env_key = os.getenv("GEMINI_API_KEY", "").strip().strip('"').strip("'")
    if env_key:
        st.success("Your Google AI key is set up.", icon="🔑")
        override = st.text_input("Use a different key", type="password", placeholder="Optional")
        api_key = override.strip() or env_key
    else:
        api_key = st.text_input(
            "Google AI key",
            type="password",
            help="Get a free key at aistudio.google.com. To skip this step next time, save it as GEMINI_API_KEY in a file named .env.",
        ).strip()
        st.caption("You need a key to prepare reports. Get one free at aistudio.google.com.")
    with st.expander("Advanced"):
        default_model = os.getenv("GEMINI_MODEL", core.DEFAULT_MODEL)
        choices = core.MODEL_CHOICES if default_model in core.MODEL_CHOICES else [default_model] + core.MODEL_CHOICES
        model = st.selectbox("AI model", choices, index=choices.index(default_model))
    st.caption("CivicPulse reads Google Search and Google Maps to prepare each report. Always confirm important figures with official agencies.")

# ---------------------------------------------------------------------------
# Masthead
# ---------------------------------------------------------------------------
st.markdown(
    '<div class="masthead"><div class="name">CivicPulse</div>'
    '<div class="tag">Pick any place and see how its air, water, electricity, city projects and long-term plans are doing, '
    'explained in plain language with the sources behind it.</div></div>',
    unsafe_allow_html=True,
)

result: Optional[Dict[str, Any]] = st.session_state.civic_result
if result is not None and "metrics" not in result:  # result saved by an older version of the app
    st.session_state.civic_result = result = None
this_year = datetime.now().year

# ---------------------------------------------------------------------------
# Place and time chooser
# ---------------------------------------------------------------------------
place: Optional[Dict[str, Any]] = None
with st.expander("Choose a place and time" if result is None else "Check another place or time", expanded=result is None):
    left, right = st.columns([3, 2], gap="large")

    with left:
        st.markdown("##### 1. Where?")
        mode = st.radio("How would you like to pick the place?", [MODE_SEARCH, MODE_COORDS], key="place_mode", horizontal=True)

        if mode == MODE_SEARCH:
            query = st.text_input(
                "Search for a city, neighbourhood or landmark",
                key="place_query",
                placeholder="For example: Koramangala, Bengaluru",
            ).strip()
            if query:
                matches, search_down = [], False
                try:
                    matches = cached_candidates(query)
                except LookupError:
                    search_down = True
                if search_down:
                    st.warning("We could not reach the place search just now. Check your internet connection, or enter latitude and longitude instead.")
                elif not matches:
                    st.info("No places matched. Try adding the city, state or country, or enter latitude and longitude instead.")
                else:
                    idx = st.radio(
                        "Pick the right match" if len(matches) > 1 else "We found this place",
                        list(range(len(matches))),
                        format_func=lambda i: core.pretty_label(matches[i]["label"]),
                        key=f"pick_{query.lower()}",
                    )
                    place = matches[idx]
            else:
                st.markdown('<div class="hint">Type a place and press Enter. We will show the matches so you can pick the right one.</div>', unsafe_allow_html=True)
        else:
            c1, c2 = st.columns(2)
            lat = c1.number_input("Latitude", -90.0, 90.0, 12.9716, 0.0001, format="%.4f")
            lon = c2.number_input("Longitude", -180.0, 180.0, 77.5946, 0.0001, format="%.4f")
            nearest = cached_reverse(round(lat, 4), round(lon, 4))
            place = {"lat": lat, "lon": lon, "label": nearest or f"{lat:.4f}, {lon:.4f}"}
            st.caption(f"Nearest place: {place['label']}")
            st.markdown('<div class="hint">Tip: in Google Maps, right-click any spot and click the numbers at the top of the menu to copy its latitude and longitude.</div>', unsafe_allow_html=True)

        st.markdown("##### 2. When?")
        timeframe = st.radio("Time period", [TF_NOW, TF_PAST, TF_FUTURE], horizontal=True, label_visibility="collapsed")
        start_year, end_year = this_year - 5, this_year
        if timeframe == TF_PAST:
            start_year, end_year = st.slider("Which years?", 2000, this_year, (this_year - 5, this_year))
        st.markdown(f'<div class="hint">{TF_HELP[timeframe]}</div>', unsafe_allow_html=True)

        st.markdown("&nbsp;")
        run_clicked = st.button("Check this place", type="primary", disabled=place is None)

    with right:
        if place:
            st.map(pd.DataFrame([{"lat": place["lat"], "lon": place["lon"]}]), zoom=11, size=220, color=ui.TEAL, height=300)
            st.caption(core.pretty_label(place["label"]))
        else:
            st.markdown('<div class="hint" style="padding-top:3rem">Your place will appear on the map here.</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------
run_now = st.session_state.pop("run_now", False)
if run_clicked or run_now:
    problem: Optional[str] = None
    if not api_key:
        problem = "Add your Google AI key in Settings (the arrow at the top left) to prepare a report."
    elif place is None:
        problem = "Choose a place first."

    if problem:
        st.error(problem)
    else:
        if timeframe == TF_NOW:
            timeframe_desc = f"Today ({datetime.now().strftime('%d %B %Y')})"
        elif timeframe == TF_PAST:
            timeframe_desc = f"{start_year} to {end_year}"
        else:
            timeframe_desc = f"Official plans, {this_year} to {this_year + 15}"

        error_msg: Optional[str] = None
        succeeded = False
        with st.status("Preparing your report", expanded=True) as status:
            st.write(f"Looking up {core.pretty_label(place['label'])}…")
            st.write("Reading official sources and Google Maps. This usually takes about a minute.")
            try:
                st.session_state.civic_result = core.run_civic_analysis(
                    api_key=api_key, location_label=place["label"], timeframe_desc=timeframe_desc,
                    lat=place["lat"], lon=place["lon"], model=model,
                )
                succeeded = True
                status.update(label="Your report is ready", state="complete", expanded=False)
            except core.CivicError as exc:
                error_msg = str(exc)
            except Exception as exc:  # last-resort safety net
                error_msg = f"Something unexpected went wrong: {exc}"
            if error_msg:
                status.update(label="We could not finish the report", state="error", expanded=False)
        if error_msg:
            st.error(error_msg)
        if succeeded:
            st.rerun()

# ---------------------------------------------------------------------------
# Section renderers
# ---------------------------------------------------------------------------
def render_aqi(m: Dict[str, Any]) -> None:
    blocks = []
    if m["aqi"] is not None:
        blocks.append(("card", 2))
    if m["pollutants"]:
        blocks.append(("pollutants", 3))
    has_trend = len(m["aqi_trend"]) >= 2
    if not blocks and not has_trend:
        st.caption("No verified air quality numbers were found for this place and time, so there are no charts. The summary below explains what is known.")
        return
    if blocks:
        cols = st.columns([w for _, w in blocks], gap="large")
        for col, (kind, _) in zip(cols, blocks):
            with col:
                if kind == "card":
                    st.markdown(ui.aqi_card_html(m["aqi"], m["aqi_scale"]), unsafe_allow_html=True)
                elif HAVE_ALTAIR:
                    pollutant_chart(m["pollutants"])
    if has_trend and HAVE_ALTAIR:
        st.markdown("##### How it has changed")
        trend_chart(m["aqi_trend"], m["aqi_scale"])


def render_utilities(m: Dict[str, Any]) -> None:
    cards = []
    if m["reservoir_pct"] is not None:
        cards.append(ui.meter_html("Water reservoir level", m["reservoir_pct"], ui.reservoir_color(m["reservoir_pct"]), "How full the main water supply is."))
    if m["renewable_pct"] is not None:
        cards.append(ui.meter_html("Renewable electricity", m["renewable_pct"], ui.TEAL, "Share of power from solar, wind and hydro."))
    if m["outage_hours"] is not None:
        cards.append(ui.stat_html("Power cuts", f"{m['outage_hours']:g} hours", "Average time without power per month."))
    if not cards:
        st.caption("No verified water or power numbers were found for this place and time, so there are no charts.")
        return
    for col, card in zip(st.columns(len(cards), gap="medium"), cards):
        col.markdown(card, unsafe_allow_html=True)
    st.markdown("&nbsp;")


def render_projects(m: Dict[str, Any]) -> None:
    if m["projects"]:
        st.markdown("##### Key projects")
        st.markdown(ui.projects_html(m["projects"]), unsafe_allow_html=True)
    else:
        st.caption("No individual projects with verified status were found.")


def render_future(m: Dict[str, Any]) -> None:
    if m["milestones"]:
        st.markdown("##### Milestones to look out for")
        st.markdown(ui.timeline_html(m["milestones"]), unsafe_allow_html=True)
    else:
        st.caption("No dated milestones were verified in official plans.")


def render_sources(sources: Dict[str, Any]) -> None:
    web, places, queries = sources.get("web", []), sources.get("maps", []), sources.get("queries", [])
    if not web and not places:
        st.info("No source links came back for this report, so treat the findings with extra caution. Running it again often helps.")
        return
    st.caption("These are the pages and map listings the AI read while preparing your report.")
    a, b = st.columns(2)
    with a:
        st.markdown(f"**Web pages ({len(web)})**")
        for s in web:
            st.markdown(
                f'<div class="src"><a href="{ui.esc(s["uri"])}" target="_blank" rel="noopener">{ui.esc(s["title"])}</a>'
                f' <span class="dom">{ui.esc(s.get("domain", ""))}</span></div>', unsafe_allow_html=True)
        if not web:
            st.caption("None.")
    with b:
        st.markdown(f"**Google Maps places ({len(places)})**")
        for s in places:
            label = ui.esc(s["title"])
            link = f'<a href="{ui.esc(s["uri"])}" target="_blank" rel="noopener">{label}</a>' if s.get("uri") else label
            st.markdown(f'<div class="src">{link}</div>', unsafe_allow_html=True)
        if not places:
            st.caption("None.")
    if queries:
        with st.expander("What the AI searched for"):
            for q in queries:
                st.code(q, language=None)


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------
if result:
    secs, metrics = result["sections"], result["metrics"]
    lat, lon = result["lat"], result["lon"]
    overall_word, overall_color = ui.rating_parts(secs["OVERVIEW"]["rating"])
    coords_txt = f" · {lat:.4f}, {lon:.4f}" if lat is not None and lon is not None else ""

    head, dl = st.columns([5, 1])
    with head:
        st.markdown(
            f'<div class="banner"><div class="place">{ui.esc(core.short_label(result["location_label"]))}</div>'
            f'<div class="meta">{ui.esc(result["timeframe"])}{ui.esc(coords_txt)} · overall <b style="color:{overall_color}">{overall_word}</b></div>'
            f'<div class="full">{ui.esc(result["location_label"])}</div></div>',
            unsafe_allow_html=True,
        )
    with dl:
        st.download_button("Download report", data=core.build_markdown_report(result), file_name="civicpulse_report.md", mime="text/markdown")

    for note in result.get("notes", []):
        st.info(note)

    tiles = "".join(
        ui.tile_html(icon, label, secs[key]["rating"], secs[key]["headline"])
        for key, icon, label in [("AQI", "🌫️", "Air quality"), ("UTILITIES", "💧", "Water & power"), ("PROJECTS", "🏗️", "Projects"), ("FUTURE", "🔭", "Outlook")]
    )
    st.markdown(f'<div class="pulse">{tiles}</div>', unsafe_allow_html=True)

    tabs = st.tabs([label for _, label in core.SECTION_KEYS] + ["Sources"])
    renderers = {"AQI": render_aqi, "UTILITIES": render_utilities, "PROJECTS": render_projects, "FUTURE": render_future}

    for tab, (key, _) in zip(tabs[:-1], core.SECTION_KEYS):
        with tab:
            sec = secs[key]
            if key == "OVERVIEW":
                col_text, col_map = st.columns([3, 2], gap="large")
                with col_text:
                    st.markdown(ui.section_head_html(sec["rating"], sec["headline"]), unsafe_allow_html=True)
                    st.markdown(ui.advice_html(sec.get("advice", "")), unsafe_allow_html=True)
                    st.markdown(sec["body"])
                with col_map:
                    if lat is not None and lon is not None:
                        st.map(pd.DataFrame([{"lat": lat, "lon": lon}]), zoom=11, size=220, color=ui.TEAL, height=320)
                    else:
                        st.warning("The exact location could not be found, so there is no map.")
                    nearby = result["sources"].get("maps", [])
                    if nearby:
                        st.markdown("**Places found on Google Maps**")
                        for p in nearby[:8]:
                            st.markdown(f"- [{p['title']}]({p['uri']})" if p.get("uri") else f"- {p['title']}")
            else:
                st.markdown(ui.section_head_html(sec["rating"], sec["headline"]), unsafe_allow_html=True)
                st.markdown(ui.advice_html(sec.get("advice", "")), unsafe_allow_html=True)
                renderers[key](metrics)
                st.markdown("##### The details")
                st.markdown(sec["body"])

    with tabs[-1]:
        render_sources(result["sources"])
        with st.expander("Technical details"):
            st.caption(f"Prepared with {result.get('model', '')}.")
            st.text(result["raw_text"])

    st.markdown(
        f'<div class="disclaimer">Prepared {ui.esc(result.get("generated_at", ""))}. This report is written by AI from search results and '
        'Google Maps. Please confirm anything important with the official agencies it names.</div>',
        unsafe_allow_html=True,
    )
else:
    st.markdown("&nbsp;")
    st.markdown("##### What you will see")
    st.markdown(
        '<div class="pulse">'
        + ui.info_tile_html("🌫️", "Air quality", "Today's air quality index, main pollutants and how they compare with health guidelines.")
        + ui.info_tile_html("💧", "Water & power", "Reservoir levels, supply problems, power cuts and the share of clean electricity.")
        + ui.info_tile_html("🏗️", "Projects", "Metro lines, roads, budgets and new rules, with how far each project has got.")
        + ui.info_tile_html("🔭", "Outlook", "Official city plans and the dates to watch over the next 15 years.")
        + "</div>",
        unsafe_allow_html=True,
    )
    st.markdown("**Not sure where to start? Try an example**")
    for col, name in zip(st.columns(len(EXAMPLES)), EXAMPLES):
        col.button(name, key=f"ex_{name}", on_click=use_example, args=(name,))