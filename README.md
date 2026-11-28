# CivicPulse

CivicPulse is a plain-language dashboard for any place. Pick a city, neighbourhood or landmark, and it shows how its air quality, water supply, electricity, city projects and long-term plans are doing, with the sources behind each finding.

Reports are prepared by Gemini, grounded in Google Search and Google Maps, and are written for ordinary residents rather than experts.

## Features

- **Place search** by name, or by latitude and longitude.
- **Three time views**: right now, past years (a chosen range), and official future plans for the next 15 years.
- **Air quality**: AQI gauge (US or India CPCB scale), main pollutants compared with WHO 2021 guidelines, and a trend chart.
- **Water and power**: reservoir level, renewable electricity share and power-cut hours.
- **Projects and outlook**: project status with progress bars, and a milestone timeline.
- **Sources tab** listing the web pages and Google Maps places the AI read, and the searches it ran.
- **Download** the full report as Markdown.

## Project structure

```
civicpulse/
├── app.py                  # Streamlit layout, charts and page flow
├── civic_ui.py             # Theme (CSS) and HTML card builders
├── civic_core.py           # Gemini calls, grounding, parsing, geocoding (no UI code)
├── requirements.txt        # Python dependencies
├── .streamlit/config.toml  # Dark theme and server settings
└── .gitignore              # Keeps keys and caches out of git
```

`civic_core.py` and `civic_ui.py` have no Streamlit imports, so they can be unit-tested on their own.

## Requirements

- Python 3.10 or newer
- A Google AI Studio API key with the Gemini API enabled

## Setup

1. Clone the repository and enter the folder:

   ```bash
   git clone <your-repo-url> civicpulse
   cd civicpulse
   ```

2. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   ```

3. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Add your API key. Create a file named `.env` in the project folder:

   ```
   GEMINI_API_KEY=your-key-here
   # Optional: choose a default model
   # GEMINI_MODEL=gemini-3.8-flash
   ```

   You can also paste the key into the app's sidebar each time. Never commit `.env` to git. It is
