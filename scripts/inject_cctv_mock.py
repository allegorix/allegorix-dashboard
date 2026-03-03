#!/usr/bin/env python3
"""
inject_cctv_mock.py
Injects realistic mock CCTV exposures into a subset of vessels in demo_data.json
to demonstrate the new CCTV auditor capabilities on the dashboard.
"""

import json
import random
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

DATA_FILE = Path(__file__).parent.parent / "data" / "demo_data.json"

MOCK_CCTV_SYSTEMS = [
    {
        "type": "CCTV / IP Camera",
        "vendor": "Hikvision",
        "model": "DS-2CD Series",
        "port": 554,
        "protocol": "RTSP/TCP",
        "banner": "RTSP/1.0 200 OK\\r\\nServer: Hikvision",
    },
    {
        "type": "CCTV / IP Camera",
        "vendor": "AXIS",
        "model": "M30 Network Camera",
        "port": 80,
        "protocol": "HTTP/TCP",
        "banner": "HTTP/1.1 401 Unauthorized\\r\\nWWW-Authenticate: Basic realm=\"AXIS\"",
    },
    {
        "type": "CCTV / IP Camera",
        "vendor": "Dahua",
        "model": "IPC-HFW",
        "port": 37777,
        "protocol": "TCP",
        "banner": "Dahua DVR/NVR/IP Camera",
    },
    {
        "type": "CCTV / IP Camera",
        "vendor": "Bosch",
        "model": "MIC IP starlight",
        "port": 443,
        "protocol": "HTTPS/TCP",
        "banner": "HTTP/1.1 200 OK\\r\\nServer: Bosch",
    },
     {
        "type": "CCTV / IP Camera",
        "vendor": "Cobham SAILOR",
        "model": "Shipcam",
        "port": 8080,
        "protocol": "HTTP/TCP",
        "banner": "HTTP/1.1 200 OK\\r\\nServer: lighttpd/1.4.35",
    }
]

def generate_random_ip():
    return f"{random.randint(1, 223)}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"

def inject_cctv(data_path):
    if not data_path.exists():
        print(f"Error: {data_path} not found.")
        sys.exit(1)

    with open(data_path, 'r') as f:
        data = json.load(f)

    vessels = data.get('vessels', [])
    if not vessels:
        print("No vessels found in data.")
        return

    # Select 6-8 random vessels to inject CCTV data into
    num_to_inject = random.randint(6, 8)
    target_vessels = random.sample(vessels, min(num_to_inject, len(vessels)))
    
    now = datetime.now(timezone.utc)

    injected_count = 0
    for vessel in target_vessels:
        # Check if already has CCTV
        if any(s.get('type') == 'CCTV / IP Camera' for s in vessel.get('exposed_systems', [])):
            continue
            
        system_template = random.choice(MOCK_CCTV_SYSTEMS)
        
        # Generate some slight randomization on dates
        days_ago = random.randint(1, 45)
        first_seen = (now - timedelta(days=days_ago)).strftime('%Y-%m-%d')
        last_seen = now.strftime('%Y-%m-%d')
        
        new_sys = {
            "type": system_template["type"],
            "vendor": system_template["vendor"],
            "model": system_template["model"],
            "ip": generate_random_ip(),
            "port": system_template["port"],
            "protocol": system_template["protocol"],
            "banner": system_template.get("banner", ""),
            "first_seen": first_seen,
            "last_seen": last_seen,
            "shodan_link": "https://shodan.io"
        }
        
        vessel.setdefault('exposed_systems', []).append(new_sys)
        
        # Recalculate Mock Risk Score (CCTV adds significant risk)
        # In a real scenario, this would go through risk_scorer.py
        current_score = vessel.get('risk_score', 0)
        cctv_penalty = 25 if system_template["vendor"] == "Bosch" else 15
        
        new_score = min(100, current_score + cctv_penalty)
        vessel['risk_score'] = new_score
        
        if new_score >= 80: vessel['risk_level'] = 'CRITICAL'
        elif new_score >= 60: vessel['risk_level'] = 'HIGH'
        elif new_score >= 40: vessel['risk_level'] = 'MEDIUM'
        else: vessel['risk_level'] = 'LOW'
        
        injected_count += 1
        print(f"Injected {system_template['vendor']} CCTV into {vessel.get('vessel_name')} (New Score: {new_score})")

    # Save back to demo_data.json
    with open(data_path, 'w') as f:
        json.dump(data, f, indent=2)
        
    print(f"\\nSuccessfully injected CCTV data into {injected_count} vessels in demo_data.json.")

if __name__ == "__main__":
    print(f"Targeting {DATA_FILE}")
    inject_cctv(DATA_FILE)
