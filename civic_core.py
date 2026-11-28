"""CivicPulse AI core logic (no Streamlit imports, so it can be unit-tested)."""

from __future__ import annotations

import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent


def load_environment() -> None:
    """Load GEMINI_API_KEY from `.env`, and also from `_env` (the name many people save it as)."""
    for name in (".env", "_env"):
        path = BASE_DIR / name
        if path.exists():
            load_dotenv(path, override=False)
    load_dotenv(override=False)  # also honour a .env in the working directory


DEFAULT_MODEL = "gemini-4-hydrogen"
# Models that support Google Maps grounding, newest first. Used in order as fallbacks if one is not served for your key.
# (The 2.5 family is restricted to existing users, so it is not listed.)
MODEL_CHOICES = ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.1-pro-preview"]

# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------
SYSTEM_INSTRUCTION = """
You are CivicPulse AI, an impartial, high-precision civic and municipal intelligence analyst.
You give decision-ready, strictly factual assessments of a locality's civic health, environment,
utilities, government initiatives and official plans.

GROUNDING RULES
1. Rely ONLY on facts retrieved through Google Search and Google Maps grounding.
2. NEVER invent AQI readings, pollutant levels, reservoir levels, outage statistics, bill numbers,
   budget figures, dates or agency names.
3. If a metric is unavailable for the location/timeframe, write exactly:
   "Not publicly verified in available grounded sources."
4. Stay objective and non-partisan. Name agencies, dates and initiatives whenever verified.
5. If the location does not exist or cannot be identified, begin the reply with [[INVALID_LOCATION]]
   and a one-line explanation, and output nothing else.

OUTPUT FORMAT (the app parses these tags, so follow them exactly)
- Start with the coordinates tag on its own line, then the five sections in this order, then one METRICS block.
- Do NOT wrap the answer in code fences. Do NOT add any text before the coordinates tag.
- Write for an ordinary resident, not an expert: plain words, short sentences, and explain any technical
  term in a few words, for example "PM2.5 (tiny dust particles)".
- Inside every section, the FIRST three lines must be:
    [[RATING: GOOD|MODERATE|POOR|UNKNOWN]]
    [[HEADLINE: one plain sentence, max 18 words]]
    [[ADVICE: one or two sentences on what this means for a resident's daily life or choices]]
  RATING means: GOOD = healthy / on track, MODERATE = mixed, POOR = significant problems,
  UNKNOWN = not enough verified data.
- After those lines write concise Markdown: short paragraphs, bullet points, **bold** key figures
  and dates. Do not paste raw URLs.

[[COORDS: <decimal_latitude>, <decimal_longitude>]]

[[SECTION:OVERVIEW]]
Executive civic summary: jurisdiction (city/district/state/country), notable civic landmarks or hubs
found via Maps, and the overall civic pulse for the selected timeframe. RATING = overall civic health.

[[SECTION:AQI]]
Air quality: AQI status, main pollutants (PM2.5, PM10, NO2, O3), sources, monitoring agencies/stations,
and trend for the timeframe.

[[SECTION:UTILITIES]]
Water supply (sources, reservoir/groundwater, quality, shortages or rationing) and electricity
(providers, outages, renewable mix, tariffs, upgrades).

[[SECTION:PROJECTS]]
Major government infrastructure projects, municipal works, transit expansion, civic budgets, and
relevant local/state/national bills or regulations. RATING = delivery progress.

[[SECTION:FUTURE]]
Official master plans, climate action plans, zoning updates, smart-city roadmaps and projected
milestones. RATING = clarity and credibility of the official plans.

Finish with this block. Use a number ONLY if a grounded source states it for the selected place and
timeframe. Never estimate or average. Write NONE for anything unverified. Keep the exact key names.

[[METRICS]]
AQI_NOW: <number 0-500 or NONE>
AQI_SCALE: <US or IN, the scale the source uses>
AQI_CATEGORY: <official category name or NONE>
POLLUTANTS: PM2.5=<n>; PM10=<n>; NO2=<n>; O3=<n>   (ug/m3, latest typical daily average; omit unknown ones; NONE if all unknown)
AQI_TREND: <label>=<AQI>; <label>=<AQI>   (2 to 8 points, oldest first, labels like 2022 or Jan 2026; NONE if unverified)
RESERVOIR_PERCENT: <0-100 or NONE>
RENEWABLE_PERCENT: <0-100 or NONE>
OUTAGE_HOURS_PER_MONTH: <number or NONE>
PROJECT: <short name> | <Planned, Ongoing, Completed or Delayed> | <percent complete 0-100 or ?>
MILESTONE: <year> | <short milestone text>
[[/METRICS]]
(Repeat PROJECT and MILESTONE lines, up to 6 of each. Omit them if none are verified.)
""".strip()

