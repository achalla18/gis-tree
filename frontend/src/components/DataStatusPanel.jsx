import React, { useState, useEffect } from "react";

function safeName(county) {
  return county ? county.replace(/'/g, "").replace(/\./g, "").replace(/ /g, "_") : "";
}

function useFetch(url) {
  const [data, setData]   = useState(null);
  const [status, setStatus] = useState("loading");
  useEffect(() => {
    if (!url) { setStatus("skipped"); return; }
    setStatus("loading");
    setData(null);
    fetch(url)
      .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then((d) => { setData(d); setStatus("ok"); })
      .catch(() => setStatus("missing"));
  }, [url]);
  return { data, status };
}

function StatusIcon({ status }) {
  if (status === "ok")      return <span className="status-icon ok">✓</span>;
  if (status === "missing") return <span className="status-icon missing">✗</span>;
  if (status === "loading") return <span className="status-icon loading">…</span>;
  return null;
}

function MetaSection({ title, metadata, summary, scope }) {
  const hasData = metadata?.status === "ok" || summary?.status === "ok";
  const missing = metadata?.status === "missing" && summary?.status === "missing";

  if (missing) {
    return (
      <div className="data-status-block missing">
        <div className="data-status-block-header">
          <StatusIcon status="missing" />
          <strong>{title}</strong>
          <span className="data-status-not-run">Not yet run</span>
        </div>
        {scope === "statewide" && (
          <div className="data-status-cmd">
            <code>python backend/run_statewide_pipeline.py</code>
          </div>
        )}
        {scope === "county" && (
          <div className="data-status-cmd">
            <code>python backend/run_county_pipeline.py "{title}"</code>
          </div>
        )}
      </div>
    );
  }

  const m = metadata?.data;
  const s = summary?.data;

  return (
    <div className="data-status-block ok">
      <div className="data-status-block-header">
        <StatusIcon status="ok" />
        <strong>{title}</strong>
        {m?.created_at && (
          <span className="data-status-timestamp">
            {new Date(m.created_at).toLocaleString()}
          </span>
        )}
      </div>

      {m?.grid_size_meters && (
        <p className="data-status-detail">Grid size: {m.grid_size_meters}m × {m.grid_size_meters}m</p>
      )}

      {scope === "county" && m?.input_files && (
        <div className="data-status-raster-info">
          {m.input_files.canopy && (
            <p className="data-status-detail">
              <span className="data-status-raster-label">Canopy:</span>{" "}
              {m.input_files.canopy.split(/[/\\]/).pop()}
            </p>
          )}
          {m.input_files.landcover && (
            <p className="data-status-detail">
              <span className="data-status-raster-label">Landcover:</span>{" "}
              {m.input_files.landcover.split(/[/\\]/).pop()}
            </p>
          )}
        </div>
      )}

      {s && scope === "statewide" && (
        <div className="data-status-stats">
          <span>{s.total_counties} counties</span>
          <span>Highest need: <strong>{s.highest_need_county}</strong> ({s.highest_need_score})</span>
          <span>Mean score: {s.mean_need_score}</span>
        </div>
      )}

      {s && scope === "county" && (
        <div className="data-status-stats">
          <span>{s.total_cells?.toLocaleString()} cells</span>
          <span>Mean score: {s.mean_score}</span>
          <span>Max score: {s.max_score}</span>
          {s.top_main_benefit && <span>Top benefit: {s.top_main_benefit}</span>}
          {s.top_recommended_trees?.length > 0 && (
            <span>Top trees: {s.top_recommended_trees.join(", ")}</span>
          )}
        </div>
      )}

      {m?.notes?.length > 0 && (
        <ul className="data-status-notes">
          {m.notes.map((note, i) => <li key={i}>{note}</li>)}
        </ul>
      )}
    </div>
  );
}

export default function DataStatusPanel({ selectedCounty }) {
  const statewideMetadata = useFetch("/processed/statewide/metadata.json");
  const statewideSummary  = useFetch("/processed/statewide/summary.json");

  const safe = safeName(selectedCounty);
  const countyMetadata = useFetch(safe ? `/processed/counties/${safe}/metadata.json` : null);
  const countySummary  = useFetch(safe ? `/processed/counties/${safe}/summary.json`  : null);

  return (
    <div className="data-status-panel">
      <h2 className="panel-title">Data Status</h2>
      <p className="panel-subtitle">
        Shows whether pipeline outputs have been generated and when they were last run.
      </p>

      <MetaSection
        title="Statewide (all 24 counties)"
        metadata={statewideMetadata}
        summary={statewideSummary}
        scope="statewide"
      />

      {selectedCounty ? (
        <MetaSection
          title={selectedCounty}
          metadata={countyMetadata}
          summary={countySummary}
          scope="county"
        />
      ) : (
        <div className="data-status-block neutral">
          <p>Select a county in the sidebar to check its processing status.</p>
        </div>
      )}

      <div className="data-status-commands">
        <h3>Quick reference</h3>
        <p>Check project status:</p>
        <pre>python backend/project_status.py</pre>
        <p>Validate all inputs:</p>
        <pre>python backend/validate_data.py --scoring</pre>
        <p>Run statewide pipeline:</p>
        <pre>python backend/run_statewide_pipeline.py</pre>
        <p>Run county pipeline:</p>
        <pre>python backend/run_county_pipeline.py Frederick --grid-size 250</pre>
      </div>
    </div>
  );
}
