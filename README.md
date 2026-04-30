# AODB Flight Performance Dashboard

Live flight performance analytics for **JFK · LGA · EWR** (PANYNJ airports) built on SITA FlightStatus Global API data.

## What It Does

- Fetches live departures and arrivals for all three New York-area airports from the SITA FIDS API
- Stores flight data locally as CSV
- Runs a **Streamlit dashboard** with 6 tabs: Live Board, Overview, Airport, Airline, Terminal, Routes
- Exports a **Power BI-ready CSV** for Power BI Desktop import

## Project Structure

```
├── dashboards/
│   └── app.py               # Streamlit dashboard (offline, reads from data/)
├── scripts/
│   ├── discover.py          # Databricks workspace discovery (requires VPN)
│   └── download.py          # Databricks table download (requires VPN)
├── data/
│   ├── flights_latest.csv   # Latest SITA API pull (534 flights)
│   └── flights_powerbi.csv  # Power BI-optimised version (clean types, measures)
└── README.md
```

## Quick Start

### 1. Install dependencies

```bash
pip3 install streamlit plotly pandas pyarrow databricks-sdk
```

### 2. Set up SITA credentials

```bash
mkdir -p ~/.sita
cat > ~/.sita/.env << EOF
SITA_CONSUMER_KEY=your_key_here
SITA_CONSUMER_SECRET=your_secret_here
EOF
```

### 3. Fetch fresh flight data

```python
python3 - << 'EOF'
import json, base64, urllib.request, csv, os
from datetime import datetime, timezone

KEY    = os.environ["SITA_CONSUMER_KEY"]
SECRET = os.environ["SITA_CONSUMER_SECRET"]
BASE   = "https://sitaopen.api.aero"

creds = base64.b64encode(f"{KEY}:{SECRET}".encode()).decode()
req   = urllib.request.Request(f"{BASE}/fids/oauth/token",
                               headers={"Authorization": f"Basic {creds}"})
token = json.loads(urllib.request.urlopen(req, timeout=15).read())["access_token"]

rows = []
for airport in ["jfk", "lga", "ewr"]:
    for adi, ftype in [("D", "departures"), ("A", "arrivals")]:
        req = urllib.request.Request(
            f"{BASE}/fids/v1/{airport}/{ftype}?adi={adi}",
            headers={"Authorization": f"Bearer {token}"}
        )
        for r in json.loads(urllib.request.urlopen(req, timeout=15).read()).get("flightRecords", []):
            r["airport"] = airport.upper()
            r["flight_type"] = ftype
            rows.append(r)

keys = list(rows[0].keys())
with open("data/flights_latest.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        flat = {k: ("|".join(map(str,v)) if isinstance(v,list) else v) for k,v in r.items()}
        w.writerow(flat)
print(f"Fetched {len(rows)} flights")
EOF
```

### 4. Run the dashboard

```bash
streamlit run dashboards/app.py
```

Open **http://localhost:8501**

## Dashboard Tabs

| Tab | Content |
|-----|---------|
| 🖥️ Live Board | FIDS-style departure/arrival board, colour-coded by status |
| 📊 Overview | KPI cards, on-time donut, delay-by-hour, weather breakdown, delay distribution |
| 🏢 Airport | On-time rate and avg delay per airport, dep vs arr volume |
| ✈️ Airline | On-time ranking, volume vs performance scatter (bubble = delays) |
| 🚪 Terminal | On-time by terminal, heatmap Terminal × Hour |
| 🗺️ Routes | Top routes bar, treemap by country, Airline × Destination heatmap |

## Power BI Import

Import `data/flights_powerbi.csv` into Power BI Desktop.

Add these DAX measures:

```dax
Total Flights   = COUNTROWS(flights_powerbi)
On-Time Rate    = DIVIDE(SUM(flights_powerbi[on_time_flag]), COUNTROWS(flights_powerbi))
Avg Delay (min) = CALCULATE(AVERAGE(flights_powerbi[delay_mins]), flights_powerbi[delay_mins] > 0)
Delayed Flights = SUM(flights_powerbi[delayed_flag])
```

## Data Sources

| Source | Data |
|--------|------|
| [SITA FlightStatus Global API](https://www.developer.aero) | Live departures & arrivals — JFK, LGA, EWR |
| Azure Databricks (`uc_jfk.de_workbench`) | Historical SITA AODB data (VPN required) |

## SITA API Endpoints

```
Token:       POST https://sitaopen.api.aero/fids/oauth/token
Departures:  GET  https://sitaopen.api.aero/fids/v1/{airport}/departures?adi=D
Arrivals:    GET  https://sitaopen.api.aero/fids/v1/{airport}/arrivals?adi=A
```

Token expires every 60 minutes. Airport codes are lowercase (`jfk`, `lga`, `ewr`).