SECTION_KEYS: List[Tuple[str, str]] = [
    ("OVERVIEW", "Overview"),
    ("AQI", "Air quality"),
    ("UTILITIES", "Water & power"),
    ("PROJECTS", "Projects & bills"),
    ("FUTURE", "Future outlook"),
]
SECTION_NAMES = [k for k, _ in SECTION_KEYS]

RATINGS = {"GOOD", "MODERATE", "POOR", "UNKNOWN"}

NOT_VERIFIED = "Not publicly verified in available grounded sources."


# ---------------------------------------------------------------------------
# Geocoding (OpenStreetMap Nominatim)
# ---------------------------------------------------------------------------
_HEADERS = {"User-Agent": "CivicPulseAI/2.0 (civic dashboard prototype)"}


def geocode_city(query: str) -> Tuple[float, float, str]:
    """Return (lat, lon, display_name). Raises LookupError when nothing is found."""
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": query, "format": "json", "limit": 1, "accept-language": "en"},
            headers=_HEADERS,
            timeout=10,
        )
        resp.raise_for_status()
        results = resp.json()
    except Exception as exc:  # network, JSON, HTTP
        raise LookupError(f"Geocoder unavailable: {exc}") from exc
    if not results:
        raise LookupError("No match found")
    item = results[0]
    return float(item["lat"]), float(item["lon"]), item.get("display_name", query)


def reverse_geocode(lat: float, lon: float) -> Optional[str]:
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lon, "format": "json", "zoom": 12, "accept-language": "en"},
            headers=_HEADERS,
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json().get("display_name")
    except Exception:
        return None


def geocode_candidates(query: str, limit: int = 5) -> List[Dict[str, Any]]:
    """Return up to `limit` matching places [{label, lat, lon}]. Raises LookupError if the service is down."""
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": query, "format": "json", "limit": limit, "accept-language": "en", "dedupe": 1},
            headers=_HEADERS,
            timeout=10,
        )
        resp.raise_for_status()
        results = resp.json()
    except Exception as exc:
        raise LookupError(f"Place search unavailable: {exc}") from exc
    out: List[Dict[str, Any]] = []
    seen = set()
    for item in results:
        label = item.get("display_name") or query
        if label in seen:
            continue
        seen.add(label)
        out.append({"label": label, "lat": float(item["lat"]), "lon": float(item["lon"])})
    return out


def pretty_label(label: str) -> str:
    """Readable place name for pick lists: first two parts plus the last two (state, country)."""
    bits = [b.strip() for b in label.split(",") if b.strip() and not b.strip().isdigit()]
    if len(bits) <= 4:
        return ", ".join(bits) or label
    return ", ".join(bits[:2] + bits[-2:])


def short_label(label: str, parts: int = 3) -> str:
    """'Indiranagar, Bengaluru North, Bengaluru Urban, Karnataka, 560038, India' -> first parts."""
    bits = [b.strip() for b in label.split(",") if b.strip() and not b.strip().isdigit()]
    if len(bits) <= parts:
        return ", ".join(bits) or label
    return ", ".join(bits[:2] + [bits[-1]])


