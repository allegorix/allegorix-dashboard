/**
 * risk.js — MarineExposure Risk Scoring Engine
 * Mirrors the Python risk_scorer.py logic in the browser.
 */

const RISK_WEIGHTS = {
    // System type criticality scores (0-40)
    type: {
        'ECDIS': 40,
        'VDR': 35,
        'VSAT': 30,
        'Satellite Comms': 28,
        'AIS Transponder': 25,
        'Radar': 20,
        'GPS/GNSS': 18,
        'Weather System': 8,
        'Entertainment/IPTV': 5,
        'Scientific Instrument': 6,
    },
    // Protocol exposure severity
    protocol: {
        'Telnet': 15,   // plaintext, worst
        'HTTP': 10,
        'SSH': 7,
        'NMEA/TCP': 7,
        'RTSP': 5,
        'HTTPS': 3,   // at least encrypted
        'TCP': 5,
    },
};

const CRITICAL_THRESHOLD = 80;
const HIGH_THRESHOLD = 60;
const MEDIUM_THRESHOLD = 40;

/**
 * Compute risk score for a single vessel.
 * @param {Object} vessel — vessel object from demo_data.json
 * @returns {{ score: number, level: string, findings: Array }}
 */
function computeRisk(vessel) {
    if (typeof vessel.risk_score === 'number') {
        // Pre-scored data — still compute findings for detail modal
        return {
            score: vessel.risk_score,
            level: vessel.risk_level,
            findings: generateFindings(vessel),
        };
    }

    let score = 0;
    const systems = vessel.exposed_systems || [];

    // Base: each exposed system adds weight
    for (const sys of systems) {
        const typeScore = RISK_WEIGHTS.type[sys.type] ?? 10;
        const protoScore = RISK_WEIGHTS.protocol[sys.protocol] ?? 5;
        score += typeScore + protoScore;
    }

    // Number of systems multiplier
    if (systems.length >= 3) score *= 1.25;
    else if (systems.length === 2) score *= 1.10;

    // Clamp
    score = Math.min(100, Math.round(score));

    let level;
    if (score >= CRITICAL_THRESHOLD) level = 'CRITICAL';
    else if (score >= HIGH_THRESHOLD) level = 'HIGH';
    else if (score >= MEDIUM_THRESHOLD) level = 'MEDIUM';
    else level = 'LOW';

    return { score, level, findings: generateFindings({ ...vessel, risk_score: score, risk_level: level }) };
}

/**
 * Generate human-readable finding items for the modal.
 */
function generateFindings(vessel) {
    const findings = [];
    const systems = vessel.exposed_systems || [];
    const score = vessel.risk_score;
    const level = vessel.risk_level;

    // Per-system findings
    for (const sys of systems) {
        if (sys.type === 'ECDIS') {
            findings.push({
                severity: 'critical',
                icon: 'fa-compass',
                text: `${sys.vendor} ${sys.model} ECDIS is internet-accessible on ${sys.protocol} port ${sys.port} (${sys.ip}).`,
                rec: 'Immediate action: isolate ECDIS from public internet. ECDIS manipulation can cause grounding or collision.',
            });
        } else if (sys.type === 'VDR') {
            findings.push({
                severity: 'critical',
                icon: 'fa-hard-drive',
                text: `${sys.vendor} ${sys.model} VDR (Voyage Data Recorder) management interface exposed on ${sys.protocol}.`,
                rec: 'Exposed VDR allows potential deletion or tampering of voyage data — critical for P&I claims and legal proceedings.',
            });
        } else if (sys.protocol === 'Telnet') {
            findings.push({
                severity: 'critical',
                icon: 'fa-terminal',
                text: `${sys.type} (${sys.vendor} ${sys.model}) uses unencrypted Telnet on port ${sys.port}.`,
                rec: 'Telnet transmits credentials in plaintext. Disable Telnet and enable SSH or HTTPS immediately.',
            });
        } else if (sys.type === 'VSAT' || sys.type === 'Satellite Comms') {
            findings.push({
                severity: 'high',
                icon: 'fa-satellite-dish',
                text: `${sys.type} terminal (${sys.vendor} ${sys.model}) management portal exposed on ${sys.protocol} port ${sys.port}.`,
                rec: 'Exposed VSAT allows bandwidth theft, traffic interception, and potential configuration changes to comms routing.',
            });
        } else if (sys.type === 'AIS Transponder') {
            findings.push({
                severity: 'high',
                icon: 'fa-location-crosshairs',
                text: `AIS transponder (${sys.vendor} ${sys.model}) NMEA feed exposed on TCP port ${sys.port}.`,
                rec: 'Exposed AIS stream allows MMSI correlation and tracking. Risk of position spoofing in adversarial scenarios.',
            });
        } else if (sys.type === 'GPS/GNSS') {
            findings.push({
                severity: 'medium',
                icon: 'fa-map-pin',
                text: `GPS/GNSS receiver (${sys.vendor} ${sys.model}) management interface exposed on ${sys.protocol}.`,
                rec: 'Receiver configuration access could enable GPS spoofing or jamming configurations.',
            });
        } else {
            findings.push({
                severity: 'low',
                icon: 'fa-wifi',
                text: `${sys.type} (${sys.vendor} ${sys.model}) exposed on ${sys.protocol} port ${sys.port}.`,
                rec: 'Restrict access to internal network only. Apply network segmentation.',
            });
        }

        // Days-exposed finding
        const firstSeen = new Date(sys.first_seen);
        const now = new Date('2026-03-01');
        const days = Math.round((now - firstSeen) / 86400000);
        if (days > 180) {
            findings.push({
                severity: 'high',
                icon: 'fa-clock-rotate-left',
                text: `${sys.type} exposure has been active for ${days} days (since ${sys.first_seen}).`,
                rec: 'Long-duration exposures significantly increase likelihood of exploitation. Prioritise remediation.',
            });
        }
    }

    // Multi-system finding
    if (systems.length >= 3) {
        findings.push({
            severity: 'critical',
            icon: 'fa-network-wired',
            text: `${systems.length} separate OT/communications systems are exposed simultaneously, indicating systemic network misconfiguration.`,
            rec: 'Conduct a full maritime network security audit. Implement VLAN segmentation separating OT (navigation) from IT (admin) networks.',
        });
    }

    // General finding for all vessels
    findings.push({
        severity: score >= HIGH_THRESHOLD ? 'high' : 'medium',
        icon: 'fa-shield-halved',
        text: 'No evidence of firewall or access-control list (ACL) protecting exposed maritime systems.',
        rec: 'Apply IMO MSC-FAL.1/Circ.3 cyber risk management guidelines. Engage a qualified maritime cyber security firm for immediate assessment.',
    });

    return findings;
}

/**
 * Get CSS class for a risk level string.
 */
function riskClass(level) {
    if (!level) return 'low';
    return level.toLowerCase();
}

/**
 * Get risk color hex for a level.
 */
function riskColor(level) {
    switch (level) {
        case 'CRITICAL': return '#ff2d55';
        case 'HIGH': return '#ff7a00';
        case 'MEDIUM': return '#f5c400';
        case 'LOW': return '#00e57a';
        default: return '#4d5e7a';
    }
}

/**
 * Get risk icon class for a level.
 */
function riskIcon(level) {
    switch (level) {
        case 'CRITICAL': return 'fa-skull-crossbones';
        case 'HIGH': return 'fa-triangle-exclamation';
        case 'MEDIUM': return 'fa-circle-exclamation';
        case 'LOW': return 'fa-circle-check';
        default: return 'fa-circle-question';
    }
}
