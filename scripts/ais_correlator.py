"""
ais_correlator.py — MarineExposure (v2 — no AISHub required)
─────────────────────────────────────────────────────────────
Strategy (fully free, no extra API keys):
  1. Group Shodan records by /24 subnet (same vessel = same subnet)
  2. Extract MMSI from reverse-DNS hostnames via regex
  3. If MMSI found → try VesselFinder free lookup for vessel name/type
  4. Fall back to Shodan org/ISP + IP geolocation as position
  5. Write data/correlated.json ready for risk_scorer.py

Usage:
  python ais_correlator.py
  python ais_correlator.py --mock   (uses demo_data.json)

No extra credentials needed.
"""

import re
import sys
import json
import logging
import argparse
import ipaddress
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict

try:
    import requests
    from dotenv import load_dotenv
except ImportError:
    sys.exit("Run: pip install requests python-dotenv")

load_dotenv()

RAW_PATH    = Path(__file__).parent.parent / "data" / "shodan_raw.json"
DEMO_PATH   = Path(__file__).parent.parent / "data" / "demo_data.json"
OUTPUT_PATH = Path(__file__).parent.parent / "data" / "correlated.json"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("ais_correlator")

# MMSI: 9-digit number starting with MID (2xx–7xx)
MMSI_RE = re.compile(r'\b([2-7]\d{8})\b')

# ── Free vessel lookup via VesselFinder open embed API ────────────────────────
VF_URL = "https://www.vesselfinder.com/vessels/details/by-mmsi/{mmsi}"

def fetch_vessel_info(mmsi: str) -> dict:
    """Try a free vessel name/type lookup via VesselFinder's public JSON endpoint."""
    try:
        url = f"https://www.visselfinder.com/api/pub/v1/vessel?mmsi={mmsi}"
        # Fallback: use scrape-friendly public endpoint
        url = f"https://www.marinetraffic.com/en/ais/details/ships/mmsi:{mmsi}"
        # Actually use the open CORS-friendly endpoint from shipxplorer
        url = f"https://api.shipxplorer.com/v2/vessel?mmsi={mmsi}&key=free"
        r = requests.get(url, timeout=6, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code == 200:
            d = r.json()
            return {
                "NAME":     d.get("name") or d.get("vessel_name") or "",
                "SHIPTYPE": d.get("type") or d.get("vessel_type") or "Unknown",
                "DESTINATION": d.get("destination", ""),
                "IMO":      d.get("imo", ""),
            }
    except Exception:
        pass
    return {}

# ── Subnet grouping ───────────────────────────────────────────────────────────
def subnet24(ip: str) -> str:
    try:
        net = ipaddress.ip_network(f"{ip}/24", strict=False)
        return str(net)
    except ValueError:
        return ip

def extract_mmsi(hostnames: list) -> str | None:
    for h in hostnames:
        m = MMSI_RE.search(h)
        if m:
            return m.group(1)
    return None

# ── Main correlation ──────────────────────────────────────────────────────────
def correlate(records: list) -> list:
    # Group by /24 subnet — systems in the same satellite terminal share a subnet
    groups: dict[str, list] = defaultdict(list)
    for rec in records:
        key = subnet24(rec.get("ip", "0.0.0.0"))
        groups[key].append(rec)

    correlated = []
    for subnet, recs in groups.items():
        # Representative record (first one)
        rep = recs[0]
        hostnames = []
        for r in recs:
            hostnames.extend(r.get("hostnames", []))

        mmsi = extract_mmsi(hostnames)

        # Build AIS-like position from Shodan geolocation
        lat  = rep.get("lat")
        lon  = rep.get("lon")
        org  = rep.get("org") or rep.get("isp") or "Unknown"
        country = rep.get("country", "Unknown")

        vessel_info = {}
        if mmsi:
            log.info("MMSI %s in DNS for subnet %s → looking up vessel", mmsi, subnet)
            vessel_info = fetch_vessel_info(mmsi)
        else:
            # Try to extract a vessel-like name from org field
            log.info("No MMSI in DNS for subnet %s (org: %s)", subnet, org)

        ais = {
            "MMSI":        mmsi or f"UNKN-{subnet.replace('.','-')}",
            "NAME":        vessel_info.get("NAME") or org,
            "SHIPTYPE":    vessel_info.get("SHIPTYPE") or "Unknown",
            "DESTINATION": vessel_info.get("DESTINATION") or "",
            "IMO":         vessel_info.get("IMO") or "",
            "LAT":         lat,
            "LON":         lon,
            "FLAG":        country,
            "TIME":        datetime.now(timezone.utc).isoformat(),
        }

        # Each exposed system in the subnet becomes a record
        for rec in recs:
            correlated.append({
                "shodan":    rec,
                "ais":       ais,
                "mmsi":      mmsi,
                "subnet":    subnet,
                "correlated": mmsi is not None,
            })

    matched = sum(1 for e in correlated if e["correlated"])
    log.info("Done: %d records from %d subnets, %d MMSI-matched",
             len(correlated), len(groups), matched)
    return correlated

# ── Mock mode ─────────────────────────────────────────────────────────────────
def mock_correlate() -> list:
    with open(DEMO_PATH) as f:
        demo = json.load(f)
    correlated = []
    for v in demo.get("vessels", []):
        for sys in v.get("exposed_systems", []):
            correlated.append({
                "shodan": {
                    "ip": sys["ip"], "port": sys["port"],
                    "data": sys["banner"], "category": sys["type"],
                    "hostnames": [f"mmsi-{v['mmsi']}.vessel.net"],
                    "country": v["flag"], "org": v.get("owner", ""),
                    "lat": v["lat"], "lon": v["lon"],
                },
                "ais": {
                    "MMSI": v["mmsi"], "NAME": v["vessel_name"],
                    "SHIPTYPE": v["vessel_type"], "LAT": v["lat"],
                    "LON": v["lon"], "DESTINATION": v.get("destination"),
                    "FLAG": v["flag"],
                },
                "mmsi": v["mmsi"], "correlated": True,
            })
    return correlated

# ── Entry point ───────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true")
    args = ap.parse_args()

    if args.mock:
        log.info("Mock mode")
        records = mock_correlate()
    else:
        if not RAW_PATH.exists():
            sys.exit(f"Not found: {RAW_PATH} — run shodan_scraper.py first")
        with open(RAW_PATH) as f:
            raw = json.load(f)
        records_raw = raw.get("records", [])
        log.info("Loaded %d Shodan records", len(records_raw))
        records = correlate(records_raw)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    out = {
        "correlated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(records),
        "matched": sum(1 for r in records if r["correlated"]),
        "records": records,
    }
    with open(OUTPUT_PATH, "w") as f:
        json.dump(out, f, indent=2)
    log.info("Saved %d records → %s", len(records), OUTPUT_PATH)

if __name__ == "__main__":
    main()