# ---------------------------------------------------------------------------
# Parsing model output
# ---------------------------------------------------------------------------
_COORDS_RE = re.compile(
    r"\[\[\s*COORDS\s*:\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*\]\]", re.I
)
_SECTION_RE = re.compile(
    r"[*_#>\s]*\[\[\s*SECTION\s*:\s*(OVERVIEW|AQI|UTILITIES|PROJECTS|FUTURE)\s*\]\][*_\s]*", re.I
)
_RATING_RE = re.compile(r"\[\[\s*RATING\s*:\s*([A-Za-z]+)\s*\]\]", re.I)
_HEADLINE_RE = re.compile(r"\[\[\s*HEADLINE\s*:\s*(.*?)\s*\]\]", re.I | re.S)
_ADVICE_RE = re.compile(r"\[\[\s*ADVICE\s*:\s*(.*?)\s*\]\]", re.I | re.S)
_ANY_TAG_RE = re.compile(r"\[\[[^\]]*\]\]")


def strip_code_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```[a-zA-Z]*\s*\n", "", text)
    text = re.sub(r"\n```\s*$", "", text)
    return text.strip()


def parse_coords_from_text(text: str) -> Tuple[Optional[float], Optional[float]]:
    m = _COORDS_RE.search(text)
    if not m:
        return None, None
    lat, lon = float(m.group(1)), float(m.group(2))
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    return None, None


def _clean_body(body: str) -> str:
    body = _ANY_TAG_RE.sub("", body)
    body = re.sub(r"^[ \t]*[*_`]+[ \t]*$", "", body, flags=re.M)  # orphan ** lines
    body = re.sub(r"\n{3,}", "\n\n", body)
    return body.strip()


def parse_sections(text: str) -> Dict[str, Dict[str, str]]:
    """Return {KEY: {"body", "rating", "headline"}} for all five sections."""
    text = strip_code_fences(text)
    out: Dict[str, Dict[str, str]] = {}
    matches = list(_SECTION_RE.finditer(text))

    if not matches:
        out["OVERVIEW"] = {
            "body": _clean_body(text),
            "rating": "UNKNOWN",
            "headline": "",
            "advice": "",
        }
        for key in SECTION_NAMES[1:]:
            out[key] = {
                "body": "The report came back as one block of text; you will find everything in the **Overview** tab.",
                "rating": "UNKNOWN",
                "headline": "",
                "advice": "",
            }
        return out

    preamble = _clean_body(text[: matches[0].start()])

    for i, m in enumerate(matches):
        key = m.group(1).upper()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        raw = text[m.end():end]

        rating = "UNKNOWN"
        rm = _RATING_RE.search(raw)
        if rm and rm.group(1).upper() in RATINGS:
            rating = rm.group(1).upper()
        hm = _HEADLINE_RE.search(raw)
        headline = " ".join(hm.group(1).split()) if hm else ""

        am = _ADVICE_RE.search(raw)
        advice = " ".join(am.group(1).split()) if am else ""
        out[key] = {"body": _clean_body(raw), "rating": rating, "headline": headline, "advice": advice}

    if len(preamble) > 40 and "OVERVIEW" in out:
        out["OVERVIEW"]["body"] = preamble + "\n\n" + out["OVERVIEW"]["body"]

    for key in SECTION_NAMES:
        if key not in out or not out[key]["body"]:
            out[key] = {"body": "No verified information was found for this section.", "rating": "UNKNOWN", "headline": "", "advice": ""}
    return out


# ---------------------------------------------------------------------------
# Metrics block (numbers for charts)
# ---------------------------------------------------------------------------
_METRICS_RE = re.compile(r"\[\[\s*METRICS\s*\]\](.*?)\[\[\s*/\s*METRICS\s*\]\]", re.I | re.S)
_METRICS_OPEN_RE = re.compile(r"\[\[\s*METRICS\s*\]\]", re.I)
POLLUTANT_NAMES = {"PM2.5": "PM2.5", "PM25": "PM2.5", "PM10": "PM10", "NO2": "NO2", "O3": "O3"}


def _is_none(val: str) -> bool:
    v = (val or "").strip().upper()
    return (not v) or v.startswith(("NONE", "N/A", "NA", "UNKNOWN", "?", "NOT "))


def _num(val: Any, lo: Optional[float] = None, hi: Optional[float] = None) -> Optional[float]:
    if val is None or _is_none(str(val)):
        return None
    m = re.search(r"[-+]?\d+(?:\.\d+)?", str(val).replace(",", ""))
    if not m:
        return None
    n = float(m.group(0))
    if (lo is not None and n < lo) or (hi is not None and n > hi):
        return None
    return n


