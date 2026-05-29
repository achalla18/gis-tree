# TreePrioritize Maryland — Project Pitch

## What it does

TreePrioritize Maryland is an open-source GIS decision-support tool that
identifies the highest-impact locations for tree planting across all 24
Maryland counties.

It is built for tree clubs, conservation groups, school environmental
programs, and local planners who want a data-driven answer to the question:
*"If we can plant 50 trees this year, exactly where do they go?"*

---

## The problem it solves

Most tree-planting programs rely on informal site selection — a staff
member drives around, spots a bare lot, and marks it on a paper map. This
approach misses:

- Areas with the highest canopy gaps relative to surrounding neighborhoods
- Sites that would reduce urban heat or intercept stormwater most effectively
- Locations near schools and parks where trees provide the greatest community benefit
- Areas where the soil and infrastructure make planting actually feasible

The result: trees get planted where it is easy to plant them, not where
they are needed most.

---

## How it works

### 1. Real data only

TreePrioritize Maryland uses six public GIS datasets from Maryland iMAP
and the Chesapeake Bay Program. No scores are invented and no synthetic
data is generated. If a dataset is missing, the pipeline stops and tells
you exactly what to download.

| Layer | Source |
|-------|--------|
| 30m canopy cover raster | Maryland iMAP / UMD |
| 1m LULC raster | Chesapeake Bay Program / Chesapeake Conservancy |
| Streams and waterbodies | Maryland iMAP FeatureServer |
| Road centerlines | Maryland iMAP FeatureServer |
| Schools | Maryland iMAP FeatureServer |
| Parks and protected lands | Maryland iMAP FeatureServer |
| SSURGO soils (optional) | Maryland iMAP FeatureServer |

### 2. Two-stage scoring

**Stage 1 — Statewide county ranking**

Each county gets a Tree Need Score (0–100) based on:
- Canopy gap (35%) — how far below ideal canopy cover
- Impervious surface (30%) — heat island and stormwater risk
- Heat proxy (20%) — combined canopy + impervious signal
- Stream buffer need (15%) — proximity of undeplanted land to streams

This tells you which counties need trees most urgently.

**Stage 2 — County grid scoring**

Inside a selected county, a 250m × 250m grid is overlaid and each cell is
scored on six components:
- Canopy gap (30%)
- Impervious surface (25%)
- Heat score (15%)
- Stormwater / stream proximity (15%)
- Community benefit — distance to schools and parks (10%)
- Feasibility — sidewalk / road edge access (5%)

Each cell also gets a tree species recommendation based on proximity to
streams, impervious conditions, soil drainage, and road access.

### 3. Transparent and auditable

Every score is derived from documented formulas. The scoring weights,
input file paths, and run timestamp are written to `metadata.json`
alongside every output. Anyone can inspect, question, or modify the
formulas.

---

## Who it is for

| Audience | How they use it |
|----------|----------------|
| **Tree clubs / volunteer planners** | Find the 50 highest-priority sites in their county before a planting day |
| **School environmental programs** | Identify nearby high-need sites for student stewardship projects |
| **Local government planners** | Prioritize capital budget for street tree planting by need, not convenience |
| **Conservation nonprofits** | Build a data-backed case for funding, focused on specific high-need communities |
| **Researchers** | Reproduce or modify the scoring methodology for other states |

---

## What makes this different

**It is not a static map.** Other tree canopy tools show you where canopy
is low. TreePrioritize Maryland shows you where to plant next, accounting
for feasibility, community benefit, and stormwater impact simultaneously.

**It uses real data, not estimates.** Every input comes from a public
authoritative source. The methodology is documented and the data
provenance is tracked.

**It is runnable, not just viewable.** A planner can download it, run
the pipelines for their county, and have a prioritized planting list in
CSV format the same day. No GIS license required.

**It is transparent.** The scoring model is intentionally simple and
human-readable. A tree club volunteer with no GIS background can read
`docs/scoring.md` and understand why a specific site ranked #1.

---

## Tech stack

| Component | Technology |
|-----------|-----------|
| GIS processing | Python, GeoPandas, Rasterio, Rasterstats |
| Spatial analysis | Shapely, PyProj (EPSG:26985 for analysis, EPSG:4326 for export) |
| Frontend | React, Vite, Leaflet, React-Leaflet |
| Data delivery | Static GeoJSON + CSV files (no live API calls from browser) |
| Data sources | Maryland iMAP ArcGIS REST API, Chesapeake Conservancy |

The backend is pure Python — no Flask, no FastAPI, no database. The
frontend is a static React app that reads the processed GeoJSON files
directly. The whole system runs locally without a server.

---

## Current state

Phase 1–4 complete:

- Full Python GIS pipeline (download → validate → score → export)
- County-bounded API downloads for large datasets (parcels, soils)
- Statewide choropleth map with county rankings
- County-level 250m grid map with per-cell scores and tree recommendations
- Top sites table with filters (minimum score, main benefit)
- Data status panel showing pipeline run history
- Quality checks and structured logging
- Reproducibility documentation

---

## What would make it stronger

- **Equity layer** — overlay EJScreen disadvantaged community data or
  HOLC redlining maps to prioritize high-need, underserved neighborhoods
- **Ownership filtering** — mask private parcels, focus recommendations
  on public and institutional land where planting is actionable
- **Goal tracking** — allow users to set a county canopy cover target
  (e.g. "reach 40% canopy") and show how many planting cycles it takes
- **Multi-year change detection** — compare canopy rasters across years
  to identify where cover is declining fastest
- **Field-ready export** — generate a PDF planting plan or shapefile for
  download by field crews

---

## How to run it

See `docs/reproducibility.md` for the complete step-by-step guide.

The short version:

```bash
pip install -r requirements.txt
python backend/download_data.py --all
# [manually download canopy + LULC rasters — see docs/datasets.md]
python backend/run_statewide_pipeline.py
python backend/run_county_pipeline.py Frederick
cd frontend && npm install && npm run dev
```

Open http://localhost:5173.
