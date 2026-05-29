import React, { useState, useEffect } from "react";
import Sidebar from "./components/Sidebar.jsx";
import MarylandOverviewMap from "./components/MarylandOverviewMap.jsx";
import CountyDetailMap from "./components/CountyDetailMap.jsx";
import TopSitesTable from "./components/TopSitesTable.jsx";
import MethodologyPanel from "./components/MethodologyPanel.jsx";
import DataStatusPanel from "./components/DataStatusPanel.jsx";

const STATEWIDE_GEOJSON = "/processed/statewide/county_summary.geojson";

const TABS = [
  { id: "overview",    label: "Maryland Overview" },
  { id: "county",      label: "County Detail" },
  { id: "top-sites",   label: "Top Sites" },
  { id: "methodology", label: "Methodology" },
  { id: "data-status", label: "Data Status" },
];

export default function App() {
  const [view, setView]                 = useState("overview");
  const [selectedCounty, setSelectedCounty] = useState(null);
  const [statewideData, setStatewideData]   = useState(null);
  const [dataStatus, setDataStatus]         = useState("loading");

  useEffect(() => {
    fetch(STATEWIDE_GEOJSON)
      .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then((d) => { setStatewideData(d); setDataStatus("ready"); })
      .catch(() => setDataStatus("missing"));
  }, []);

  function handleCountyClick(name) {
    setSelectedCounty(name);
    setView("county");
  }

  const countyTabsNeedSelection = ["county", "top-sites"].includes(view) && !selectedCounty;

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-header-brand">
          <h1>TreePrioritize Maryland</h1>
          <p className="app-tagline">
            GIS decision-support for high-impact tree planting
          </p>
        </div>
        <nav className="app-nav">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              className={view === tab.id ? "nav-btn active" : "nav-btn"}
              onClick={() => setView(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </header>

      <div className="app-body">
        <Sidebar
          view={view}
          selectedCounty={selectedCounty}
          statewideData={statewideData}
          dataStatus={dataStatus}
          onCountySelect={handleCountyClick}
        />

        <main className="app-main">
          {dataStatus === "loading" && (
            <div className="status-banner info">Loading statewide data…</div>
          )}

          {dataStatus === "missing" && view !== "methodology" && view !== "data-status" && (
            <SetupInstructions />
          )}

          {countyTabsNeedSelection && (
            <div className="status-banner info">
              Select a county from the sidebar or click one on the Overview map.
            </div>
          )}

          {view === "overview" && dataStatus === "ready" && (
            <MarylandOverviewMap data={statewideData} onCountyClick={handleCountyClick} />
          )}

          {view === "county" && selectedCounty && (
            <CountyDetailMap countyName={selectedCounty} />
          )}

          {view === "top-sites" && selectedCounty && (
            <TopSitesTable countyName={selectedCounty} />
          )}

          {view === "methodology" && <MethodologyPanel />}

          {view === "data-status" && (
            <DataStatusPanel selectedCounty={selectedCounty} />
          )}
        </main>
      </div>
    </div>
  );
}

function SetupInstructions() {
  return (
    <div className="setup-instructions">
      <h2>Setup Required</h2>
      <p>
        No processed data was found. TreePrioritize Maryland uses{" "}
        <strong>real GIS data</strong> — it never generates synthetic scores.
        Follow the steps below to download and process the data.
      </p>

      <h3>Step 1 — Check project status</h3>
      <pre>python backend/project_status.py</pre>

      <h3>Step 2 — Install Python dependencies</h3>
      <pre>pip install -r requirements.txt</pre>

      <h3>Step 3 — Download public GIS data</h3>
      <pre>python backend/download_data.py --all</pre>

      <h3>Step 4 — Manually download rasters</h3>
      <p>Two rasters must be downloaded manually:</p>
      <ul>
        <li>
          <code>data/raw/canopy/maryland_canopy.tif</code> — Maryland 30m canopy
          cover from Maryland iMAP ImageServer
        </li>
        <li>
          <code>data/raw/landcover/chesapeake_lulc.tif</code> — Chesapeake Bay
          Program LULC from the Chesapeake Conservancy
        </li>
      </ul>
      <p>See <code>docs/datasets.md</code> for download instructions.</p>

      <h3>Step 5 — Validate inputs</h3>
      <pre>python backend/validate_data.py --scoring</pre>

      <h3>Step 6 — Run statewide pipeline</h3>
      <pre>python backend/run_statewide_pipeline.py</pre>

      <h3>Step 7 — Run a county pipeline</h3>
      <pre>python backend/run_county_pipeline.py Frederick --grid-size 250</pre>

      <p>Once Step 6 completes, refresh this page.</p>

      <p className="note">
        See <code>docs/reproducibility.md</code> for the full step-by-step guide.
      </p>
    </div>
  );
}
