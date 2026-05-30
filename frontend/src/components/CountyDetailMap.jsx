import React, { useState, useEffect, useMemo, useRef } from "react";
import { MapContainer, TileLayer, GeoJSON, useMap } from "react-leaflet";

const MD_CENTER = [39.0, -76.7];

function safeName(county) {
  return county.replace(/'/g, "").replace(/\./g, "").replace(/ /g, "_");
}

function priorityColor(score) {
  if (score == null) return "#cccccc";
  if (score === 0)   return "#e0e0e0";   // not plantable (failed gate)
  if (score >= 85)   return "#800026";   // very high
  if (score >= 70)   return "#e31a1c";   // high
  if (score >= 55)   return "#fd8d3c";   // medium
  if (score >= 40)   return "#feb24c";   // low
  return "#ffeda0";                      // not recommended
}

function cellStyle(feature) {
  const score = feature.properties?.tree_priority_score;
  return {
    fillColor: priorityColor(score),
    fillOpacity: 0.72,
    color: "#444",
    weight: 0.4,
  };
}

function fmt(val, digits = 1) {
  if (val == null || val === "") return "N/A";
  const n = Number(val);
  return isNaN(n) ? val : n.toFixed(digits);
}

function fmtDist(val) {
  if (val == null || val === "") return "N/A";
  const n = Number(val);
  if (isNaN(n)) return "N/A";
  return n >= 1000 ? `${(n / 1000).toFixed(1)} km` : `${Math.round(n)} m`;
}

const MAX_RENDER_CELLS = 3000;

function MapBoundsUpdater({ bounds }) {
  const map = useMap();
  useEffect(() => {
    if (bounds) {
      map.fitBounds(bounds, { padding: [20, 20] });
    }
  }, [bounds, map]);
  return null;
}

export default function CountyDetailMap({ countyName }) {
  const [allData, setAllData]   = useState(null);
  const [status, setStatus]     = useState("loading");
  const [totalCells, setTotal]  = useState(0);
  const [minScore, setMinScore] = useState(0);
  const [bounds, setBounds]     = useState(null);
  const [stats, setStats]       = useState(null);
  const keyRef = useRef(0);

  const safe = safeName(countyName);
  const url  = `/processed/counties/${safe}/scored_sites.geojson`;

  useEffect(() => {
    setStatus("loading");
    setAllData(null);
    setMinScore(0);
    setBounds(null);
    setStats(null);
    fetch(url)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((d) => {
        const features = d.features || [];
        setTotal(features.length);

        const scores = features
          .map((f) => f.properties?.tree_priority_score)
          .filter((s) => s != null && !isNaN(Number(s)))
          .map(Number);

        if (scores.length > 0) {
          const sorted = [...scores].sort((a, b) => a - b);
          setStats({
            min:     sorted[0].toFixed(1),
            max:     sorted[sorted.length - 1].toFixed(1),
            mean:    (scores.reduce((a, b) => a + b, 0) / scores.length).toFixed(1),
            high:    scores.filter((s) => s >= 70).length,
            highest: scores.filter((s) => s >= 85).length,
          });
        }

        setBounds(computeLeafletBounds(d));
        setAllData(d);
        setStatus("ready");
        keyRef.current += 1;
      })
      .catch(() => setStatus("missing"));
  }, [countyName]);

  const displayData = useMemo(() => {
    if (!allData) return null;
    const filtered = allData.features.filter(
      (f) => (f.properties?.tree_priority_score ?? 0) >= minScore
    );
    const sorted = [...filtered].sort(
      (a, b) =>
        (b.properties?.tree_priority_score ?? 0) -
        (a.properties?.tree_priority_score ?? 0)
    );
    return { ...allData, features: sorted.slice(0, MAX_RENDER_CELLS) };
  }, [allData, minScore]);

  function onEachFeature(feature, layer) {
    const p = feature.properties || {};
    const score = fmt(p.tree_priority_score);
    const label = p.priority_label || "";
    const labelColor =
      label === "Very High Priority" ? "#800026" :
      label === "High Priority"      ? "#c0392b" :
      label === "Medium Priority"    ? "#e67e00" : "#666";

    const rows = [
      ["Canopy opp.",  fmt(p.canopy_opportunity_score)],
      ["Heat mitig.",  fmt(p.heat_mitigation_score)],
      ["Stormwater",   fmt(p.stormwater_benefit_score)],
      ["Community",    fmt(p.community_benefit_score)],
      ["Feasibility",  fmt(p.feasibility_score)],
      ["Long-term",    fmt(p.long_term_success_score)],
    ]
      .map(([k, v]) => `<tr><td style="color:#666;padding:1px 6px 1px 0">${k}</td><td style="text-align:right;padding:1px 0">${v}</td></tr>`)
      .join("");

    const stewardLine = p.stewardship_readiness_score != null
      ? `<div style="margin-top:4px;font-size:11px;color:#555">Stewardship: <strong>${fmt(p.stewardship_readiness_score, 0)}</strong> · Plantable: <strong>${fmt(p.plantable_percent, 0)}%</strong></div>`
      : "";

    const distLine =
      p.distance_to_stream_m != null
        ? `<div style="margin-top:3px;font-size:11px;color:#888">Stream: ${fmtDist(p.distance_to_stream_m)} · Road: ${fmtDist(p.distance_to_road_m)}</div>`
        : "";

    const html = `
      <div style="min-width:210px;font-family:system-ui,sans-serif">
        <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:2px">
          <strong style="font-size:13px">Cell #${p.cell_id ?? "?"}</strong>
          <span style="font-size:18px;font-weight:700;color:${priorityColor(p.tree_priority_score)};text-shadow:0 0 1px rgba(0,0,0,.3)">${score}</span>
        </div>
        <div style="font-size:11px;color:${labelColor};margin-bottom:6px;font-weight:600">${label}</div>
        <table style="font-size:12px;border-collapse:collapse;width:100%">${rows}</table>
        ${p.main_benefit ? `<div style="margin-top:5px;font-size:11px">Main benefit: <strong>${p.main_benefit}</strong></div>` : ""}
        ${p.is_recommended ? `<div style="margin-top:4px;font-size:11px;background:#e8f5e9;border-radius:3px;padding:2px 5px;color:#1b5e20;font-weight:600">✓ Recommended planting site</div>` : ""}
        ${p.recommended_trees ? `<div style="font-size:11px;color:#1b4d1b;margin-top:3px">Trees: ${p.recommended_trees}</div>` : ""}
        ${stewardLine}
        ${distLine}
      </div>
    `;

    layer.bindTooltip(html, { sticky: true, maxWidth: 260 });
    layer.on("mouseover", () => layer.setStyle({ weight: 2, fillOpacity: 0.95 }));
    layer.on("mouseout",  () => layer.setStyle({ weight: 0.4, fillOpacity: 0.72 }));
  }

  if (status === "loading") {
    return <div className="status-banner info">Loading {countyName} county data…</div>;
  }

  if (status === "missing") {
    return (
      <div className="status-banner warning">
        <strong>No county data found for {countyName}.</strong>
        <p>Run the county pipeline first:</p>
        <pre>python backend/run_county_pipeline.py "{countyName}"</pre>
        <p>Then refresh this page.</p>
      </div>
    );
  }

  const shown = displayData?.features?.length ?? 0;

  return (
    <div className="map-wrapper">
      <h2 className="map-title">{countyName} County — Planting Priority Sites</h2>
      <p className="map-disclaimer">
        These results identify candidate planting zones for review — not final planting approvals.
        Success depends on property permission, community support, long-term maintenance, species
        selection, utility conflicts, and field verification.
      </p>

      {stats && (
        <div className="county-score-stats">
          <div className="score-stat">
            <span className="score-stat-label">Total cells</span>
            <span className="score-stat-value">{totalCells.toLocaleString()}</span>
          </div>
          <div className="score-stat">
            <span className="score-stat-label">Mean score</span>
            <span className="score-stat-value">{stats.mean}</span>
          </div>
          <div className="score-stat">
            <span className="score-stat-label">Max score</span>
            <span className="score-stat-value">{stats.max}</span>
          </div>
          <div className="score-stat score-stat-high">
            <span className="score-stat-label">High priority (≥70)</span>
            <span className="score-stat-value">{stats.high.toLocaleString()}</span>
          </div>
          <div className="score-stat score-stat-highest">
            <span className="score-stat-label">Very High (≥85)</span>
            <span className="score-stat-value">{stats.highest.toLocaleString()}</span>
          </div>
        </div>
      )}

      <div className="map-controls">
        <label className="score-filter-label">
          Min score filter:
          <input
            type="range"
            min={0}
            max={90}
            step={5}
            value={minScore}
            onChange={(e) => setMinScore(Number(e.target.value))}
            className="score-slider"
          />
          <span className="score-slider-value">{minScore}</span>
        </label>
        <span className="map-showing-count">
          Showing {shown.toLocaleString()} of {totalCells.toLocaleString()} cells
          {shown >= MAX_RENDER_CELLS && (
            <span className="map-cap-note"> (capped at {MAX_RENDER_CELLS.toLocaleString()} for performance)</span>
          )}
        </span>
      </div>

      <MapContainer
        center={MD_CENTER}
        zoom={10}
        className="leaflet-map"
        scrollWheelZoom={true}
      >
        <TileLayer
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        />
        {bounds && <MapBoundsUpdater bounds={bounds} />}
        {displayData && (
          <GeoJSON
            key={`${countyName}-${minScore}`}
            data={displayData}
            style={cellStyle}
            onEachFeature={onEachFeature}
          />
        )}
      </MapContainer>

      <Legend />
    </div>
  );
}

function computeLeafletBounds(geojson) {
  let minLat = 90, maxLat = -90, minLng = 180, maxLng = -180;
  for (const f of geojson.features || []) {
    const coords = flatCoords(f.geometry);
    for (const [lng, lat] of coords) {
      if (lat < minLat) minLat = lat;
      if (lat > maxLat) maxLat = lat;
      if (lng < minLng) minLng = lng;
      if (lng > maxLng) maxLng = lng;
    }
  }
  return [[minLat, minLng], [maxLat, maxLng]];
}

function flatCoords(geometry) {
  if (!geometry) return [];
  const { type, coordinates } = geometry;
  if (type === "Point") return [coordinates];
  if (type === "LineString" || type === "MultiPoint") return coordinates;
  if (type === "Polygon" || type === "MultiLineString") return coordinates.flat();
  if (type === "MultiPolygon") return coordinates.flat(2);
  return [];
}

function Legend() {
  const steps = [
    { label: "85–100 · Very High Priority", color: "#800026" },
    { label: "70–84  · High Priority",      color: "#e31a1c" },
    { label: "55–69  · Medium Priority",    color: "#fd8d3c" },
    { label: "40–54  · Low Priority",       color: "#feb24c" },
    { label: "<40    · Not Recommended",    color: "#ffeda0" },
    { label: "0      · Not Plantable",      color: "#e0e0e0" },
  ];
  return (
    <div className="map-legend">
      <strong>Tree Priority Score</strong>
      {steps.map((s) => (
        <div key={s.label} className="legend-row">
          <span className="legend-swatch" style={{ background: s.color }} />
          <span>{s.label}</span>
        </div>
      ))}
    </div>
  );
}