def _pairs(val: str, maxn: int) -> List[Tuple[str, float]]:
    out: List[Tuple[str, float]] = []
    if _is_none(val):
        return out
    for part in re.split(r"[;\n]", val):
        if "=" not in part:
            continue
        k, v = part.rsplit("=", 1)
        n = _num(v)
        k = k.strip().strip("-* ")
        if k and n is not None:
            out.append((k, n))
    return out[:maxn]


def normalise_status(text: str) -> str:
    t = (text or "").lower()
    if "complet" in t or "done" in t or "opened" in t:
        return "Completed"
    if "delay" in t or "stall" in t or "behind" in t:
        return "Delayed"
    if "ongoing" in t or "progress" in t or "construct" in t or "underway" in t:
        return "Ongoing"
    if "plan" in t or "propos" in t or "approv" in t:
        return "Planned"
    return "Unknown"


def parse_metrics(block: str) -> Dict[str, Any]:
    m: Dict[str, Any] = {
        "aqi": None, "aqi_scale": "US", "aqi_category": "", "pollutants": {}, "aqi_trend": [],
        "reservoir_pct": None, "renewable_pct": None, "outage_hours": None,
        "projects": [], "milestones": [],
    }
    for raw in (block or "").splitlines():
        line = raw.strip().lstrip("-*\u2022 ").strip()
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        key = re.sub(r"[^A-Z0-9]+", "_", key.strip().upper()).strip("_")
        val = val.strip()
        if key == "AQI_NOW":
            m["aqi"] = _num(val, 0, 500)
        elif key == "AQI_SCALE":
            m["aqi_scale"] = "IN" if val.upper().startswith("IN") else "US"
        elif key == "AQI_CATEGORY":
            m["aqi_category"] = "" if _is_none(val) else val
        elif key == "POLLUTANTS":
            for k, v in _pairs(val, 8):
                name = POLLUTANT_NAMES.get(re.sub(r"[^A-Z0-9.]", "", k.upper()))
                if name and v >= 0:
                    m["pollutants"][name] = v
        elif key == "AQI_TREND":
            m["aqi_trend"] = [(k, v) for k, v in _pairs(val, 8) if 0 <= v <= 500]
        elif key == "RESERVOIR_PERCENT":
            m["reservoir_pct"] = _num(val, 0, 100)
        elif key == "RENEWABLE_PERCENT":
            m["renewable_pct"] = _num(val, 0, 100)
        elif key == "OUTAGE_HOURS_PER_MONTH":
            m["outage_hours"] = _num(val, 0, 744)
        elif key == "PROJECT" and len(m["projects"]) < 6:
            parts = [p.strip() for p in val.split("|")]
            if parts and parts[0] and not _is_none(parts[0]):
                m["projects"].append({
                    "name": parts[0],
                    "status": normalise_status(parts[1]) if len(parts) > 1 else "Unknown",
                    "progress": _num(parts[2], 0, 100) if len(parts) > 2 else None,
                })
        elif key == "MILESTONE" and len(m["milestones"]) < 6:
            parts = [p.strip() for p in val.split("|", 1)]
            if len(parts) == 2 and parts[0] and parts[1] and not _is_none(parts[1]):
                m["milestones"].append((parts[0], parts[1]))
    return m


def split_metrics(text: str) -> Tuple[str, Dict[str, Any]]:
    """Remove the METRICS block from the text and return (remaining_text, parsed_metrics)."""
    m = _METRICS_RE.search(text)
    if m:
        return (text[: m.start()] + text[m.end():]).strip(), parse_metrics(m.group(1))
    o = _METRICS_OPEN_RE.search(text)
    if o:  # closing tag missing
        rest = text[o.end():]
        nxt = _SECTION_RE.search(rest)
        block = rest[: nxt.start()] if nxt else rest
        remaining = text[: o.start()] + (rest[nxt.start():] if nxt else "")
        return remaining.strip(), parse_metrics(block)
    return text, parse_metrics("")


# ---------------------------------------------------------------------------
# Grounding metadata
# ---------------------------------------------------------------------------
def _domain(uri: str) -> str:
    m = re.match(r"https?://([^/]+)", uri or "")
    return m.group(1).replace("www.", "") if m else ""


