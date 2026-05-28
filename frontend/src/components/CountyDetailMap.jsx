import React, { useState, useEffect } from "react";
import { MapContainer, TileLayer, GeoJSON } from "react-leaflet";

const MD_CENTER = [39.0, -76.7];

function safeName(county) {
  return county.replace(/'/g, "").replace(/\./g, "").replace(/ /g, "_");
}

function priorityColor(score) {
  if (score == null) return "#cccccc";
  if (score >= 80) return "#800026";
  if (score >= 60) return "#e31a1c";
  if (score >= 40) return "#fd8d3c";
  return "#fecc5c";
}

function cellStyle(feature) {
  const score = feature.properties?.tree_priority_score;
  return {
    fillColor: priorityColor(score),
    fillOpacity: 0.65,
    color: "#555",
    weight: 0.5,
  };
}

function fmt(val, digits = 1) {
  if (val == null || val === "") return "N/A";
  const n = Number(val);
  return isNaN(n) ? val : n.toFixed(digits);
}

export default function CountyDetailMap({ countyName }) {
  const [data, setData]     = useState(null);
  const [status, setStatus] = useState("loading");

  const safe = safeName(countyName);
  const url  = `/processed/counties/${safe}/scored_sites.geojson`;

  useEffect(() => {
    setStatus("loading");
    setData(null);
    fetch(url)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((d) => { setData(d); setStatus("ready"); })
      .catch(() => setStatus("missing"));
  }, [countyName]);

  function onEachFeature(feature, layer) {
    const p = feature.properties || {};

    const tooltip = [
      `<strong>Cell ${p.cell_id ?? "?"} — Priority: ${fmt(p.tree_priority_score)}</strong>`,
      p.priority_label ? `<em>${p.priority_label}</em>` : "",
      p.main_benefit   ? `Main benefit: ${p.main_benefit}` : "",
      `<hr style="margin:4px 0"/>`,
      `Canopy gap:  ${fmt(p.canopy_gap_score)}`,
      `Impervious:  ${fmt(p.impervious_score)}`,
      `Heat score:  ${fmt(p.heat_score)}`,
      `Stormwater:  ${fmt(p.stormwater_score)}`,
      `Community:   ${fmt(p.community_score)}`,
      `Feasibility: ${fmt(p.feasibility_score)}`,
      `<hr style="margin:4px 0"/>`,
      `Trees: ${p.recommended_trees || "N/A"}`,
    ]
      .filter(Boolean)
      .join("<br/>");

    layer.bindTooltip(tooltip, { sticky: true });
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

  const bounds = data ? computeBounds(data) : null;

  return (
    <div className="map-wrapper">
      <h2 className="map-title">{countyName} County — Planting Priority Sites</h2>
      <p className="map-subtitle">
        250m × 250m grid cells scored by canopy gap, impervious surface, heat
        proxy, stormwater benefit, community proximity, and feasibility.
      </p>

      <MapContainer
        center={bounds ? bounds.center : MD_CENTER}
        zoom={bounds ? bounds.zoom : 10}
        className="leaflet-map"
        scrollWheelZoom={true}
      >
        <TileLayer
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        />
        {data && (
          <GeoJSON
            key={countyName}
            data={data}
            style={cellStyle}
            onEachFeature={onEachFeature}
          />
        )}
      </MapContainer>

      <Legend />
    </div>
  );
}

function computeBounds(geojson) {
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
  return { center: [(minLat + maxLat) / 2, (minLng + maxLng) / 2], zoom: 11 };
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
    { label: "80–100 (Highest priority)", color: "#800026" },
    { label: "60–80",                     color: "#e31a1c" },
    { label: "40–60",                     color: "#fd8d3c" },
    { label: "0–40 (Lower priority)",     color: "#fecc5c" },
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
