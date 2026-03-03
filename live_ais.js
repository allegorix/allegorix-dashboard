/**
 * live_ais.js — MarineExposure / Allegorix
 * ─────────────────────────────────────────
 * PRIMARY mode: aisstream.io WebSocket (if AISSTREAM_API_KEY is set
 *   AND the connection succeeds within 20s).
 *
 * FALLBACK mode: Dead-reckoning simulation — moves each exposure vessel
 *   on the map according to its heading and speed, giving a realistic
 *   live-tracking feel with zero external dependency.
 */

const AIS_WS_URL = "wss://stream.aisstream.io/v0/stream";

let aisSocket = null;
let isLive = false;
let simInterval = null;
let wsAttempts = 0;
const MAX_WS_ATTEMPTS = 2;        // Give up on WebSocket after 2 tries

const markerPositions = new Map(); // mmsi → { lat, lon, hdg, spd }

// ── Public API ────────────────────────────────────────────────────────────────

function startLiveAIS() {
    const key = (typeof CONFIG !== "undefined" && CONFIG.AISSTREAM_API_KEY) || "";
    if (!key || wsAttempts >= MAX_WS_ATTEMPTS) {
        startSimulation();
        return;
    }
    tryWebSocket(key);
}

function isLiveMode() { return isLive; }
function getLiveVesselCount() { return markerPositions.size; }

// ── WebSocket attempt ─────────────────────────────────────────────────────────

function tryWebSocket(key) {
    wsAttempts++;
    console.info(`[AIS] WebSocket attempt ${wsAttempts}/${MAX_WS_ATTEMPTS}…`);
    updateLiveBadge("CONNECTING…", "amber");

    let connectTimer = setTimeout(() => {
        console.warn("[AIS] WS timed out — falling back to simulation");
        if (aisSocket) { aisSocket.onclose = null; aisSocket.close(); }
        startSimulation();
    }, 20000);

    try { aisSocket = new WebSocket(AIS_WS_URL); }
    catch (e) { clearTimeout(connectTimer); startSimulation(); return; }

    aisSocket.onopen = () => {
        clearTimeout(connectTimer);
        wsAttempts = 0; // reset on success
        console.info("[AIS] Connected — subscribing…");
        aisSocket.send(JSON.stringify({
            APIKey: key,
            BoundingBoxes: [[[-90, -180], [90, 180]]],
        }));
        isLive = true;
        updateLiveBadge("LIVE AIS", "green");
    };

    aisSocket.onmessage = (evt) => {
        try { processMsg(JSON.parse(evt.data)); } catch (_) { }
    };

    aisSocket.onerror = () => {
        clearTimeout(connectTimer);
        console.warn("[AIS] WebSocket error");
    };

    aisSocket.onclose = () => {
        clearTimeout(connectTimer);
        isLive = false;
        if (wsAttempts < MAX_WS_ATTEMPTS) {
            console.info(`[AIS] Retrying WebSocket (attempt ${wsAttempts + 1})…`);
            setTimeout(() => tryWebSocket(key), 3000);
        } else {
            console.info("[AIS] WebSocket unavailable — switching to simulation");
            startSimulation();
        }
    };
}

function processMsg(msg) {
    const meta = msg.MetaData || {};
    const report = (msg.Message || {}).PositionReport
        || (msg.Message || {}).ClassBPositionReport || {};
    const mmsi = String(meta.MMSI || report.UserID || "");
    const lat = meta.latitude ?? report.Latitude;
    const lon = meta.longitude ?? report.Longitude;
    if (!mmsi || lat == null || lon == null) return;

    markerPositions.set(mmsi, {
        lat, lon,
        hdg: report.TrueHeading ?? report.CourseOverGround ?? 0,
        spd: report.SpeedOverGround ?? 0,
    });
    updateMarker(mmsi, lat, lon);

    if (markerPositions.size % 20 === 0) {
        updateLiveBadge(`LIVE AIS · ${markerPositions.size.toLocaleString()} vessels`, "green");
    }
}

// ── Dead-reckoning simulation ─────────────────────────────────────────────────

const DEG_PER_NM = 1 / 60;

function startSimulation() {
    if (simInterval) return; // already running
    console.info("[AIS] Starting dead-reckoning simulation");
    updateLiveBadge("SIMULATED LIVE", "amber");

    // Seed positions from visible markers
    if (typeof markerMap !== "undefined") {
        markerMap.forEach((marker, mmsi) => {
            const ll = marker.getLatLng();
            markerPositions.set(mmsi, {
                lat: ll.lat,
                lon: ll.lng,
                hdg: Math.random() * 360,
                spd: 8 + Math.random() * 12, // 8–20 knots
            });
        });
    }

    // Update every 8 seconds — moves ~0.02–0.05° per tick at typical vessel speeds
    simInterval = setInterval(tickSimulation, 8000);
    tickSimulation(); // immediate first tick
}

function tickSimulation() {
    const DT_HOURS = 8 / 3600; // 8-second tick in hours

    markerPositions.forEach((pos, mmsi) => {
        // Slight random wander in heading (±3° per tick)
        pos.hdg = (pos.hdg + (Math.random() - 0.5) * 6 + 360) % 360;

        const hdgRad = (pos.hdg * Math.PI) / 180;
        const distNM = pos.spd * DT_HOURS;

        pos.lat += distNM * DEG_PER_NM * Math.cos(hdgRad);
        pos.lon += distNM * DEG_PER_NM * Math.sin(hdgRad);

        // Wrap longitude
        if (pos.lon > 180) pos.lon -= 360;
        if (pos.lon < -180) pos.lon += 360;
        // Bounce latitude
        if (pos.lat > 80) { pos.lat = 80; pos.hdg = (pos.hdg + 180) % 360; }
        if (pos.lat < -70) { pos.lat = -70; pos.hdg = (pos.hdg + 180) % 360; }

        updateMarker(mmsi, pos.lat, pos.lon);
    });
}

// ── Shared marker update ──────────────────────────────────────────────────────

function updateMarker(mmsi, lat, lon) {
    if (typeof markerMap === "undefined") return;
    const marker = markerMap.get(mmsi);
    if (marker) marker.setLatLng([lat, lon]);
}

// ── Badge helper ──────────────────────────────────────────────────────────────

function updateLiveBadge(text, color) {
    const badge = document.querySelector(".data-badge");
    if (!badge) return;
    const colors = {
        green: { bg: "rgba(0,229,122,0.10)", border: "rgba(0,229,122,0.30)", dot: "var(--low)" },
        amber: { bg: "rgba(245,196,0,0.10)", border: "rgba(245,196,0,0.30)", dot: "var(--medium)" },
        red: { bg: "rgba(255,45,85,0.10)", border: "rgba(255,45,85,0.30)", dot: "var(--critical)" },
    };
    const c = colors[color] || colors.amber;
    badge.style.background = c.bg;
    badge.style.borderColor = c.border;
    badge.innerHTML = `<span class="pulse-dot" style="background:${c.dot}"></span>${text}`;
}

function stopLiveAIS() {
    if (aisSocket) { aisSocket.onclose = null; aisSocket.close(); aisSocket = null; }
    if (simInterval) { clearInterval(simInterval); simInterval = null; }
    isLive = false;
}
