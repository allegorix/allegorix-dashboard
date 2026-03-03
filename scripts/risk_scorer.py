"""
risk_scorer.py — MarineExposure
Reads correlated.json and computes a risk score (0–100) per vessel.

Usage:
  python risk_scorer.py                  # full scoring pipeline
  python risk_scorer.py --test           # unit-test against fixture data
  python risk_scorer.py --input path    # custom input file

Output: data/scored.json
"""

import sys
import json
import logging
import argparse
from pathlib import Path
from datetime import datetime, timezone, date

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("risk_scorer")

INPUT_PATH  = Path(__file__).parent.parent / "data" / "correlated.json"
OUTPUT_PATH = Path(__file__).parent.parent / "data" / "scored.json"

# ── Scoring Weights ──────────────────────────────────────────────────────────
TYPE_WEIGHTS = {
    "ECDIS":                40,
    "VDR":                  35,
    "VSAT":                 30,
    "Satellite Comms":      28,
    "AIS Transponder":      25,
    "Radar":                20,
    "GPS/GNSS":             18,
    "Weather System":        8,
    "Entertainment/IPTV":    5,
    "Scientific Instrument": 6,
}

PROTOCOL_WEIGHTS = {
    "Telnet":   15,
    "HTTP":     10,
    "SSH":       7,
    "NMEA/TCP":  7,
    "RTSP":      5,
    "HTTPS":     3,
    "TCP":       5,
}

CATEGORY_KEYWORDS = {
    "ECDIS":            ["ecdis", "furuno fea", "navi-sailor", "jan-901", "jan-721", "jan-711"],
    "VSAT":             ["sailor 900", "sailor 800", "sailor 500", "kvh v", "tracphone", "vsat"],
    "Satellite Comms":  ["iridium", "openport", "inmarsat", "bgan", "fleetbroadband"],
    "AIS Transponder":  ["ais class", "fa-170", "fa-150", "jhs-183", "jhs-200", "nmea"],
    "VDR":              ["vr-3000", "vr-7000", "danelec", "voyage data recorder", "dm100"],
    "Radar":            ["far-2228", "far-2117", "radar system", "marine radar"],
    "GPS/GNSS":         ["trimble gps", "gnss", "marine navigator"],
}

def infer_system_type(banner: str) -> str:
    banner_lower = banner.lower()
    for stype, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in banner_lower for kw in keywords):
            return stype
    return "Unknown"

def infer_protocol(port: int, transport: str, banner: str) -> str:
    b = banner.lower()
    if "login:" in b or "telnet" in b: return "Telnet"
    if "ssh-" in b: return "SSH"
    if "http" in b and port in (80, 8080): return "HTTP"
    if "http" in b: return "HTTPS"
    if "nmea" in b or port == 10110: return "NMEA/TCP"
    return transport.upper() if transport else "TCP"

def score_vessel_systems(systems: list) -> float:
    score = 0.0
    for s in systems:
        score += TYPE_WEIGHTS.get(s["type"], 8)
        score += PROTOCOL_WEIGHTS.get(s["protocol"], 4)

        # Days exposed penalty
        if s.get("first_seen"):
            try:
                first = date.fromisoformat(s["first_seen"])
                days = (date.today() - first).days
                if days > 365:   score += 10
                elif days > 180: score += 5
                elif days > 90:  score += 2
            except ValueError:
                pass

    # Multiple-systems multiplier
    n = len(systems)
    if n >= 4: score *= 1.35
    elif n == 3: score *= 1.25
    elif n == 2: score *= 1.10

    return min(100.0, round(score))

def level_for_score(score: float) -> str:
    if score >= 80: return "CRITICAL"
    if score >= 60: return "HIGH"
    if score >= 40: return "MEDIUM"
    return "LOW"

