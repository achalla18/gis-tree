import React, { useState, useEffect } from "react";
import Sidebar from "./components/Sidebar.jsx";
import MarylandOverviewMap from "./components/MarylandOverviewMap.jsx";
import CountyDetailMap from "./components/CountyDetailMap.jsx";
import TopSitesTable from "./components/TopSitesTable.jsx";
import MethodologyPanel from "./components/MethodologyPanel.jsx";

const STATEWIDE_GEOJSON = "/processed/statewide/county_summary.geojson";

export default function App() {
  const [view, setView] = useState("overview");
  const [selectedCounty, setSelectedCounty] = useState(null);
  const [statewideData, setStatewideData] = useState(null);
  const [dataStatus, setDataStatus] = useState("loading");

  useEffect(() => {
    fetch(STATEWIDE_GEOJSON)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((data) => {
        setStatewideData(data);
        setDataStatus("ready");
      })
      .catch(() => {
        setDataStatus("missing");
      });
  }, []);

  function handleCountyClick(countyName) {
    setSelectedCounty(countyName);
    setView("county");
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <h1>TreePrioritize Maryland</h1>
        <p className="app-tagline">
          Real-data tree planting priority maps for Maryland counties
        </p>
        <nav className="app-nav">
          <button
            className={view === "overview" ? "nav-btn active" : "nav-btn"}
            onClick={() => setView("overview")}
          >
            Statewide Overview
          </button>
          <button
            className={view === "county" ? "nav-btn active" : "nav-btn"}
            onClick={() => setView("county")}
            disabled={!selectedCounty}
          >
            {selectedCounty ? `${selectedCounty} County` : "Select a County"}
          </button>
          <button
            className={view === "methodology" ? "nav-btn active" : "nav-btn"}
            onClick={() => setView("methodology")}
          >
            Methodology
          </button>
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

          {dataStatus === "missing" && (
            <SetupInstructions />
          )}

          {dataStatus === "ready" && view === "overview" && (
            <MarylandOverviewMap
              data={statewideData}
              onCountyClick={handleCountyClick}
            />
          )}

          {dataStatus === "ready" && view === "county" && selectedCounty && (
            <>
              <CountyDetailMap countyName={selectedCounty} />
              <TopSitesTable countyName={selectedCounty} />
            </>
          )}

          {view === "methodology" && <MethodologyPanel />}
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
        No processed data files were found. TreePrioritize Maryland uses{" "}
        <strong>real GIS data</strong> — it does not generate synthetic scores.
        Follow the steps below to download and process the data.
      </p>

      <h3>Step 1: Install Python dependencies</h3>
      <pre>pip install -r requirements.txt</pre>

      <h3>Step 2: Download public GIS data via API</h3>
      <pre>python backend/download_data.py --all</pre>
      <p>
        This downloads streams, roads, schools, and parks from Maryland iMAP
        ArcGIS REST APIs and saves them to <code>data/raw/</code>.
      </p>

      <h3>Step 3: Download county boundaries</h3>
      <pre>python backend/download_data.py --counties</pre>

      <h3>Step 4: Manually download raster datasets</h3>
      <p>
        Two rasters must be downloaded manually and placed at these paths:
      </p>
      <ul>
        <li>
          <code>data/raw/canopy/maryland_canopy.tif</code> — Maryland 30m canopy
          cover from{" "}
          <a
            href="https://mdgeodata.md.gov/imap/rest/services/Biota/MD_CanopyCover/ImageServer"
            target="_blank"
            rel="noreferrer"
          >
            Maryland iMAP ImageServer
          </a>
        </li>
        <li>
          <code>data/raw/landcover/chesapeake_lulc.tif</code> — Chesapeake Bay
          Program LULC GeoTIFF from the{" "}
          <a
            href="https://www.chesapeakeconservancy.org/conservation-innovation-center/high-resolution-data/land-use-data-project/"
            target="_blank"
            rel="noreferrer"
          >
            Chesapeake Conservancy
          </a>
        </li>
      </ul>

      <h3>Step 5: Validate your data</h3>
      <pre>python backend/validate_data.py --full</pre>

      <h3>Step 6: Run the statewide pipeline</h3>
      <pre>python backend/run_statewide_pipeline.py</pre>

      <h3>Step 7: Run a county pipeline</h3>
      <pre>python backend/run_county_pipeline.py Frederick</pre>

      <p>
        Once Step 6 completes, refresh this page. The map will load
        automatically.
      </p>

      <p className="note">
        See <code>docs/datasets.md</code> and <code>README.md</code> for full
        instructions.
      </p>
    </div>
  );
}
