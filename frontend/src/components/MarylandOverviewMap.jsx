import React from "react";
import { MapContainer, TileLayer, GeoJSON } from "react-leaflet";

const MD_CENTER = [39.0, -76.7];
const MD_ZOOM = 8;

function countyColor(score) {
  if (score == null) return "#cccccc";
  if (score >= 80) return "#800026";
  if (score >= 65) return "#bd0026";
  if (score >= 50) return "#e31a1c";
  if (score >= 35) return "#fc4e2a";
  if (score >= 20) return "#fd8d3c";
  return "#fecc5c";
}

function countyStyle(feature) {
  const p = feature.properties || {};
  const score = p.tree_need_score ?? p.mean_score ?? null;
  return {
    fillColor: countyColor(score),
    fillOpacity: 0.7,
    color: "#333",
    weight: 1,
  };
}

function fmt(val, digits = 1) {
  if (val == null || val === "") return "N/A";
  const n = Number(val);
  return isNaN(n) ? val : n.toFixed(digits);
}

export default function MarylandOverviewMap({ data, onCountyClick }) {
  function onEachFeature(feature, layer) {
    const p    = feature.properties || {};
    const name = p.COUNTY_NAME || p.COUNTY || p.NAME || p.name || p.cntyname || "County";
    const score = p.tree_need_score ?? p.mean_score;
    const hasData = score != null;

    const tooltip = [
      `<strong>${name}</strong>`,
      hasData
        ? `Avg Priority Score: <strong>${fmt(score)}</strong>`
        : `<em>Not yet processed</em>`,
      hasData && p.max_score      ? `Max score: ${fmt(p.max_score)}` : "",
      hasData && p.total_cells    ? `Grid cells scored: ${p.total_cells.toLocaleString()}` : "",
      hasData && p.priority_label ? `Top benefit: ${p.priority_label}` : "",
    ]
      .filter(Boolean)
      .join("<br/>");

    layer.bindTooltip(tooltip, { sticky: true });

    layer.on("click", () => onCountyClick(name));
    layer.on("mouseover", () => layer.setStyle({ fillOpacity: 0.9, weight: 2 }));
    layer.on("mouseout",  () => layer.setStyle({ fillOpacity: 0.7, weight: 1 }));
  }

  return (
    <div className="map-wrapper">
      <h2 className="map-title">Maryland County Tree Need Scores</h2>
      <p className="map-subtitle">Click a county to view detailed planting priority sites.</p>

      <MapContainer
        center={MD_CENTER}
        zoom={MD_ZOOM}
        className="leaflet-map"
        scrollWheelZoom={true}
      >
        <TileLayer
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        />
        {data && (
          <GeoJSON
            key={JSON.stringify(data).length}
            data={data}
            style={countyStyle}
            onEachFeature={onEachFeature}
          />
        )}
      </MapContainer>

      <Legend />
    </div>
  );
}

function Legend() {
  const steps = [
    { label: "80–100 (Highest need)", color: "#800026" },
    { label: "65–80",                 color: "#bd0026" },
    { label: "50–65",                 color: "#e31a1c" },
    { label: "35–50",                 color: "#fc4e2a" },
    { label: "20–35",                 color: "#fd8d3c" },
    { label: "0–20 (Lowest need)",    color: "#fecc5c" },
  ];
  return (
    <div className="map-legend">
      <strong>Tree Need Score</strong>
      {steps.map((s) => (
        <div key={s.label} className="legend-row">
          <span className="legend-swatch" style={{ background: s.color }} />
          <span>{s.label}</span>
        </div>
      ))}
    </div>
  );
}
