/**
 * charts.js — MarineExposure Chart Renderers (Chart.js v4)
 */

let chartRiskDist = null;
let chartSystemTypes = null;
let chartTimeline = null;

const CHART_DEFAULTS = {
    color: '#e8edf5',
    font: { family: 'Inter, system-ui, sans-serif', size: 10 },
};

Chart.defaults.color = CHART_DEFAULTS.color;
Chart.defaults.font = CHART_DEFAULTS.font;

/* ── Risk Distribution Doughnut ── */
function initRiskDistChart() {
    const ctx = document.getElementById('chart-risk-dist');
    if (!ctx) return;
    chartRiskDist = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: ['Critical', 'High', 'Medium', 'Low'],
            datasets: [{
                data: [0, 0, 0, 0],
                backgroundColor: ['rgba(255,45,85,0.85)', 'rgba(255,122,0,0.85)', 'rgba(245,196,0,0.80)', 'rgba(0,229,122,0.75)'],
                borderColor: ['#ff2d55', '#ff7a00', '#f5c400', '#00e57a'],
                borderWidth: 1.5,
                hoverOffset: 6,
            }],
        },
        options: {
            responsive: true, maintainAspectRatio: true,
            cutout: '68%',
            plugins: {
                legend: { position: 'bottom', labels: { boxWidth: 10, padding: 8, font: { size: 10 } } },
                tooltip: {
                    callbacks: {
                        label: ctx => ` ${ctx.label}: ${ctx.raw} vessels`,
                    },
                },
            },
            animation: { duration: 600, easing: 'easeInOutQuart' },
        },
    });
}

function updateRiskDistChart(stats) {
    if (!chartRiskDist) return;
    chartRiskDist.data.datasets[0].data = [stats.critical, stats.high, stats.medium, stats.low];
    chartRiskDist.update('active');
}

/* ── System Types Bar ── */
function initSystemTypesChart() {
    const ctx = document.getElementById('chart-system-types');
    if (!ctx) return;
    chartSystemTypes = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: [],
            datasets: [{
                data: [],
                backgroundColor: 'rgba(26,111,255,0.55)',
                borderColor: '#1a6fff',
                borderWidth: 1.5,
                borderRadius: 4,
                hoverBackgroundColor: 'rgba(26,111,255,0.8)',
            }],
        },
        options: {
            indexAxis: 'y',
            responsive: true, maintainAspectRatio: true,
            plugins: { legend: { display: false }, tooltip: { callbacks: { label: ctx => ` ${ctx.raw} exposed` } } },
            scales: {
                x: { grid: { color: 'rgba(30,80,160,0.2)' }, ticks: { font: { size: 9 } } },
                y: { grid: { display: false }, ticks: { font: { size: 9 } } },
            },
            animation: { duration: 500 },
        },
    });
}

function updateSystemTypesChart(vessels) {
    if (!chartSystemTypes) return;
    const pairs = getSystemTypeCounts(vessels);
    chartSystemTypes.data.labels = pairs.map(p => p[0]);
    chartSystemTypes.data.datasets[0].data = pairs.map(p => p[1]);
    chartSystemTypes.update('active');
}

/* ── Timeline Line Chart ── */
function initTimelineChart(timelineData) {
    const ctx = document.getElementById('chart-timeline');
    if (!ctx) return;
    chartTimeline = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: timelineData.map(d => {
                const dt = new Date(d.date);
                return dt.toLocaleDateString('en-GB', { day: '2-digit', month: 'short' });
            }),
            datasets: [{
                label: 'New Exposures',
                data: timelineData.map(d => d.new_exposures),
                backgroundColor: ctx2 => {
                    const g = ctx2.chart.ctx.createLinearGradient(0, 0, 0, 60);
                    g.addColorStop(0, 'rgba(255,45,85,0.7)');
                    g.addColorStop(1, 'rgba(255,45,85,0.1)');
                    return g;
                },
                borderColor: '#ff2d55',
                borderWidth: 1.5,
                borderRadius: 3,
                hoverBackgroundColor: 'rgba(255,45,85,0.9)',
            }],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: { callbacks: { title: t => `${t[0].label}`, label: t => ` ${t.raw} new exposures` } },
            },
            scales: {
                x: { grid: { display: false }, ticks: { font: { size: 9 }, maxTicksLimit: 12 } },
                y: { display: false, min: 0 },
            },
            animation: { duration: 700, easing: 'easeInOutSine' },
        },
    });
}

/* ── Risk Gauge (modal) ── */
function drawRiskGauge(score, level) {
    const canvas = document.getElementById('modal-gauge');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const W = canvas.width, H = canvas.height;
    const cx = W / 2, cy = H / 2 + 10;
    const r = 65;

    ctx.clearRect(0, 0, W, H);

    // Background arc
    ctx.beginPath();
    ctx.arc(cx, cy, r, Math.PI, 2 * Math.PI);
    ctx.strokeStyle = 'rgba(30,80,160,0.25)';
    ctx.lineWidth = 12;
    ctx.lineCap = 'round';
    ctx.stroke();

    // Score arc
    const fraction = score / 100;
    const endAngle = Math.PI + fraction * Math.PI;
    const grad = ctx.createLinearGradient(cx - r, cy, cx + r, cy);
    grad.addColorStop(0, '#00e57a');
    grad.addColorStop(0.4, '#f5c400');
    grad.addColorStop(0.7, '#ff7a00');
    grad.addColorStop(1, '#ff2d55');

    ctx.beginPath();
    ctx.arc(cx, cy, r, Math.PI, endAngle);
    ctx.strokeStyle = riskColor(level);
    ctx.lineWidth = 12;
    ctx.lineCap = 'round';
    ctx.shadowColor = riskColor(level);
    ctx.shadowBlur = 12;
    ctx.stroke();
    ctx.shadowBlur = 0;

    // Ticks
    for (let i = 0; i <= 10; i++) {
        const a = Math.PI + (i / 10) * Math.PI;
        const len = i % 5 === 0 ? 10 : 5;
        const x1 = cx + (r - 18) * Math.cos(a);
        const y1 = cy + (r - 18) * Math.sin(a);
        const x2 = cx + (r - 18 - len) * Math.cos(a);
        const y2 = cy + (r - 18 - len) * Math.sin(a);
        ctx.beginPath();
        ctx.moveTo(x1, y1); ctx.lineTo(x2, y2);
        ctx.strokeStyle = 'rgba(138,154,184,0.3)'; ctx.lineWidth = 1;
        ctx.stroke();
    }

    // Level label
    ctx.fillStyle = riskColor(level);
    ctx.font = '700 10px Inter, system-ui';
    ctx.textAlign = 'center';
    ctx.fillText(level, cx, cy + 24);

    // Update number label
    const lbl = document.getElementById('gauge-label');
    if (lbl) lbl.textContent = score;
}
