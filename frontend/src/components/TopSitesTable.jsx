import React, { useState, useEffect, useMemo } from "react";

function safeName(county) {
  return county.replace(/'/g, "").replace(/\./g, "").replace(/ /g, "_");
}

function parseCSV(text) {
  const lines = text.trim().split("\n");
  if (lines.length < 2) return [];
  const headers = lines[0].split(",").map((h) => h.trim().replace(/"/g, ""));
  return lines.slice(1).map((line) => {
    const values = line.split(",").map((v) => v.trim().replace(/"/g, ""));
    return Object.fromEntries(headers.map((h, i) => [h, values[i] ?? ""]));
  });
}

function fmtNum(val, digits = 1) {
  if (val == null || val === "") return "—";
  const n = Number(val);
  return isNaN(n) ? val : n.toFixed(digits);
}

const DISPLAY_COLS = [
  { key: "rank",               label: "Rank",          numeric: true  },
  { key: "tree_priority_score",label: "Score",         numeric: true  },
  { key: "priority_label",     label: "Priority",      numeric: false },
  { key: "main_benefit",       label: "Main Benefit",  numeric: false },
  { key: "canopy_gap_score",   label: "Canopy Gap",    numeric: true  },
  { key: "impervious_score",   label: "Impervious",    numeric: true  },
  { key: "stormwater_score",   label: "Stormwater",    numeric: true  },
  { key: "community_score",    label: "Community",     numeric: true  },
  { key: "feasibility_score",  label: "Feasibility",   numeric: true  },
  { key: "recommended_trees",  label: "Recommended Trees", numeric: false },
];

const BENEFIT_OPTIONS = [
  "All",
  "Canopy gap",
  "Impervious surface",
  "Heat reduction",
  "Stormwater",
  "Community benefit",
  "Feasibility",
];

export default function TopSitesTable({ countyName }) {
  const [allRows, setAllRows] = useState([]);
  const [status, setStatus]   = useState("loading");
  const [minScore, setMinScore]   = useState("");
  const [benefit, setBenefit]     = useState("All");

  const safe = safeName(countyName);
  const csvUrl = `/processed/counties/${safe}/top_sites.csv`;

  useEffect(() => {
    setStatus("loading");
    setAllRows([]);
    fetch(csvUrl)
      .then((r) => { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then((text) => { setAllRows(parseCSV(text)); setStatus("ready"); })
      .catch(() => setStatus("missing"));
  }, [countyName]);

  const rows = useMemo(() => {
    let filtered = allRows;
    const min = parseFloat(minScore);
    if (!isNaN(min)) {
      filtered = filtered.filter((r) => Number(r.tree_priority_score) >= min);
    }
    if (benefit !== "All") {
      filtered = filtered.filter((r) =>
        (r.main_benefit || "").toLowerCase().includes(benefit.toLowerCase())
      );
    }
    return filtered;
  }, [allRows, minScore, benefit]);

  if (status === "loading") {
    return <div className="status-banner info">Loading top sites for {countyName}…</div>;
  }

  if (status === "missing") {
    return (
      <div className="status-banner warning">
        <strong>No top sites data found for {countyName}.</strong>
        <p>Run the county pipeline first:</p>
        <pre>python backend/run_county_pipeline.py "{countyName}" --top-n 50</pre>
      </div>
    );
  }

  return (
    <div className="table-wrapper">
      <div className="table-header-row">
        <div>
          <h3>Top Planting Sites — {countyName}</h3>
          <p className="table-subtitle">
            {rows.length} of {allRows.length} sites shown
            {allRows.length > 0 && (
              <> · <a href={csvUrl} download>Download CSV</a></>
            )}
          </p>
        </div>
        <div className="table-filters">
          <label>
            Min score:
            <input
              type="number"
              className="filter-input"
              placeholder="e.g. 60"
              value={minScore}
              min={0} max={100} step={1}
              onChange={(e) => setMinScore(e.target.value)}
            />
          </label>
          <label>
            Main benefit:
            <select
              className="filter-select"
              value={benefit}
              onChange={(e) => setBenefit(e.target.value)}
            >
              {BENEFIT_OPTIONS.map((b) => <option key={b}>{b}</option>)}
            </select>
          </label>
        </div>
      </div>

      {rows.length === 0 ? (
        <p className="table-empty">No sites match the current filters.</p>
      ) : (
        <div className="table-scroll">
          <table className="sites-table">
            <thead>
              <tr>
                {DISPLAY_COLS.map((c) => <th key={c.key}>{c.label}</th>)}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => (
                <tr key={i}>
                  {DISPLAY_COLS.map((c) => (
                    <td key={c.key}>
                      {c.numeric ? fmtNum(row[c.key]) : (row[c.key] || "—")}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
