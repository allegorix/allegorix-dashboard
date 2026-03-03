"""
shodan_scraper.py — MarineExposure v3 (RIPE + Shodan free host lookup)
────────────────────────────────────────────────────────────────────────
Entirely free approach, zero query credits needed:

  1. Query RIPE Stat API (no auth) → get real IP prefixes for known
     maritime satellite ISPs (Marlink, Telenor Satellite, Inmarsat,
     Iridium, KVH, Speedcast, ViaSat, Cobham).
  2. Sample IPs from each prefix (every 16th host in /24 blocks).
  3. Call Shodan api.host(ip) on each — always FREE with any valid key.
  4. Filter results containing maritime keywords in banners/product fields.
  5. Save to data/shodan_raw.json.

Usage:
  python shodan_scraper.py           # full run
  python shodan_scraper.py --dry-run # list prefixes only, no scanning
"""

import os, sys, json, time, socket, ipaddress, argparse, logging
from pathlib import Path
from datetime import datetime, timezone

try:
    import shodan, requests
    from dotenv import load_dotenv
except ImportError:
    sys.exit("Run: pip install shodan requests python-dotenv")

load_dotenv()
API_KEY     = os.getenv("SHODAN_API_KEY", "")
OUTPUT_PATH = Path(__file__).parent.parent / "data" / "shodan_raw.json"
RIPE_URL    = "https://stat.ripe.net/data/announced-prefixes/data.json?resource={asn}"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("shodan_scraper")

# ── Maritime satellite ISP autonomous system numbers ──────────────────────────
MARITIME_ISPS = [
    ("Marlink",            "AS12816"),
    ("Marlink2",           "AS43174"),
    ("Telenor Satellite",  "AS6882"),
    ("Inmarsat",           "AS5413"),
    ("Iridium",            "AS22753"),
    ("KVH Industries",     "AS32329"),
    ("Speedcast",          "AS38195"),
    ("Cobham SATCOM",      "AS43540"),
    ("ViaSat Maritime",    "AS21750"),
    ("SES Networks",       "AS12068"),
    ("Intellian",          "AS393565"),
    ("Global Eagle",       "AS4324"),
]

MARITIME_KEYWORDS = [
    "furuno", "sailor", "kvh", "iridium", "ecdis", "vsat",
    "jrc", "transas", "ais class", "openport", "danelec",
    "trimble", "vdr", "navtex", "kongsberg", "tracphone",
    "marlink", "inmarsat", "fleet xpress", "vessel", "maritime",
    "shipboard", "cobham", "intellian", "nmea", "gnss",
]

def is_maritime(text: str) -> bool:
    t = (text or "").lower()
    return any(kw in t for kw in MARITIME_KEYWORDS)

# ── RIPE Stat — get all announced IPv4 prefixes for an ASN ───────────────────
def get_prefixes(asn: str) -> list:
    try:
        r = requests.get(RIPE_URL.format(asn=asn), timeout=8)
        if r.status_code != 200:
            return []
        data = r.json()
        prefixes = []
        for entry in data.get("data", {}).get("prefixes", []):
            prefix = entry.get("prefix", "")
            if ":" in prefix:   # skip IPv6
                continue
            try:
                net = ipaddress.ip_network(prefix, strict=False)
                if net.prefixlen >= 8:  # skip huge ranges (< /8)
                    prefixes.append(net)
            except ValueError:
                pass
        return prefixes
    except Exception as e:
        log.debug("RIPE query failed for %s: %s", asn, e)
        return []

# ── Sample IPs from a network (every 16th host in each /24) ──────────────────
def sample_ips(network: ipaddress.IPv4Network, max_ips: int = 12) -> list:
    ips = []
    # Get /24 subnets within this network
    try:
        subnets = list(network.subnets(new_prefix=min(24, network.prefixlen)))
    except Exception:
        subnets = [network]
    for subnet in subnets[:max_ips]:
        hosts = list(subnet.hosts())
        # Pick IP at offsets 1, 16, 32, 64 to avoid routers (.1) only
        for offset in [1, 10, 25, 50]:
            if offset < len(hosts):
                ips.append(str(hosts[offset]))
        if len(ips) >= max_ips:
            break
    return ips[:max_ips]

