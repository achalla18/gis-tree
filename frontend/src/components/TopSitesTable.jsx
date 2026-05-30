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
  return isNaN(n) ? (val || "—") : n.toFixed(digits);
}

function fmtDist(val) {
  if (val == null || val === "") return "—";
  const n = Number(val);
  if (isNaN(n)) return "—";
  return n >= 1000 ? `${(n / 1000).toFixed(1)} km` : `${Math.round(n)} m`;
}

const DISPLAY_COLS = [
  { key: "rank",                        label: "Rank",          numeric: true,  fmt: (v) => fmtNum(v, 0) },
  { key: "tree_priority_score",         label: "Score",         numeric: true,  fmt: (v) => fmtNum(v, 1) },
  { key: "priority_label",              label: "Priority",      numeric: false, fmt: (v) => v || "—" },
  { key: "main_benefit",                label: "Main Benefit",  numeric: false, fmt: (v) => v || "—" },
  { key: "is_recommended",              label: "Recommended",   numeric: true,  fmt: (v) => v === "1" ? "✓" : "—" },
  { key: "canopy_opportunity_score",    label: "Canopy Opp.",   numeric: true,  fmt: (v) => fmtNum(v, 1) },
  { key: "heat_mitigation_score",       label: "Heat",          numeric: true,  fmt: (v) => fmtNum(v, 1) },
  { key: "stormwater_benefit_score",    label: "Stormwater",    numeric: true,  fmt: (v) => fmtNum(v, 1) },
  { key: "community_benefit_score",     label: "Community",     numeric: true,  fmt: (v) => fmtNum(v, 1) },
  { key: "feasibility_score",           label: "Feasibility",   numeric: true,  fmt: (v) => fmtNum(v, 1) },
  { key: "long_term_success_score",     label: "Long-Term",     numeric: true,  fmt: (v) => fmtNum(v, 1) },
  { key: "stewardship_readiness_score", label: "Stewardship",   numeric: true,  fmt: (v) => fmtNum(v, 0) },
  { key: "plantable_percent",           label: "Plantable %",   numeric: true,  fmt: (v) => fmtNum(v, 0) },
  { key: "canopy_percent",              label: "Canopy %",      numeric: true,  fmt: (v) => fmtNum(v, 0) },
  { key: "distance_to_stream_m",        label: "To Stream",     numeric: true,  fmt: (v) => fmtDist(v) },
  { key: "distance_to_school_m",        label: "To School",     numeric: true,  fmt: (v) => fmtDist(v) },
  { key: "recommended_trees",           label: "Suggested Trees", numeric: false, fmt: (v) => v || "—" },
];

const BENEFIT_OPTIONS = [
  "All",
  "Canopy opportunity",
  "Heat mitigation",
  "Stormwater benefit",
  "Community benefit",
  "Feasibility",
  "Long-term success",
];

function scoreColor(val) {
  const n = Number(val);
  if (isNaN(n)) return "";
  if (n >= 85) return "#800026";
  if (n >= 70) return "#c0392b";
  if (n >= 55) return "#e67e00";
  return "#555";
}

export default function TopSitesTable({ countyName }) {
  const [allRows, setAllRows]   = useState([]);
  const [status, setStatus]     = useState("loading");
  const [minScore, setMinScore] = useState("");
  const [benefit, setBenefit]   = useState("All");
  const [sortCol, setSortCol]   = useState("rank");
  const [sortAsc, setSortAsc]   = useState(true);

  const safe   = safeName(countyName);
  const csvUrl = `/processed/counties/${safe}/top_sites.csv`;

  useEffect(() => {
    setStatus("loading");
    setAllRows([]);
    setMinScore("");
    setBenefit("All");
    setSortCol("rank");
    setSortAsc(true);
    fetch(csvUrl)
      .then((r) => { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then((text) => { setAllRows(parseCSV(text)); setStatus("ready"); })
      .catch(() => setStatus("missing"));
  }, [countyName]);

  // Only include columns that have at least one real value
  const activeCols = useMemo(() => {
    if (allRows.length === 0) return DISPLAY_COLS;
    return DISPLAY_COLS.filter((col) =>
      allRows.some((r) => r[col.key] != null && r[col.key] !== "" && r[col.key] !== "nan")
    );
  }, [allRows]);

  function handleSort(key) {
    if (sortCol === key) {
      setSortAsc((a) => !a);
    } else {
      setSortCol(key);
      setSortAsc(key === "rank");
    }
  }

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
    // Sort
    const col = DISPLAY_COLS.find((c) => c.key === sortCol);
    filtered = [...filtered].sort((a, b) => {
      const av = a[sortCol] ?? "";
      const bv = b[sortCol] ?? "";
      if (col?.numeric) {
        const an = parseFloat(av), bn = parseFloat(bv);
        const diff = (isNaN(an) ? -Infinity : an) - (isNaN(bn) ? -Infinity : bn);
        return sortAsc ? diff : -diff;
      }
      return sortAsc
        ? String(av).localeCompare(String(bv))
        : String(bv).localeCompare(String(av));
    });
    return filtered;
  }, [allRows, minScore, benefit, sortCol, sortAsc]);

  if (status === "loading") {
    return <div className="status-banner info">Loading top sites for {countyName}…</div>;
  }

  if (status === "missing") {
    return (
      <div className="status-banner warning">
        <strong>No top sites data found for {countyName}.</strong>
        <p>Run the county pipeline first:</p>
        <pre>python backend/run_county_pipeline.py "{countyName}"</pre>
      </div>
    );
  }

  return (
    <div className="table-wrapper">
      <div className="table-header-row">
        <div>
          <h3>Top Planting Sites — {countyName}</h3>
          <p className="table-subtitle">
            {rows.length} of {allRows.length} sites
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
              min={0}
              max={100}
              step={1}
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
              {BENEFIT_OPTIONS.map((b) => (
                <option key={b}>{b}</option>
              ))}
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
                {activeCols.map((c) => (
                  <th
                    key={c.key}
                    onClick={() => handleSort(c.key)}
                    className={sortCol === c.key ? "sorted" : ""}
                    style={{ cursor: "pointer", userSelect: "none" }}
                  >
                    {c.label}
                    {sortCol === c.key ? (sortAsc ? " ↑" : " ↓") : ""}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => (
                <tr key={i}>
                  {activeCols.map((c) => (
                    <td
                      key={c.key}
                      style={
                        c.key === "tree_priority_score"
                          ? { color: scoreColor(row[c.key]), fontWeight: 700 }
                          : {}
                      }
                    >
                      {c.fmt(row[c.key])}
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
