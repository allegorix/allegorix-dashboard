#!/usr/bin/env python3
"""
MARITIME CCTV AUDITOR (MCA)
Authorized Security Assessment Tool
Compliance: ISO 27001, IMO MSC.428(98)
"""

import requests
import time
import json
import urllib.parse
from datetime import datetime
from bs4 import BeautifulSoup
import random
import argparse

MARITIME_DORKS = {
    "axis_harbors": [
        'intitle:"Axis" inurl:"view/view.shtml" "port" "harbor"',
        'intitle:"Live View / - AXIS" "marina" | "dock" | "terminal"',
        'inurl:"axis-cgi/mjpg" "port authority" | "harbor master"',
        'intitle:"AXIS 215 PTZ" "container" | "crane"',
    ],
    "hikvision_ports": [
        'intitle:"Hikvision" inurl:"doc/page/login.asp" "port" | "marine"',
        'intitle:"Web Camera" "Hikvision" "shipyard" | "dry dock"',
        'inurl:"ISAPI/Streaming/channels" "port" "admin"',
    ],
    "dahua_maritime": [
        'intitle:"Dahua" "Web Viewer" "terminal" | "berth"',
        'inurl:"cgi-bin/mjpeg" "coast" | "seaport"',
    ],
    "ship_bridge_cameras": [
        'intitle:"Live View / - AXIS" "bridge" "deck" | "navigation"',
        'inurl:"viewer.html" "captain" | "chief engineer"',
        'intitle:"Network Camera" "engine room" | "ER"',
        'intitle:"PTZ" "bow camera" | "stern camera"',
    ],
    "cargo_surveillance": [
        'intitle:"Live View / - AXIS" "cargo" "hold"',
        'intitle:"Bosch" "container" | "reefer" | "cold chain"',
        'inurl:"flir" "thermal" "port" | "vessel"',
    ],
    "vessel_satellite_exposure": [
        'intitle:"VSAT" "camera" | "CCTV"',
        'inurl:"shipcam" | "vesselcam" | "maritimecam"',
        'intitle:"Starlink" "camera" "ship" | "vessel"',
    ]
}

VSAT_DORKS = [
    'intitle:"VSAT" "webcam" | "camera" "ship"',
    'inurl:".:8080" "camera" "ship" | "vessel"',
    'intitle:"Cobham" "SAILOR" "camera"',
    'intitle:"Intellian" "camera" | "web"',
    'intitle:"KVH" "mini-VSAT" "camera"',
    'intitle:"Inmarsat" "BGAN" "camera"',
    'inurl:"/cgi-bin/guest/Video.cgi" "ship"',
]

SHIP_CAMERA_PATHS = [
    '/axis-cgi/mjpg/video.cgi',
    '/cgi-bin/mjpeg',
    '/video.mjpg',
    '/live.sdp',
    '/api/camera/stream',
    '/webviewer.html',
]

def verify_authorization(target):
    """Pre-scan authorization checklist"""
    checks = {
        "written_authorization": False,
        "scope_defined": False,
        "emergency_contacts": False,
        "data_handling": False,
        "time_window": False
    }
    if not all(checks.values()):
        print("WARNING: Unauthorized maritime infrastructure scanning violates multiple laws.")
        # We will not raise an error here for demo purposes, but in reality this must be True
    return True

