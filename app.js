/**
 * app.js — MarineExposure Main App Orchestrator
 */

// ── State ──────────────────────────────────────────────────────────────
let currentVessel = null;

// ── Bootstrap ──────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {
    initMap();
    initRiskDistChart();
    initSystemTypesChart();

    // Load data
    const { vessels, timeline } = await loadData();

    initTimelineChart(timeline);
    refresh();

    // Start live AIS WebSocket if API key is configured
    if (typeof startLiveAIS === "function") startLiveAIS();

    // Wire up filter controls
    document.getElementById('search-input').addEventListener('input', e => {
        setFilter('search', e.target.value.trim());
        refresh();
    });

    document.getElementById('risk-filter-buttons').addEventListener('click', e => {
        const btn = e.target.closest('.risk-btn');
        if (!btn) return;
        document.querySelectorAll('.risk-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        setFilter('risk', btn.dataset.risk);
        refresh();
    });

    document.getElementById('type-filter').addEventListener('change', e => {
        setFilter('type', e.target.value);
        refresh();
    });

    document.getElementById('exposure-filter').addEventListener('change', e => {
        setFilter('exposure', e.target.value);
        refresh();
    });

    // Topbar buttons
    document.getElementById('btn-refresh').addEventListener('click', () => {
        const icon = document.querySelector('#btn-refresh i');
        icon.style.transition = 'transform 0.6s';
        icon.style.transform = 'rotate(360deg)';
        setTimeout(() => { icon.style.transform = ''; icon.style.transition = ''; }, 600);
        refresh();
    });

    document.getElementById('btn-export').addEventListener('click', exportCSV);

    // Modal close
    document.getElementById('modal-close').addEventListener('click', closeModal);
    document.getElementById('modal-overlay').addEventListener('click', e => {
        if (e.target === document.getElementById('modal-overlay')) closeModal();
    });
    document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });
});

// ── Refresh ─────────────────────────────────────────────────────────────
function refresh() {
    const vessels = getFilteredVessels();
    const stats = getStats(vessels);

    updateTopbarStats(stats, vessels);
    renderMapMarkers(vessels, openModal);
    updateRiskDistChart(stats);
    updateSystemTypesChart(vessels);
    renderAlertsFeed(vessels);
    renderVesselList(vessels);
}

// ── Top Bar Stats ────────────────────────────────────────────────────────
function updateTopbarStats(stats) {
    animateNumber('sv-total', stats.total);
    animateNumber('sv-critical', stats.critical);
    animateNumber('sv-high', stats.high);
    animateNumber('sv-exposures', stats.totalExposures);
    document.getElementById('sv-score').textContent = stats.avgScore;

    document.getElementById('alert-count').textContent = stats.critical + stats.high;
}

function animateNumber(id, target) {
    const el = document.getElementById(id);
    if (!el) return;
    const current = parseInt(el.textContent) || 0;
    const step = Math.ceil(Math.abs(target - current) / 12);
    let val = current;
    const tick = () => {
        if (val < target) { val = Math.min(val + step, target); el.textContent = val; if (val < target) requestAnimationFrame(tick); }
        else if (val > target) { val = Math.max(val - step, target); el.textContent = val; if (val > target) requestAnimationFrame(tick); }
    };
    requestAnimationFrame(tick);
}

// ── Alerts Feed ──────────────────────────────────────────────────────────
function renderAlertsFeed(vessels) {
    const feed = document.getElementById('alerts-feed');
    if (!feed) return;

    // Sort by risk score desc, take top critical/high
    const alerts = vessels
        .filter(v => v.risk_level === 'CRITICAL' || v.risk_level === 'HIGH')
        .sort((a, b) => b.risk_score - a.risk_score)
        .slice(0, 12);

    if (alerts.length === 0) {
        feed.innerHTML = '<div class="loading-spinner">No alerts for current filters</div>';
        return;
    }

    feed.innerHTML = alerts.map(v => {
        const cls = riskClass(v.risk_level);
        const topSys = (v.exposed_systems || [])[0];
        const desc = topSys ? `${topSys.type} exposed (${topSys.protocol})` : 'Exposed maritime system';
        const timeAgo = topSys ? timeAgoStr(topSys.last_seen) : '';
        return `
      <div class="alert-item ${cls}" data-mmsi="${v.mmsi}" onclick="openModal('${v.mmsi}')">
        <i class="fas ${riskIcon(v.risk_level)} alert-icon"></i>
        <div class="alert-body">
          <div class="alert-vessel">${v.vessel_name}</div>
          <div class="alert-desc">${desc}</div>
          <div class="alert-time">Score ${v.risk_score} · ${v.flag} · ${timeAgo}</div>
        </div>
      </div>`;
    }).join('');
}

// ── Vessel List ──────────────────────────────────────────────────────────
function renderVesselList(vessels) {
    const list = document.getElementById('vessel-list');
    if (!list) return;

    const sorted = [...vessels].sort((a, b) => b.risk_score - a.risk_score);

    if (sorted.length === 0) {
        list.innerHTML = '<div class="loading-spinner">No vessels match filters</div>';
        return;
    }

    list.innerHTML = sorted.map(v => {
        const cls = riskClass(v.risk_level);
        return `
      <div class="vessel-row" data-mmsi="${v.mmsi}" onclick="flyAndOpen('${v.mmsi}')">
        <div class="vessel-risk-dot ${cls}"></div>
        <span class="vessel-row-name">${v.vessel_name}</span>
        <span class="vessel-row-score ${cls}">${v.risk_score}</span>
      </div>`;
    }).join('');
}

