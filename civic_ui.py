"""HTML builders for CivicPulse visual components. No Streamlit imports, so they can be unit-tested.

Every string is a single block with no blank lines or leading indentation, because Markdown would
otherwise turn indented lines into code blocks.
"""

from __future__ import annotations

import html
from typing import Any, Dict, List, Tuple

INK = "#14303A"
TEAL = "#0E7C86"

RATING_STYLE = {
    "GOOD": ("Good", "#2F7D4F"),
    "MODERATE": ("Mixed", "#B7791F"),
    "POOR": ("Poor", "#B83A2E"),
    "UNKNOWN": ("Not verified", "#66777F"),
}

# (low, high, name, colour). Bands cover 0-500 on both scales.
AQI_BANDS: Dict[str, List[Tuple[int, int, str, str]]] = {
    "US": [
        (0, 50, "Good", "#2F7D4F"),
        (51, 100, "Moderate", "#C9A227"),
        (101, 150, "Unhealthy for sensitive groups", "#E07B39"),
        (151, 200, "Unhealthy", "#C0392B"),
        (201, 300, "Very unhealthy", "#8E3B8F"),
        (301, 500, "Hazardous", "#6D1F2F"),
    ],
    "IN": [
        (0, 50, "Good", "#2F7D4F"),
        (51, 100, "Satisfactory", "#8DB63C"),
        (101, 200, "Moderate", "#C9A227"),
        (201, 300, "Poor", "#E07B39"),
        (301, 400, "Very poor", "#C0392B"),
        (401, 500, "Severe", "#6D1F2F"),
    ],
}
SCALE_NAMES = {"US": "US AQI scale", "IN": "India (CPCB) scale"}

# WHO 2021 air quality guidelines, 24-hour levels in ug/m3 (ozone: 8-hour).
WHO_24H = {"PM2.5": 15.0, "PM10": 45.0, "NO2": 25.0, "O3": 100.0}
POLLUTANT_PLAIN = {
    "PM2.5": "PM2.5 (fine dust)",
    "PM10": "PM10 (coarse dust)",
    "NO2": "NO2 (traffic fumes)",
    "O3": "O3 (ground-level ozone)",
}

STATUS_COLORS = {
    "Completed": "#2F7D4F",
    "Ongoing": "#0E7C86",
    "Planned": "#4A6FA5",
    "Delayed": "#B83A2E",
    "Unknown": "#66777F",
}


def esc(s: Any) -> str:
    return html.escape(str(s if s is not None else ""))


def rating_parts(rating: str) -> Tuple[str, str]:
    return RATING_STYLE.get(rating, RATING_STYLE["UNKNOWN"])


def band_for(scale: str, value: float) -> Tuple[int, int, str, str]:
    bands = AQI_BANDS.get(scale, AQI_BANDS["US"])
    for b in bands:
        if value <= b[1]:
            return b
    return bands[-1]


def aqi_card_html(value: float, scale: str = "US") -> str:
    scale = scale if scale in AQI_BANDS else "US"
    _, _, name, color = band_for(scale, value)
    segs, prev = "", 0
    for _, hi, _, c in AQI_BANDS[scale]:
        segs += f'<span style="width:{(hi - prev) / 500 * 100:.2f}%;background:{c}"></span>'
        prev = hi
    pos = max(0.0, min(100.0, value / 500 * 100))
    return (
        f'<div class="card aqi" style="--c:{color}">'
        f'<div class="lab">Air quality index</div>'
        f'<div class="big">{value:.0f}</div>'
        f'<div class="cat">{esc(name)}</div>'
        f'<div class="scalewrap"><div class="scale">{segs}</div><i class="mk" style="left:{pos:.2f}%"></i></div>'
        f'<div class="ticks"><span>0</span><span>100</span><span>200</span><span>300</span><span>400</span><span>500</span></div>'
        f'<div class="sub">{esc(SCALE_NAMES[scale])}. Lower is better.</div>'
        f'</div>'
    )


def meter_html(label: str, pct: float, color: str, sub: str = "") -> str:
    pct = max(0.0, min(100.0, pct))
    return (
        f'<div class="card" style="--c:{color}">'
        f'<div class="lab">{esc(label)}</div>'
        f'<div class="big">{pct:.0f}%</div>'
        f'<div class="bar"><span style="width:{pct:.1f}%"></span></div>'
        f'<div class="sub">{esc(sub)}</div>'
        f'</div>'
    )


def stat_html(label: str, value: str, sub: str = "", color: str = INK) -> str:
    return (
        f'<div class="card" style="--c:{color}">'
        f'<div class="lab">{esc(label)}</div>'
        f'<div class="big">{esc(value)}</div>'
        f'<div class="sub">{esc(sub)}</div>'
        f'</div>'
    )


def reservoir_color(pct: float) -> str:
    return "#2F7D4F" if pct >= 60 else "#B7791F" if pct >= 30 else "#B83A2E"


def projects_html(projects: List[Dict[str, Any]]) -> str:
    rows = ""
    for p in projects:
        status = p.get("status", "Unknown")
        color = STATUS_COLORS.get(status, STATUS_COLORS["Unknown"])
        prog = p.get("progress")
        bar = ""
        if prog is not None:
            bar = (
                f'<div class="bar"><span style="width:{max(0, min(100, prog)):.1f}%"></span></div>'
                f'<div class="pct">{prog:.0f}% complete</div>'
            )
        rows += (
            f'<div class="proj" style="--c:{color}">'
            f'<div class="ptop"><span class="pname">{esc(p.get("name"))}</span><span class="chip">{esc(status)}</span></div>'
            f'{bar}</div>'
        )
    return f'<div class="projects">{rows}</div>'


def timeline_html(milestones: List[Tuple[str, str]]) -> str:
    rows = "".join(
        f'<div class="tl"><div class="yr">{esc(y)}</div><div class="tx">{esc(t)}</div></div>'
        for y, t in milestones
    )
    return f'<div class="timeline">{rows}</div>'


def advice_html(text: str) -> str:
    if not text:
        return ""
    return f'<div class="advice"><div class="at">What this means for you</div><div>{esc(text)}</div></div>'


def section_head_html(rating: str, headline: str) -> str:
    word, color = rating_parts(rating)
    h = f'<span class="headline">{esc(headline)}</span>' if headline else ""
    return f'<div class="sechead" style="--c:{color}"><span class="chip">{esc(word)}</span>{h}</div>'


def tile_html(icon: str, label: str, rating: str, headline: str) -> str:
    word, color = rating_parts(rating)
    return (
        f'<div class="tile" style="--c:{color}"><div class="k">{icon} {esc(label)}</div>'
        f'<div class="v">{esc(word)}</div><div class="h">{esc(headline)}</div></div>'
    )


def info_tile_html(icon: str, label: str, text: str) -> str:
    return (
        f'<div class="tile" style="--c:{TEAL}"><div class="k">{icon} {esc(label)}</div>'
        f'<div class="h">{esc(text)}</div></div>'
    )