def extract_grounding_sources(response: Any) -> Dict[str, Any]:
    web: List[Dict[str, str]] = []
    maps: List[Dict[str, str]] = []
    queries: List[str] = []
    seen = set()

    candidates = getattr(response, "candidates", None) or []
    meta = getattr(candidates[0], "grounding_metadata", None) if candidates else None
    if not meta:
        return {"web": web, "maps": maps, "queries": queries}

    queries = [q for q in (getattr(meta, "web_search_queries", None) or []) if isinstance(q, str)]

    for chunk in getattr(meta, "grounding_chunks", None) or []:
        w = getattr(chunk, "web", None)
        if w:
            uri = getattr(w, "uri", None) or ""
            title = getattr(w, "title", None) or _domain(uri) or "Web source"
            if uri and uri not in seen:
                seen.add(uri)
                web.append({"title": title, "uri": uri, "domain": _domain(uri)})
        m = getattr(chunk, "maps", None)
        if m:
            uri = getattr(m, "uri", None) or ""
            title = getattr(m, "title", None) or "Google Maps place"
            pid = getattr(m, "place_id", None) or ""
            key = uri or f"{title}:{pid}"
            if key not in seen:
                seen.add(key)
                maps.append({"title": title, "uri": uri, "place_id": pid})

    return {"web": web, "maps": maps, "queries": list(dict.fromkeys(queries))}


def extract_response_text(response: Any) -> str:
    try:
        text = getattr(response, "text", None)
    except Exception:  # SDK raises if there are no valid parts
        text = None
    if text:
        return text
    candidates = getattr(response, "candidates", None) or []
    if candidates:
        content = getattr(candidates[0], "content", None)
        parts = getattr(content, "parts", None) or []
        return "\n".join(getattr(p, "text", "") for p in parts if getattr(p, "text", None))
    return ""


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------
class CivicError(Exception):
    """An error whose message is safe and helpful to show to the user."""


def friendly_api_error(exc: Exception, model: str) -> str:
    code = getattr(exc, "code", None)
    msg = str(getattr(exc, "message", "") or exc)
    low = msg.lower()
    if code in (400, 401, 403) and ("api key" in low or "api_key" in low or "permission" in low):
        return "Google rejected the API key. Check that GEMINI_API_KEY is correct and has the Gemini API enabled."
    if code == 404:
        return f"The model `{model}` was not found for this key. Pick another model under Advanced settings."
    if code == 429:
        return "The Gemini quota or rate limit was reached. Wait a minute and run the analysis again."
    if code in (500, 502, 503, 504):
        return "The Gemini service is overloaded right now. Try again in a moment."
    return f"Gemini API error ({code}): {msg[:300]}"


# ---------------------------------------------------------------------------
# Gemini call
# ---------------------------------------------------------------------------
def _build_prompt(location_label: str, timeframe_desc: str, lat: Optional[float], lon: Optional[float]) -> str:
    coord_line = (
        f"Resolved coordinates: latitude {lat:.6f}, longitude {lon:.6f}."
        if lat is not None and lon is not None
        else "Coordinates were not pre-resolved: resolve them and output them in the [[COORDS: lat, lon]] tag."
    )
    return (
        "Run a CivicPulse AI assessment.\n"
        f"Target location: {location_label}\n"
        f"{coord_line}\n"
        f"Timeframe: {timeframe_desc}\n"
        f"Today's date: {datetime.now().strftime('%B %d, %Y')}\n\n"
        "Verify conditions with Google Search and Google Maps grounding. Follow the required output format exactly."
    )


