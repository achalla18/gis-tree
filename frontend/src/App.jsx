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
      .catch(() => {
        // No statewide file yet — show the map shell so the user can still
        // navigate to County Detail / Top Sites after running a county pipeline.
        setDataStatus("missing");
      });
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
          <h1>TreeGIS Maryland</h1>
          <p className="app-tagline">
            Decision-support for impact tree planting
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
            <div className="status-banner info">Loading map data…</div>
          )}

          {dataStatus === "missing" && view === "overview" && (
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
      <h2>No data yet</h2>
      <p>
        Run the county pipeline to score planting sites. The map will update
        automatically after each county is processed.
      </p>

      <h3>Step 1 — Install Python dependencies</h3>
      <pre>pip install -r requirements.txt</pre>

      <h3>Step 2 — Get a canopy raster for your county</h3>
      <pre>python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30</pre>

      <h3>Step 3 — Get a land cover raster for your county</h3>
      <p>
        Download the Chesapeake Bay 1m LULC raster for your county from the
        Chesapeake Conservancy, save it, then clip it:
      </p>
      <pre>python backend/preprocess_rasters.py --county Frederick --clip-landcover</pre>

      <h3>Step 4 — Run the county pipeline</h3>
      <pre>python backend/run_county_pipeline.py Frederick</pre>
      <p>
        The pipeline automatically clips statewide vector data to your county
        and caches it — subsequent runs for the same county are much faster.
      </p>

      <h3>Step 5 — Refresh this page</h3>
      <p>The map will show your county's scored planting sites.</p>

      <p className="note">
        Repeat Step 4 for additional counties. Each run adds that county to
        the overview map.
      </p>
    </div>
  );
}