// ── Modal ─────────────────────────────────────────────────────────────────
function openModal(mmsi) {
    const vessel = getVesselById(mmsi);
    if (!vessel) return;
    currentVessel = vessel;

    const cls = riskClass(vessel.risk_level);
    const findings = vessel._findings || generateFindings(vessel);

    // Header
    const badge = document.getElementById('modal-risk-badge');
    badge.textContent = vessel.risk_level;
    badge.className = `modal-risk-badge ${cls}`;

    document.getElementById('modal-vessel-name').textContent = vessel.vessel_name;
    document.getElementById('modal-vessel-meta').textContent =
        `${vessel.vessel_type} · ${vessel.flag} · MMSI ${vessel.mmsi} · IMO ${vessel.imo || '—'}`;

    // Detail table
    const rows = [
        ['Owner', vessel.owner || '—'],
        ['Gross Tonnage', vessel.gross_tonnage ? `${vessel.gross_tonnage.toLocaleString()} GT` : '—'],
        ['Destination', vessel.destination || '—'],
        ['Last AIS Update', vessel.last_ais_update ? new Date(vessel.last_ais_update).toLocaleString('en-GB', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—'],
        ['Position', `${vessel.lat?.toFixed(3)}°, ${vessel.lon?.toFixed(3)}°`],
        ['Exposed Systems', `${(vessel.exposed_systems || []).length} system(s)`],
    ];
    document.getElementById('modal-detail-table').innerHTML =
        rows.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join('');

    // Gauge
    drawRiskGauge(vessel.risk_score, vessel.risk_level);

    // Exposed systems
    document.getElementById('exposed-count').textContent = `${(vessel.exposed_systems || []).length} systems`;
    document.getElementById('exposed-systems-grid').innerHTML =
        (vessel.exposed_systems || []).map(sys => {
            const typeCls = sys.type.replace(/[/ ]/g, '');
            const protoCls = `proto-${sys.protocol?.split('/')[0]?.toLowerCase() ?? 'tcp'}`;
            return `
        <div class="exposed-card">
          <div>
            <div class="exposed-type-badge ${typeCls}">${sys.type}</div>
          </div>
          <div class="exposed-body">
            <div class="exposed-model">${sys.vendor} ${sys.model}</div>
            <div class="exposed-banner">${sys.banner}</div>
            <div class="exposed-meta">
              <span>Port ${sys.port}</span>
              <span>First seen ${sys.first_seen}</span>
              <span>Last seen ${sys.last_seen}</span>
            </div>
          </div>
          <div>
            <div class="exposed-ip">${sys.ip}:${sys.port}</div>
            <div class="exposed-proto ${protoCls}">${sys.protocol}</div>
          </div>
        </div>`;
        }).join('');

    // Findings
    document.getElementById('findings-list').innerHTML =
        findings.map(f => `
      <div class="finding-item ${f.severity}">
        <i class="fas ${f.icon} finding-icon"></i>
        <div class="finding-text">
          ${f.text}
          ${f.rec ? `<span class="finding-rec">→ ${f.rec}</span>` : ''}
        </div>
      </div>`).join('');

    document.getElementById('modal-overlay').classList.add('open');
    document.body.style.overflow = 'hidden';
}

function closeModal() {
    document.getElementById('modal-overlay').classList.remove('open');
    document.body.style.overflow = '';
    currentVessel = null;
}

function flyAndOpen(mmsi) {
    flyToVessel(mmsi);
    setTimeout(() => openModal(mmsi), 200);
}

// ── CSV Export ────────────────────────────────────────────────────────────
function exportCSV() {
    const vessels = getFilteredVessels();
    const rows = [
        ['MMSI', 'Vessel Name', 'Flag', 'Vessel Type', 'Risk Score', 'Risk Level', 'Exposed Systems', 'Destination', 'Owner', 'Lat', 'Lon', 'Last AIS Update'],
        ...vessels.map(v => [
            v.mmsi, v.vessel_name, v.flag, v.vessel_type,
            v.risk_score, v.risk_level,
            (v.exposed_systems || []).map(s => `${s.type}:${s.ip}:${s.port}`).join('; '),
            v.destination, v.owner, v.lat, v.lon, v.last_ais_update,
        ]),
    ];
    const csv = rows.map(r => r.map(c => `"${String(c ?? '').replace(/"/g, '""')}"`).join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a'); a.href = url;
    a.download = `marine_exposure_${new Date().toISOString().split('T')[0]}.csv`;
    a.click(); URL.revokeObjectURL(url);
}

// ── Utility ───────────────────────────────────────────────────────────────
function timeAgoStr(dateStr) {
    if (!dateStr) return '';
    const diff = Date.now() - new Date(dateStr).getTime();
    const days = Math.round(diff / 86400000);
    if (days === 0) return 'today';
    if (days === 1) return '1d ago';
    if (days < 30) return `${days}d ago`;
    const months = Math.round(days / 30);
    return `${months}mo ago`;
}
