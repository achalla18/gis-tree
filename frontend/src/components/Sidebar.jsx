import React from "react";

// All 24 Maryland counties — fallback list when statewide GeoJSON isn't loaded yet
const MD_COUNTIES = [
  "Allegany", "Anne Arundel", "Baltimore", "Baltimore City", "Calvert",
  "Caroline", "Carroll", "Cecil", "Charles", "Dorchester", "Frederick",
  "Garrett", "Harford", "Howard", "Kent", "Montgomery", "Prince George's",
  "Queen Anne's", "Saint Mary's", "Somerset", "Talbot", "Washington",
  "Wicomico", "Worcester",
];

function getScore(p) {
  const v = p?.tree_need_score ?? p?.mean_score;
  return v != null ? Number(v) : null;
}

export default function Sidebar({ view, selectedCounty, statewideData, dataStatus, onCountySelect }) {
  const features = statewideData?.features ?? [];

  const sorted = [...features].sort((a, b) => {
    const sa = getScore(a.properties);
    const sb = getScore(b.properties);
    if (sb !== null && sa !== null) return sb - sa;
    if (sb !== null) return 1;
    if (sa !== null) return -1;
    const na = a.properties?.COUNTY_NAME || a.properties?.COUNTY || a.properties?.NAME || "";
    const nb = b.properties?.COUNTY_NAME || b.properties?.COUNTY || b.properties?.NAME || "";
    return na.localeCompare(nb);
  });

  // County names from GeoJSON if available, otherwise use hardcoded list
  const countyNames =
    sorted.length > 0
      ? sorted.map((f) => {
          const p = f.properties || {};
          return p.COUNTY_NAME || p.COUNTY || p.NAME || p.name || p.cntyname || "";
        }).filter(Boolean)
      : MD_COUNTIES;

  const showCountyList     = dataStatus === "ready" && view === "overview";
  const showCountySelector = ["county", "top-sites", "data-status"].includes(view);

  return (
    <aside className="sidebar">
      <div className="sidebar-section">
        <h3>About</h3>
        <p>
          TreeGIS Maryland ranks tree planting zones by environmental
          need, community benefit, and feasibility using  Maryland public
          data sources.
        </p>
      </div>

      {dataStatus === "missing" && view === "overview" && (
        <div className="sidebar-section sidebar-warning">
          <h3>No overview data yet</h3>
          <p>Run the county pipeline to populate the map:</p>
          <pre>python backend/run_county_pipeline.py Frederick</pre>
          <p style={{ marginTop: 6 }}>
            Then switch to the <strong>County Detail</strong> tab to explore results.
          </p>
        </div>
      )}

      {showCountyList && sorted.length > 0 && (
        <div className="sidebar-section">
          <h3>Counties by Tree Need</h3>
          <p className="sidebar-hint">Click a county to view detail.</p>
          <ul className="county-list">
            {sorted.map((f, i) => {
              const p        = f.properties || {};
              const name     = p.COUNTY_NAME || p.COUNTY || p.NAME || p.name || p.cntyname || `County ${i + 1}`;
              const rawScore = getScore(p);
              const score    = rawScore !== null ? rawScore.toFixed(1) : "—";
              const label    = p.priority_label ?? "";
              const isSelected = name === selectedCounty;
              return (
                <li
                  key={name}
                  className={`county-list-item${isSelected ? " county-selected" : ""}`}
                  onClick={() => onCountySelect(name)}
                  title={label}
                >
                  <span className="county-rank">#{p.priority_rank ?? i + 1}</span>
                  <span className="county-name">{name}</span>
                  <span className="county-score">{score}</span>
                </li>
              );
            })}
          </ul>
        </div>
      )}

      {showCountySelector && (
        <div className="sidebar-section">
          <h3>County</h3>
          {selectedCounty ? (
            <>
              <p className="selected-county-name">{selectedCounty}</p>
              <button className="back-btn" onClick={() => onCountySelect(null)}>
                ← Back to overview
              </button>
            </>
          ) : (
            <p className="sidebar-hint">Select a county to view detailed data.</p>
          )}
          <select
            className="county-select"
            value={selectedCounty || ""}
            onChange={(e) => e.target.value && onCountySelect(e.target.value)}
          >
            <option value="">Select a county…</option>
            {countyNames.map((name) => {
              const feat  = sorted.find((f) => {
                const p = f.properties || {};
                return (p.COUNTY_NAME || p.COUNTY || p.NAME || p.name || p.cntyname) === name;
              });
              const s = feat ? getScore(feat.properties) : null;
              const suffix = s !== null ? ` — ${s.toFixed(1)}` : "";
              return (
                <option key={name} value={name}>
                  {name}{suffix}
                </option>
              );
            })}
          </select>
        </div>
      )}

      <div className="sidebar-section">
        <h3>Data Sources</h3>
        <ul className="data-source-list">
          <li>Maryland iMAP ArcGIS REST APIs</li>
          <li>Maryland 30m Canopy Cover Raster</li>
          <li>Chesapeake Bay Program LULC</li>
          <li>SSURGO Soils (optional)</li>
        </ul>
      </div>
    </aside>
  );
}