# ── Shodan host lookup (always free, no query credits) ────────────────────────
def build_record(ip, host, cat):
    for svc in host.get("data", [])[:3]:  # look at up to 3 services per IP
        banner  = svc.get("data", "") or ""
        product = svc.get("product", "") or ""
        combined = banner + " " + product
        if is_maritime(combined):
            return {
                "category":    cat,
                "query":       f"RIPE ASN {cat}",
                "ip":          ip,
                "port":        svc.get("port"),
                "transport":   svc.get("transport", "tcp"),
                "timestamp":   svc.get("timestamp"),
                "org":         host.get("org"),
                "isp":         host.get("isp"),
                "country":     host.get("country_name"),
                "country_code":host.get("country_code"),
                "lat":         host.get("latitude"),
                "lon":         host.get("longitude"),
                "hostnames":   host.get("hostnames", []),
                "domains":     host.get("domains", []),
                "data":        banner[:500],
                "product":     product,
                "version":     svc.get("version"),
                "os":          svc.get("os"),
                "vulns":       list((svc.get("vulns") or {}).keys()),
                "http_title":  (svc.get("http") or {}).get("title"),
            }
    return None

def scan_ips(api, ips, isp_name):
    results = []
    for ip in ips:
        try:
            host = api.host(ip)
            rec = build_record(ip, host, isp_name)
            if rec:
                log.info("  ✓ Maritime hit: %s — %s", ip, host.get("org"))
                results.append(rec)
        except shodan.APIError as e:
            if "No information" not in str(e):
                log.debug("  %s: %s", ip, e)
        time.sleep(0.2)
    return results

# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-ips", type=int, default=10,
                    help="Max IPs to sample per ISP prefix (default: 10)")
    args = ap.parse_args()

    if not API_KEY:
        sys.exit("No SHODAN_API_KEY in .env")

    api = shodan.Shodan(API_KEY)
    try:
        info = api.info()
        log.info("Shodan: plan=%s credits=%s", info.get("plan"), info.get("query_credits"))
    except Exception as e:
        sys.exit(f"Shodan API error: {e}")

    log.info("Step 1/3 — Fetching IP ranges from RIPE Stat (free, no auth)…")
    all_ips = []
    for isp_name, asn in MARITIME_ISPS:
        prefixes = get_prefixes(asn)
        if not prefixes:
            log.info("  %s (%s): no prefixes found", isp_name, asn)
            continue
        log.info("  %s (%s): %d prefixes", isp_name, asn, len(prefixes))
        isp_ips = []
        for net in prefixes[:4]:  # limit to 4 prefixes per ISP
            isp_ips.extend(sample_ips(net, args.max_ips))
        all_ips.append((isp_name, asn, isp_ips[:40]))

    total_ips = sum(len(ips) for _, _, ips in all_ips)
    log.info("Total IPs to probe: %d across %d ISPs", total_ips, len(all_ips))

    if args.dry_run:
        for isp, asn, ips in all_ips:
            log.info("[DRY] %s (%s): %s", isp, asn, ips[:4])
        return

    log.info("Step 2/3 — Shodan host lookups (free api.host())…")
    results = []
    for isp_name, asn, ips in all_ips:
        log.info("Scanning %s (%d IPs)…", isp_name, len(ips))
        hits = scan_ips(api, ips, isp_name)
        results.extend(hits)
        log.info("  → %d maritime hits", len(hits))

    log.info("Step 3/3 — Saving %d records…", len(results))
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w") as f:
        json.dump({
            "scraped_at":    datetime.now(timezone.utc).isoformat(),
            "mode":          "RIPE_SHODAN_HOST_LOOKUP",
            "total_records": len(results),
            "records":       results,
        }, f, indent=2)

    log.info("Done → %s", OUTPUT_PATH)
    if not results:
        log.warning("No maritime hits found. These IPs may be infrastructure-only "
                    "(routers/gateways) rather than end terminal equipment. "
                    "Try increasing --max-ips or run with different ISP ASNs.")

if __name__ == "__main__":
    main()
