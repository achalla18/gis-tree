import React from "react";

export default function Sidebar({ view, selectedCounty, statewideData, dataStatus, onCountySelect }) {
  const features = statewideData?.features ?? [];
  const sorted = [...features].sort(
    (a, b) => (b.properties?.tree_need_score ?? 0) - (a.properties?.tree_need_score ?? 0)
  );

  const showCountySelector = dataStatus === "ready" &&
    ["county", "top-sites", "data-status"].includes(view);
  const showCountyList = dataStatus === "ready" && view === "overview";

  return (
    <aside className="sidebar">
      <div className="sidebar-section">
        <h3>About</h3>
        <p>
          TreePrioritize Maryland ranks tree planting zones by environmental
          need, community benefit, and feasibility using real Maryland public
          GIS data. No scores are invented.
        </p>
      </div>

      {dataStatus === "missing" && (
        <div className="sidebar-section sidebar-warning">
          <h3>Setup required</h3>
          <p>No processed outputs found. Check project status:</p>
          <pre>python backend/project_status.py</pre>
        </div>
      )}

      {showCountyList && (
        <div className="sidebar-section">
          <h3>Counties by Tree Need</h3>
          <p className="sidebar-hint">Click to view county detail.</p>
          <ul className="county-list">
            {sorted.map((f, i) => {
              const p     = f.properties || {};
              const name  = p.COUNTY_NAME || p.NAME || p.name || p.cntyname || `County ${i + 1}`;
              const score = p.tree_need_score != null ? Number(p.tree_need_score).toFixed(1) : "—";
              const label = p.priority_label ?? "";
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
                ← Back to statewide
              </button>
            </>
          ) : (
            <p className="sidebar-hint">Select a county to view detailed data.</p>
          )}
          {sorted.length > 0 && (
            <select
              className="county-select"
              value={selectedCounty || ""}
              onChange={(e) => e.target.value && onCountySelect(e.target.value)}
            >
              <option value="">Select a county…</option>
              {sorted.map((f) => {
                const p    = f.properties || {};
                const name = p.COUNTY_NAME || p.NAME || p.name || p.cntyname || "";
                const score = p.tree_need_score != null
                  ? ` — ${Number(p.tree_need_score).toFixed(1)}`
                  : "";
                return <option key={name} value={name}>{name}{score}</option>;
              })}
            </select>
          )}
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