def run_civic_analysis(
    api_key: str,
    location_label: str,
    timeframe_desc: str,
    lat: Optional[float],
    lon: Optional[float],
    model: str = DEFAULT_MODEL,
    client: Any = None,
) -> Dict[str, Any]:
    """Call Gemini with Search + Maps grounding; fall back to Search-only; retry transient errors."""
    from google import genai
    from google.genai import types

    client = client or genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=120_000))

    tool_config = None
    if lat is not None and lon is not None:
        tool_config = types.ToolConfig(
            retrieval_config=types.RetrievalConfig(lat_lng=types.LatLng(latitude=lat, longitude=lon))
        )

    def make_config(with_maps: bool) -> Any:
        tools = [types.Tool(google_search=types.GoogleSearch())]
        if with_maps:
            tools.append(types.Tool(google_maps=types.GoogleMaps()))
        return types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.1,
            tools=tools,
            tool_config=tool_config if with_maps else None,
        )

    prompt = _build_prompt(location_label, timeframe_desc, lat, lon)
    notes: List[str] = []
    response = None
    with_maps = True
    attempt = 0
    queue = [model] + [m for m in MODEL_CHOICES if m != model]
    tried: List[str] = []

    while response is None:
        current = queue[0]
        try:
            response = client.models.generate_content(model=current, contents=prompt, config=make_config(with_maps))
            if current != model:
                notes.append("Your first-choice AI model was not available, so a backup model prepared this report.")
                model = current
        except Exception as exc:  # google.genai.errors.APIError and friends
            code = getattr(exc, "code", None)
            if code is None:
                raise
            if code == 404:  # model not served for this key: try the next one
                tried.append(current)
                queue.pop(0)
                if queue:
                    continue
                raise CivicError(
                    "None of these models are available for your key: " + ", ".join(tried)
                    + ". Check your key in Google AI Studio, or set GEMINI_MODEL in .env."
                ) from exc
            if code == 400 and with_maps and "api key" not in str(exc).lower():
                with_maps = False  # Maps + Search combination or Maps itself not accepted
                notes.append("Google Maps details were unavailable for this run, so the report relies on Google Search only.")
                continue
            if code in (429, 500, 502, 503, 504) and attempt < 2:
                attempt += 1
                time.sleep(2 * attempt)
                continue
            raise CivicError(friendly_api_error(exc, current)) from exc

    block = getattr(getattr(response, "prompt_feedback", None), "block_reason", None)
    raw = strip_code_fences(extract_response_text(response))
    if not raw:
        if block:
            raise CivicError(f"The request was blocked by the model ({block}). Try rephrasing the location.")
        raise CivicError("Gemini returned an empty response. Try again, or choose another model in Advanced settings.")

    if "[[INVALID_LOCATION]]" in raw.upper():
        detail = re.sub(r"\[\[INVALID_LOCATION\]\]", "", raw, flags=re.I).strip()
        raise CivicError(f"That location could not be identified. {detail}".strip())

    p_lat, p_lon = parse_coords_from_text(raw)
    body_text, metrics = split_metrics(raw)
    return {
        "location_label": location_label,
        "timeframe": timeframe_desc,
        "model": model,
        "lat": lat if lat is not None else p_lat,
        "lon": lon if lon is not None else p_lon,
        "sections": parse_sections(body_text),
        "metrics": metrics,
        "sources": extract_grounding_sources(response),
        "notes": notes,
        "raw_text": raw,
        "generated_at": datetime.now().strftime("%d %b %Y, %H:%M"),
    }


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
def build_markdown_report(result: Dict[str, Any]) -> str:
    lines = [
        f"# CivicPulse report: {short_label(result['location_label'])}",
        "",
        f"- Location: {result['location_label']}",
        f"- Timeframe: {result['timeframe']}",
        f"- Generated: {result.get('generated_at', '')} with {result.get('model', '')}",
        "",
    ]
    for key, label in SECTION_KEYS:
        sec = result["sections"].get(key, {})
        lines += [f"## {label} ({sec.get('rating', 'UNKNOWN').title()})", ""]
        if sec.get("headline"):
            lines += [f"**{sec['headline']}**", ""]
        if sec.get("advice"):
            lines += [f"> What this means for you: {sec['advice']}", ""]
        lines += [sec.get("body", ""), ""]
    src = result["sources"]
    if src.get("web") or src.get("maps"):
        lines += ["## Sources", ""]
        lines += [f"- [{s['title']}]({s['uri']})" for s in src.get("web", [])]
        lines += [f"- {s['title']} (Google Maps){': ' + s['uri'] if s.get('uri') else ''}" for s in src.get("maps", [])]
    return "\n".join(lines)