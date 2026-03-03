/**
 * data.js — MarineExposure Data Layer
 * Loads demo_data.json and provides filtering helpers.
 */

let ALL_VESSELS = [];
let EXPOSURE_TIMELINE = [];

let activeFilters = {
    risk: 'ALL',
    type: 'ALL',
    exposure: 'ALL',
    search: '',
};

async function loadData() {
    const resp = await fetch('./data/demo_data.json');
    const json = await resp.json();
    ALL_VESSELS = json.vessels || [];
    EXPOSURE_TIMELINE = json.exposure_timeline || [];

    // Attach computed risk if needed
    ALL_VESSELS.forEach(v => {
        const r = computeRisk(v);
        v._findings = r.findings;
    });

    return { vessels: ALL_VESSELS, timeline: EXPOSURE_TIMELINE };
}

function getFilteredVessels() {
    return ALL_VESSELS.filter(v => {
        // Risk filter
        if (activeFilters.risk !== 'ALL' && v.risk_level !== activeFilters.risk) return false;
        // Vessel type filter
        if (activeFilters.type !== 'ALL') {
            const vtype = v.vessel_type || '';
            if (activeFilters.type === 'Passenger') {
                if (!vtype.toLowerCase().includes('passenger')) return false;
            } else {
                if (vtype !== activeFilters.type) return false;
            }
        }
        // Exposure type filter
        if (activeFilters.exposure !== 'ALL') {
            const has = (v.exposed_systems || []).some(s =>
                s.type === activeFilters.exposure ||
                (activeFilters.exposure === 'Satellite Comms' && s.type === 'Satellite Comms')
            );
            if (!has) return false;
        }
        // Search
        if (activeFilters.search) {
            const q = activeFilters.search.toLowerCase();
            const matchName = (v.vessel_name || '').toLowerCase().includes(q);
            const matchMMSI = (v.mmsi || '').includes(q);
            const matchFlag = (v.flag || '').toLowerCase().includes(q);
            const matchOwner = (v.owner || '').toLowerCase().includes(q);
            if (!matchName && !matchMMSI && !matchFlag && !matchOwner) return false;
        }
        return true;
    });
}

function setFilter(key, value) {
    activeFilters[key] = value;
}

function getStats(vessels) {
    const total = vessels.length;
    const critical = vessels.filter(v => v.risk_level === 'CRITICAL').length;
    const high = vessels.filter(v => v.risk_level === 'HIGH').length;
    const medium = vessels.filter(v => v.risk_level === 'MEDIUM').length;
    const low = vessels.filter(v => v.risk_level === 'LOW').length;
    const totalExposures = vessels.reduce((acc, v) => acc + (v.exposed_systems || []).length, 0);
    const avgScore = total > 0
        ? Math.round(vessels.reduce((acc, v) => acc + v.risk_score, 0) / total)
        : 0;

    return { total, critical, high, medium, low, totalExposures, avgScore };
}

function getSystemTypeCounts(vessels) {
    const counts = {};
    vessels.forEach(v => {
        (v.exposed_systems || []).forEach(s => {
            counts[s.type] = (counts[s.type] || 0) + 1;
        });
    });
    // Sort by count desc, return top 7
    return Object.entries(counts)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 7);
}

function getVesselById(mmsi) {
    return ALL_VESSELS.find(v => v.mmsi === mmsi);
}
