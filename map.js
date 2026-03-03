/**
 * map.js — MarineExposure Leaflet Map Module
 */

let leafletMap = null;
let markerCluster = null;
const markerMap = new Map(); // mmsi → L.marker

function initMap() {
    leafletMap = L.map('map', {
        center: [20, 10],
        zoom: 3,
        minZoom: 2,
        maxZoom: 10,
        zoomControl: false,
        attributionControl: false,
    });

    // Dark tile layer
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '© OpenStreetMap, © CARTO',
        subdomains: 'abcd',
        maxZoom: 19,
    }).addTo(leafletMap);

    // Custom zoom control (bottom right)
    L.control.zoom({ position: 'bottomright' }).addTo(leafletMap);

    // Attribution
    L.control.attribution({ position: 'bottomright', prefix: '' })
        .addAttribution('© <a href="https://carto.com" style="color:#4d5e7a">CARTO</a> · © <a href="https://openstreetmap.org" style="color:#4d5e7a">OSM</a>')
        .addTo(leafletMap);

    // Cluster group
    markerCluster = L.markerClusterGroup({
        maxClusterRadius: 50,
        spiderfyOnMaxZoom: true,
        showCoverageOnHover: false,
        iconCreateFunction: cluster => {
            const count = cluster.getChildCount();
            return L.divIcon({
                html: `<div style="width:32px;height:32px;border-radius:50%;background:rgba(26,111,255,0.18);border:1.5px solid #1a6fff;display:flex;align-items:center;justify-content:center;font-family:Inter,sans-serif;font-size:11px;font-weight:700;color:#fff;">${count}</div>`,
                className: '',
                iconSize: [32, 32],
            });
        },
    });
    leafletMap.addLayer(markerCluster);
}

function createVesselIcon(vessel) {
    const color = riskColor(vessel.risk_level);
    const cls = vessel.risk_level?.toLowerCase() ?? 'low';
    const html = `
    <div class="vessel-marker" style="color:${color};width:24px;height:24px;position:relative;display:flex;align-items:center;justify-content:center;">
      <div class="radar-ring" style="border-color:${color};"></div>
      <div class="radar-ring" style="border-color:${color};animation-delay:0.8s;"></div>
      <svg width="18" height="18" viewBox="0 0 24 24" fill="${color}" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 2L4 12h3v8h10v-8h3L12 2z"/>
      </svg>
    </div>`;
    return L.divIcon({
        html,
        className: '',
        iconSize: [24, 24],
        iconAnchor: [12, 12],
        popupAnchor: [0, -14],
    });
}

function addVesselMarker(vessel, onOpenModal) {
    const icon = createVesselIcon(vessel);
    const marker = L.marker([vessel.lat, vessel.lon], { icon });

    const sysCount = (vessel.exposed_systems || []).length;
    const popupHtml = `
    <div class="popup-name">${vessel.vessel_name}</div>
    <div class="popup-meta">${vessel.vessel_type} · ${vessel.flag} · MMSI: ${vessel.mmsi}</div>
    <div class="popup-badge ${riskClass(vessel.risk_level)}">
      <i class="fas ${riskIcon(vessel.risk_level)}"></i>
      ${vessel.risk_level} RISK — Score ${vessel.risk_score}
    </div>
    <div class="popup-systems"><i class="fas fa-satellite-dish" style="margin-right:4px;color:#4d5e7a;"></i>${sysCount} system${sysCount !== 1 ? 's' : ''} exposed &nbsp;·&nbsp; Dest: ${vessel.destination || 'Unknown'}</div>
    <button class="popup-btn" id="popup-btn-${vessel.mmsi}">View Full Report →</button>
  `;

    marker.bindPopup(popupHtml, { maxWidth: 260, className: '' });

    marker.on('popupopen', () => {
        const btn = document.getElementById(`popup-btn-${vessel.mmsi}`);
        if (btn) btn.addEventListener('click', () => {
            marker.closePopup();
            onOpenModal(vessel.mmsi);
        });
    });

    markerMap.set(vessel.mmsi, marker);
    return marker;
}

function renderMapMarkers(vessels, onOpenModal) {
    markerCluster.clearLayers();
    markerMap.clear();

    const layerMarkers = [];
    for (const vessel of vessels) {
        const m = addVesselMarker(vessel, onOpenModal);
        layerMarkers.push(m);
    }
    markerCluster.addLayers(layerMarkers);
}

function flyToVessel(mmsi) {
    const vessel = getVesselById(mmsi);
    if (!vessel) return;
    leafletMap.flyTo([vessel.lat, vessel.lon], 6, { duration: 1.2 });
    const marker = markerMap.get(mmsi);
    if (marker) setTimeout(() => marker.openPopup(), 1300);
}
