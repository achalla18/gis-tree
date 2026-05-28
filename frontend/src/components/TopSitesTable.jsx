import React, { useState, useEffect } from "react";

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
  { key: "priority_rank",       label: "Rank",        numeric: true  },
  { key: "cell_id",             label: "Cell ID",      numeric: false },
  { key: "tree_priority_score", label: "Score",        numeric: true  },
  { key: "priority_label",      label: "Priority",     numeric: false },
  { key: "main_benefit",        label: "Main Benefit", numeric: false },
  { key: "canopy_gap_score",    label: "Canopy Gap",   numeric: true  },
  { key: "impervious_score",    label: "Impervious",   numeric: true  },
  { key: "stormwater_score",    label: "Stormwater",   numeric: true  },
  { key: "community_score",     label: "Community",    numeric: true  },
  { key: "feasibility_score",   label: "Feasibility",  numeric: true  },
  { key: "recommended_trees",   label: "Recommended Trees", numeric: false },
];

export default function TopSitesTable({ countyName }) {
  const [rows, setRows]     = useState([]);
  const [status, setStatus] = useState("loading");

  const safe = safeName(countyName);
  const url  = `/processed/counties/${safe}/top_sites.csv`;

  useEffect(() => {
    setStatus("loading");
    setRows([]);
    fetch(url)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.text();
      })
      .then((text) => { setRows(parseCSV(text)); setStatus("ready"); })
      .catch(() => setStatus("missing"));
  }, [countyName]);

  if (status === "loading") {
    return <div className="status-banner info">Loading top sites table…</div>;
  }

  if (status === "missing") {
    return (
      <div className="status-banner warning">
        Top sites CSV not found for {countyName}. Run the county pipeline first.
      </div>
    );
  }

  return (
    <div className="table-wrapper">
      <h3>Top Planting Sites — {countyName}</h3>
      <p className="table-subtitle">{rows.length} sites shown</p>
      <div className="table-scroll">
        <table className="sites-table">
          <thead>
            <tr>
              {DISPLAY_COLS.map((c) => (
                <th key={c.key}>{c.label}</th>
              ))}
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
    </div>
  );
}
