# MarineExposure

**AIS + Shodan OSINT Maritime Cyber Risk Dashboard**

A real-time intelligence dashboard that aggregates Shodan-discovered OT exposures and satellite terminal vulnerabilities with AIS vessel positions, producing a per-vessel risk score for ship owners, P&I clubs, and maritime lawyers.

---

## Quick Start (Demo Mode)

```bash
cd marine-exposure
python3 -m http.server 8090
# Open http://localhost:8090
```

No API keys needed — a realistic dataset of 32 vessels is pre-loaded.

---

## Project Structure

```
marine-exposure/
├── index.html          # Dashboard UI
├── styles.css          # Dark maritime theme
├── app.js              # App orchestrator
├── map.js              # Leaflet.js world map
├── risk.js             # Risk scoring engine
├── charts.js           # Chart.js panels
├── data.js             # Data loader & filters
├── data/
│   ├── demo_data.json      # Pre-loaded vessel data (frontend)
│   └── shodan_signatures.json  # Shodan search strings
└── scripts/
    ├── shodan_scraper.py   # Step 1: Shodan queries
    ├── ais_correlator.py   # Step 2: AIS correlation
    ├── risk_scorer.py      # Step 3: Risk scoring
    ├── export_json.py      # Step 4: Export to frontend
    └── requirements.txt
```

---

## Live Data Pipeline

### Setup

```bash
cd scripts
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your API keys
```

### `.env` file

```
SHODAN_API_KEY=your_shodan_api_key_here
AISHUB_USERNAME=your_aishub_username_here
```

Get free keys:
- **Shodan** → https://account.shodan.io
- **AISHub** → https://www.aishub.net/join-us (free registration)

### Run the pipeline

```bash
# Step 1: Query Shodan for maritime banners
python shodan_scraper.py

# Step 2: Correlate IPs with AIS vessel data
python ais_correlator.py

# Step 3: Compute risk scores per vessel
python risk_scorer.py

# Step 4: Export to frontend-compatible JSON
python export_json.py

# Step 5: Refresh the dashboard
```

### Dry run (no API key needed)

```bash
python shodan_scraper.py --dry-run
python risk_scorer.py --test
python ais_correlator.py --mock
```

---

## Key Maritime Shodan Queries

| System | Query |
|--------|-------|
| Furuno ECDIS | `Furuno ECDIS` |
| SAILOR 900 VSAT | `SAILOR 900 VSAT` |
| KVH TracPhone | `KVH TracPhone` |
| Iridium OpenPort | `Iridium OpenPort` |
| JRC ECDIS | `JRC JAN-901M` |
| Open AIS Feed | `port:10110 NMEA` |

---

## Risk Score Methodology

| Score | Level | Criteria |
|-------|-------|----------|
| 80–100 | 🔴 CRITICAL | ECDIS/VDR exposed, or 3+ systems, or Telnet auth |
| 60–79 | 🟠 HIGH | VSAT/Satellite Comms or AIS transponder exposed |
| 40–59 | 🟡 MEDIUM | GPS/GNSS or single low-criticality system |
| 0–39 | 🟢 LOW | Weather/ancillary systems only |

Based on IMO MSC-FAL.1/Circ.3 maritime cyber risk management guidelines.

---

## Deployment (GitHub Pages)

```bash
git init && git add . && git commit -m "initial"
git remote add origin https://github.com/YOUR_USER/marine-exposure.git
git push -u origin main
# Enable GitHub Pages → main branch → root
```

> ⚠️ Do not commit `.env` or any file containing real API keys.

---

## Free Data Sources

- **Shodan** https://shodan.io — OT/satellite terminal discovery
- **AISHub** https://www.aishub.net — Global AIS vessel positions
- **aisstream.io** https://aisstream.io — AIS WebSocket stream
- **VesselFinder** https://www.vesselfinder.com — AIS lookup by MMSI

---

## Legal Notice

This tool uses only publicly available data from Shodan's search index and public AIS broadcasts. No unauthorized access to any system is performed. Use responsibly and in accordance with applicable laws.