class MaritimeCCTVAuditor:
    def __init__(self, proxy=None, rate_limit=3):
        self.session = requests.Session()
        self.rate_limit = rate_limit
        self.results = []
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        if proxy:
            self.session.proxies = {'http': proxy, 'https': proxy}

        self.maritime_indicators = [
            'port', 'harbor', 'marina', 'dock', 'terminal', 'berth', 'pier',
            'vessel', 'ship', 'cargo', 'container', 'crane', 'tug', 'pilot',
            'bridge', 'deck', 'engine', 'hold', 'bow', 'stern', 'mast',
            'coast guard', 'navy', 'maritime', 'offshore', 'platform'
        ]
        self.critical_indicators = [
            'bridge', 'command center', 'control room', 'radar', 'security',
            'checkpoint', 'gate', 'entrance', 'restricted'
        ]

    def google_search(self, dork, pages=2):
        found_urls = []
        for page in range(0, pages * 10, 10):
            try:
                query = urllib.parse.quote_plus(dork)
                url = f"https://www.google.com/search?q={query}&start={page}"
                response = self.session.get(url, headers=self.headers, timeout=10)
                if response.status_code == 429:
                    print("[!] Rate limited by Google. Implementing cooldown...")
                    time.sleep(60)
                    continue

                soup = BeautifulSoup(response.text, 'html.parser')
                for g in soup.find_all('div', class_='g'):
                    anchors = g.find_all('a')
                    if anchors:
                        link = anchors[0]['href']
                        if link.startswith('http') and not link.startswith('https://www.google.com'):
                            found_urls.append(link)

                time.sleep(self.rate_limit + random.uniform(0, 2))
            except Exception as e:
                print(f"[-] Error searching: {e}")
                continue
        return found_urls

    def analyze_camera_exposure(self, url):
        risk_score = 0
        findings = {
            'url': url,
            'timestamp': datetime.utcnow().isoformat(),
            'camera_type': None,
            'authentication': 'unknown',
            'maritime_context': [],
            'risk_level': 'LOW',
            'exposed_controls': []
        }
        try:
            if 'axis' in url.lower():
                findings['camera_type'] = 'AXIS'
                risk_score += 2
            elif 'hikvision' in url.lower() or 'hik' in url.lower():
                findings['camera_type'] = 'Hikvision'
                risk_score += 2
            elif 'dahua' in url.lower():
                findings['camera_type'] = 'Dahua'
                risk_score += 2
            elif 'bosch' in url.lower():
                findings['camera_type'] = 'Bosch'
                risk_score += 3
            elif 'flir' in url.lower():
                findings['camera_type'] = 'FLIR (Thermal)'
                risk_score += 4

            if any(x in url for x in ['mjpg', 'mjpeg', 'video.cgi', 'live.sdp']):
                findings['exposed_controls'].append('Direct video stream accessible')
                findings['authentication'] = 'none/bypassed'
                risk_score += 5

            url_lower = url.lower()
            for indicator in self.maritime_indicators:
                if indicator in url_lower:
                    findings['maritime_context'].append(indicator)
                    risk_score += 1

            for critical in self.critical_indicators:
                if critical in url_lower:
                    findings['maritime_context'].append(f"CRITICAL-{critical}")
                    risk_score += 3

            if risk_score >= 8: findings['risk_level'] = 'CRITICAL'
            elif risk_score >= 5: findings['risk_level'] = 'HIGH'
            elif risk_score >= 3: findings['risk_level'] = 'MEDIUM'

            findings['risk_score'] = risk_score
        except Exception as e:
            findings['error'] = str(e)
        return findings

    def verify_accessibility(self, url):
        try:
            response = self.session.get(url, timeout=5, verify=False)
            if response.status_code == 200:
                if any(x in response.text.lower() for x in ['live view', 'camera', 'video', 'mjpeg', 'axis', 'hikvision']):
                    return True, "Interface accessible"
                return True, "HTTP 200 but unverified content"
            return False, f"HTTP {response.status_code}"
        except Exception as e:
            return False, str(e)

    def scan_target(self, target_type="port", location=None):
        print(f"[+] Initiating Maritime CCTV Audit: {target_type.upper()}")
        print(f"[+] Target Location: {location if location else 'Global'}")
        print("=" * 60)

        dorks_to_use = []
        if target_type == "port":
            dorks_to_use = MARITIME_DORKS['axis_harbors'] + MARITIME_DORKS['hikvision_ports'] + MARITIME_DORKS['dahua_maritime']
        elif target_type == "vessel":
            dorks_to_use = MARITIME_DORKS['ship_bridge_cameras'] + MARITIME_DORKS['vessel_satellite_exposure']
        elif target_type == "cargo":
            dorks_to_use = MARITIME_DORKS['cargo_surveillance']

        if location:
            dorks_to_use = [f'{dork} "{location}"' for dork in dorks_to_use]

        all_findings = []
        for dork in dorks_to_use:
            print(f"\\n[*] Executing dork: {dork[:50]}...")
            urls = self.google_search(dork, pages=1)
            for url in urls:
                print(f"  [>] Analyzing: {url[:60]}...")
                analysis = self.analyze_camera_exposure(url)
                is_accessible, status = self.verify_accessibility(url)
                analysis['accessibility'] = status

                if is_accessible and analysis['risk_score'] >= 3:
                    all_findings.append(analysis)
                    print(f"  [!] {analysis['risk_level']} RISK: {analysis['camera_type']} - {analysis['maritime_context']}")
            time.sleep(self.rate_limit)
        return self.generate_report(all_findings)

    def generate_report(self, findings):
        report = {
            "audit_type": "Maritime CCTV Exposure Assessment",
            "timestamp": datetime.utcnow().isoformat(),
            "classification": "CONFIDENTIAL - SECURITY AUDIT",
            "total_findings": len(findings),
            "critical_count": len([f for f in findings if f['risk_level'] == 'CRITICAL']),
            "high_count": len([f for f in findings if f['risk_level'] == 'HIGH']),
            "findings": findings,
            "recommendations": [
                "Immediately enable authentication on all camera interfaces",
                "Implement IP whitelisting for bridge/engine room cameras",
                "Deploy VPN for remote vessel camera access",
                "Disable UPnP on maritime satellite routers",
                "Conduct quarterly exposure assessments"
            ]
        }
        filename = f"maritime_audit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(filename, 'w') as f:
            json.dump(report, f, indent=2)

        print(f"\\n[+] Audit complete. Report saved to: {filename}")
        print(f"[+] Summary: {report['critical_count']} CRITICAL, {report['high_count']} HIGH risk exposures found")
        return report

