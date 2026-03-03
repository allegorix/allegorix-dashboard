/**
 * config.js — MarineExposure / Allegorix
 * ──────────────────────────────────────
 * Set your free API keys here to enable live data feeds.
 *
 * aisstream.io  (FREE — sign up at https://aisstream.io with GitHub):
 *   → Provides real-time global vessel AIS positions via WebSocket
 *
 * Leave a key as empty string "" to stay in DEMO mode for that source.
 */

const CONFIG = {
    // aisstream.io free API key — get yours at https://aisstream.io
    AISSTREAM_API_KEY: "67c969cd67bad94c1d6c1761b7577dcbd1aba66a",

    // Bounding box for AIS data: [lat_min, lon_min, lat_max, lon_max]
    // Default: global coverage
    AIS_BOUNDING_BOX: [[-90, -180], [90, 180]],

    // How many live AIS messages to buffer before updating the map (perf)
    AIS_BATCH_SIZE: 5,

    // Minimum speed (knots) to consider a vessel "underway" for display
    AIS_MIN_SPEED: 0,

    // Auto-refresh demo data interval (milliseconds), 0 = disabled
    DEMO_REFRESH_INTERVAL: 0,
};