def score_records(records: list) -> list:
    vessels: dict = {}

    for rec in records:
        mmsi = rec.get("mmsi")
        if not mmsi:
            continue

        shodan = rec.get("shodan", {})
        ais    = rec.get("ais", {})

        stype    = infer_system_type(shodan.get("data", ""))
        protocol = infer_protocol(shodan.get("port", 0), shodan.get("transport", "tcp"), shodan.get("data", ""))

        sys_rec = {
            "type":       stype,
            "protocol":   protocol,
            "ip":         shodan.get("ip"),
            "port":       shodan.get("port"),
            "banner":     (shodan.get("data", "") or "")[:120],
            "country":    shodan.get("country"),
            "first_seen": (shodan.get("timestamp", "") or "")[:10],
            "last_seen":  (shodan.get("timestamp", "") or "")[:10],
            "vulns":      shodan.get("vulns", []),
        }

        if mmsi not in vessels:
            vessels[mmsi] = {
                "mmsi": mmsi,
                "vessel_name": ais.get("NAME") or shodan.get("org") or "Unknown",
                "flag": shodan.get("country") or ais.get("FLAG", "Unknown"),
                "vessel_type": ais.get("SHIPTYPE", "Unknown"),
                "lat":  ais.get("LAT"),
                "lon":  ais.get("LON"),
                "destination": ais.get("DESTINATION"),
                "last_ais_update": ais.get("TIME"),
                "exposed_systems": [],
            }
        vessels[mmsi]["exposed_systems"].append(sys_rec)

    # Compute score per vessel
    scored = []
    for mmsi, v in vessels.items():
        score = score_vessel_systems(v["exposed_systems"])
        v["risk_score"] = score
        v["risk_level"] = level_for_score(score)
        scored.append(v)

    scored.sort(key=lambda x: x["risk_score"], reverse=True)
    return scored

# ── Unit Tests ───────────────────────────────────────────────────────────────
FIXTURES = [
    # (description, systems, expected_level)
    ("ECDIS + VSAT + Telnet → CRITICAL", [
        {"type": "ECDIS", "protocol": "HTTPS", "first_seen": "2025-01-01"},
        {"type": "VSAT", "protocol": "Telnet", "first_seen": "2025-01-01"},
    ], "CRITICAL"),
    ("Single GPS → LOW", [
        {"type": "GPS/GNSS", "protocol": "HTTP", "first_seen": "2026-02-01"},
    ], "LOW"),
    ("3x AIS transponders → HIGH", [
        {"type": "AIS Transponder", "protocol": "NMEA/TCP", "first_seen": "2025-06-01"},
        {"type": "AIS Transponder", "protocol": "NMEA/TCP", "first_seen": "2025-07-01"},
        {"type": "AIS Transponder", "protocol": "NMEA/TCP", "first_seen": "2025-08-01"},
    ], "HIGH"),
]

def run_tests():
    log.info("Running unit tests…")
    passed = 0
    for desc, systems, expected in FIXTURES:
        score = score_vessel_systems(systems)
        actual = level_for_score(score)
        ok = actual == expected
        status = "PASS" if ok else "FAIL"
        log.info("[%s] %s — score=%d level=%s (expected=%s)", status, desc, score, actual, expected)
        if ok: passed += 1
    log.info("%d/%d tests passed", passed, len(FIXTURES))
    return passed == len(FIXTURES)

def main():
    parser = argparse.ArgumentParser(description="MarineExposure Risk Scorer")
    parser.add_argument("--test", action="store_true", help="Run unit tests")
    parser.add_argument("--input", type=str, default=str(INPUT_PATH), help="Input correlated.json path")
    args = parser.parse_args()

    if args.test:
        ok = run_tests()
        sys.exit(0 if ok else 1)

    input_path = Path(args.input)
    if not input_path.exists():
        log.error("Input file not found: %s", input_path)
        log.error("Run ais_correlator.py first, or use --input with a custom path.")
        sys.exit(1)

    with open(input_path) as f:
        data = json.load(f)

    records = data.get("records", [])
    log.info("Scoring %d correlated records…", len(records))

    scored = score_records(records)
    log.info("Scored %d unique vessels", len(scored))

    output = {
        "scored_at": datetime.now(timezone.utc).isoformat(),
        "total_vessels": len(scored),
        "critical": sum(1 for v in scored if v["risk_level"] == "CRITICAL"),
        "high":     sum(1 for v in scored if v["risk_level"] == "HIGH"),
        "medium":   sum(1 for v in scored if v["risk_level"] == "MEDIUM"),
        "low":      sum(1 for v in scored if v["risk_level"] == "LOW"),
        "vessels": scored,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w") as f:
        json.dump(output, f, indent=2)
    log.info("Saved to %s", OUTPUT_PATH)

if __name__ == "__main__":
    main()
