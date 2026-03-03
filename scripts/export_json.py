"""
export_json.py — MarineExposure
Converts data/scored.json → data/demo_data.json format for the frontend.
Run this after risk_scorer.py to update the dashboard with real data.

Usage:
  python export_json.py
  python export_json.py --input data/scored.json --output data/demo_data.json
"""

import sys
import json
import logging
import argparse
from pathlib import Path
from datetime import datetime, timezone

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("export_json")

DEFAULT_INPUT  = Path(__file__).parent.parent / "data" / "scored.json"
DEFAULT_OUTPUT = Path(__file__).parent.parent / "data" / "demo_data.json"

FLAG_MAP = {
    "Panama": "PA", "Liberia": "LR", "Marshall Islands": "MH",
    "Bahamas": "BS", "Malta": "MT", "Singapore": "SG",
    "Hong Kong": "HK", "Cyprus": "CY", "Greece": "GR",
    "UK": "GB", "Norway": "NO", "Germany": "DE",
    "Italy": "IT", "Japan": "JP", "South Korea": "KR",
    "India": "IN", "Vietnam": "VN", "Australia": "AU",
    "New Zealand": "NZ", "Egypt": "EG", "Taiwan": "TW",
    "USA": "US", "Djibouti": "DJ", "Portugal": "PT",
    "Antigua": "AG",
}

def transform_vessel(v: dict) -> dict:
    """Map scored.json vessel format → frontend demo_data.json format."""
    systems = []
    for s in v.get("exposed_systems", []):
        systems.append({
            "type":       s.get("type", "Unknown"),
            "vendor":     s.get("vendor") or extract_vendor(s.get("banner", "")),
            "model":      s.get("model") or "",
            "ip":         s.get("ip", "0.0.0.0"),
            "port":       s.get("port", 0),
            "protocol":   s.get("protocol", "TCP"),
            "banner":     s.get("banner", ""),
            "first_seen": s.get("first_seen", ""),
            "last_seen":  s.get("last_seen", ""),
            "shodan_link": "https://shodan.io",
            "vulns":      s.get("vulns", []),
        })

    return {
        "mmsi":             v.get("mmsi", ""),
        "vessel_name":      v.get("vessel_name", "Unknown"),
        "flag":             v.get("flag", "Unknown"),
        "vessel_type":      v.get("vessel_type", "General Cargo"),
        "lat":              v.get("lat"),
        "lon":              v.get("lon"),
        "destination":      v.get("destination"),
        "risk_score":       v.get("risk_score", 0),
        "risk_level":       v.get("risk_level", "LOW"),
        "imo":              v.get("imo"),
        "owner":            v.get("owner"),
        "gross_tonnage":    v.get("gross_tonnage"),
        "last_ais_update":  v.get("last_ais_update"),
        "exposed_systems":  systems,
    }

def extract_vendor(banner: str) -> str:
    banner_lower = banner.lower()
    if "furuno" in banner_lower:  return "Furuno"
    if "sailor" in banner_lower:  return "Cobham SAILOR"
    if "kvh" in banner_lower:     return "KVH"
    if "iridium" in banner_lower: return "Iridium"
    if "jrc" in banner_lower:     return "JRC"
    if "transas" in banner_lower: return "Transas"
    if "kongsberg" in banner_lower: return "Kongsberg"
    if "trimble" in banner_lower: return "Trimble"
    if "danelec" in banner_lower: return "Danelec"
    return "Unknown"

def main():
    parser = argparse.ArgumentParser(description="MarineExposure JSON Exporter")
    parser.add_argument("--input",  default=str(DEFAULT_INPUT),  help="Path to scored.json")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Output path (demo_data.json)")
    args = parser.parse_args()

    input_path  = Path(args.input)
    output_path = Path(args.output)

    if not input_path.exists():
        log.error("Input file not found: %s — run risk_scorer.py first", input_path)
        sys.exit(1)

    with open(input_path) as f:
        scored = json.load(f)

    vessels = scored.get("vessels", [])
    log.info("Transforming %d vessels…", len(vessels))

    transformed = [transform_vessel(v) for v in vessels]

    # Preserve existing timeline from current demo_data if it exists
    timeline = []
    if output_path.exists():
        try:
            with open(output_path) as f:
                existing = json.load(f)
            timeline = existing.get("exposure_timeline", [])
        except Exception:
            pass

    output = {
        "generated": datetime.now(timezone.utc).isoformat(),
        "total_vessels": len(transformed),
        "vessels": transformed,
        "exposure_timeline": timeline,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    log.info("Exported %d vessels to %s", len(transformed), output_path)
    log.info("Summary | CRITICAL: %d  HIGH: %d  MEDIUM: %d  LOW: %d",
             sum(1 for v in transformed if v["risk_level"] == "CRITICAL"),
             sum(1 for v in transformed if v["risk_level"] == "HIGH"),
             sum(1 for v in transformed if v["risk_level"] == "MEDIUM"),
             sum(1 for v in transformed if v["risk_level"] == "LOW"))

if __name__ == "__main__":
    main()