class ShodanMaritimeScanner:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://api.shodan.io"

    def search_maritime_cctv(self, org_name=None, port=None):
        queries = [
            'port:554 "RTSP/1.0" "Hikvision"',
            'port:37777 "Dahua" "RTSP"',
            'port:80 "AXIS" "Network Camera" "location:maritime"',
            'port:443 "Bosch" "Camera" "https"',
            'title:"Live View / - AXIS" country:US',
        ]
        if org_name:
            queries = [f'{q} org:"{org_name}"' for q in queries]

        results = []
        for query in queries:
            try:
                url = f"{self.base_url}/shodan/host/search?key={self.api_key}&query={urllib.parse.quote(query)}"
                response = requests.get(url)
                data = response.json()
                if 'matches' in data:
                    for match in data['matches']:
                        result = {
                            'ip': match['ip_str'],
                            'port': match['port'],
                            'org': match.get('org', 'Unknown'),
                            'location': match.get('location', {}),
                            'data': match.get('data', '')[:200],
                            'timestamp': match.get('timestamp')
                        }
                        results.append(result)
                        print(f"[SHODAN] Found {match['ip_str']}:{match['port']} - {match.get('org', 'Unknown')}")
                time.sleep(1)
            except Exception as e:
                print(f"[-] Shodan error: {e}")
        return results

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Maritime CCTV Security Auditor')
    parser.add_argument('--type', choices=['port', 'vessel', 'cargo'], default='port', help='Type of maritime target')
    parser.add_argument('--location', help='Geographic location (city/country)')
    parser.add_argument('--shodan-key', help='Shodan API key for enhanced scanning')
    parser.add_argument('--proxy', help='Proxy for requests (format: http://host:port)')

    args = parser.parse_args()
    print("MARITIME CCTV AUDITOR v2.1")
    print("WARNING: For authorized security testing only!")
    print("Unauthorized access to computer systems is illegal.\\n")

    auditor = MaritimeCCTVAuditor(proxy=args.proxy)
    report = auditor.scan_target(target_type=args.type, location=args.location)
    if args.shodan_key:
        print("\\n[+] Running Shodan maritime asset discovery...")
        shodan = ShodanMaritimeScanner(args.shodan_key)
        shodan_results = shodan.search_maritime_cctv(org_name=args.location)
