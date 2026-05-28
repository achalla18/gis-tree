import React from "react";

export default function Sidebar({ view, selectedCounty, statewideData, dataStatus, onCountySelect }) {
  return (
    <aside className="sidebar">
      <div className="sidebar-section">
        <h3>About</h3>
        <p>
          TreePrioritize Maryland ranks planting locations by environmental
          need, community benefit, and planting feasibility using real public
          GIS data.
        </p>
      </div>

      {dataStatus === "missing" && (
        <div className="sidebar-section sidebar-warning">
          <h3>Data Missing</h3>
          <p>Processed output files not found.</p>
          <p>Run the pipeline first:</p>
          <pre>python backend/download_data.py --all</pre>
          <pre>python backend/run_statewide_pipeline.py</pre>
        </div>
      )}

      {dataStatus === "ready" && view === "overview" && statewideData && (
        <CountyList data={statewideData} onCountySelect={onCountySelect} selectedCounty={selectedCounty} />
      )}

      {dataStatus === "ready" && view === "county" && selectedCounty && (
        <div className="sidebar-section">
          <h3>Selected County</h3>
          <p className="selected-county-name">{selectedCounty}</p>
          <button className="back-btn" onClick={() => onCountySelect(null)}>
            ← Back to statewide
          </button>
        </div>
      )}

      <div className="sidebar-section">
        <h3>Data Sources</h3>
        <ul className="data-source-list">
          <li>Maryland iMAP ArcGIS REST APIs</li>
          <li>Chesapeake Bay Program LULC</li>
          <li>SSURGO Soils (optional)</li>
        </ul>
      </div>
    </aside>
  );
}

function CountyList({ data, onCountySelect, selectedCounty }) {
  const features = data?.features ?? [];
  const sorted = [...features].sort((a, b) => {
    const sa = a.properties?.tree_need_score ?? 0;
    const sb = b.properties?.tree_need_score ?? 0;
    return sb - sa;
  });

  return (
    <div className="sidebar-section">
      <h3>Counties by Tree Need</h3>
      <ul className="county-list">
        {sorted.map((f, i) => {
          const p = f.properties || {};
          const name = p.COUNTY_NAME || p.NAME || p.name || `County ${i + 1}`;
          const score = p.tree_need_score != null ? p.tree_need_score.toFixed(1) : "—";
          const isSelected = name === selectedCounty;
          return (
            <li
              key={name}
              className={`county-list-item${isSelected ? " county-selected" : ""}`}
              onClick={() => onCountySelect(name)}
            >
              <span className="county-rank">#{p.priority_rank ?? i + 1}</span>
              <span className="county-name">{name}</span>
              <span className="county-score">{score}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
