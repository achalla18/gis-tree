# CLAUDE.md

## Project Name

TreePrioritize Maryland

## Project Goal

Build a real-data Python + React GIS decision-support tool that helps tree clubs,
schools, and local environmental groups identify where trees should be planted in
Maryland.

The project analyzes Maryland statewide at the county level, then provides detailed
county-level planting-priority maps based on canopy gap, impervious surface, heat
exposure, stormwater impact, community proximity, and planting feasibility.

This is a decision-support system, not just a map.

---

## Absolute Constraints — Never Break These

- Do not use Streamlit.
- Do not use Dash.
- Do not use fake datasets.
- Do not create synthetic, sample, mock, or random datasets.
- Do not invent scores.
- Do not create placeholder feature columns.
- Do not silently continue when data is missing — fail clearly.
- Use real public GIS datasets only.
- APIs are allowed only to download real public data.
- Downloaded API data must be cached into `data/raw/`.
- Processed outputs must be saved into `data/processed/`.
- The frontend reads static GeoJSON/CSV files — it never calls live GIS APIs.
- If data is missing, exit with a helpful message explaining the exact file needed.
- Keep the code modular, readable, and beginner-friendly.
- Prefer a simple working MVP over an overengineered architecture.
- No Flask, FastAPI, authentication, or database unless explicitly requested.
- No fake rasters. No blank rasters. No placeholder rasters.

---

## Tech Stack

### Backend

- Python 3.10+
- GeoPandas, Pandas, NumPy, Shapely, PyProj
- Rasterio, Rasterstats (zonal_stats with categorical=True for LULC)
- Fiona / Pyogrio when needed
- Requests for API downloads

### Frontend

- React + Vite + Leaflet + React-Leaflet
- CSS (no UI framework)
- Static GeoJSON/CSV files only — no live API calls from browser

---

## What Has Been Built (Phases 1–5)

### Phase 1 — Project scaffold + API downloader
- Full project directory structure
- `backend/src/api_client.py` — ArcGIS REST API paginated downloader, geojson/json
  fallback, Esri-to-GeoJSON geometry conversion
- `backend/download_data.py` — statewide download CLI (`--vectors`, `--canopy-catalog`,
  `--counties`, `--all`, `--include-large`)
- `backend/src/manifest.py` — download manifest at `data/raw/download_manifest.json`
- `requirements.txt`, `.gitignore`, initial `docs/`

### Phase 2 — County-bounded downloads
- `backend/src/county_utils.py` — flexible county name matching, envelope builder,
  `clip_geojson_to_county()` using GeoPandas precise clip
- `backend/download_data.py` updated — `--county Frederick --county-layers`,
  `--large-county-layers`, `--skip-large`, `--keep-temp`
- County-specific raw data saved to `data/raw/counties/{CountyFolder}/`

### Phase 3 — Real GIS scoring pipeline
All scoring uses only real data. Pipeline fails clearly if inputs are missing.

- `backend/src/config.py` — all constants, CRS definitions, LULC class codes,
  scoring weights, `API_ENDPOINTS` dict, raster path helpers
- `backend/src/raster_metrics.py` — `add_canopy_gap_score()`, `add_landcover_percentages()`
  using `rasterstats.zonal_stats(categorical=True)`
- `backend/src/vector_metrics.py` — `add_stormwater_score()`, `add_community_score()`,
  `add_feasibility_score()`, `_nearest_distance()` using `.union_all()`
- `backend/src/create_grid.py` — 250m × 250m grid, intersect with county, sliver removal
- `backend/src/statewide_scoring.py` — score all 24 counties on 4 components
- `backend/src/county_scoring.py` — score county grid cells on 6 components
- `backend/src/recommend_trees.py` — rule-based species recommendations (stream, impervious,
  sidewalk, soil drainage, default)
- `backend/src/load_data.py` — county-specific → statewide fallback for all layers
- `backend/src/export_results.py` — GeoJSON + CSV exports, frontend sync
- `backend/run_statewide_pipeline.py` — end-to-end statewide run
- `backend/run_county_pipeline.py` — end-to-end county run

### Phase 4 — Polish, tooling, frontend refresh
- `backend/src/logger.py` — console + file logging to `logs/treeprioritize.log`
- `backend/src/quality_checks.py` — score range checks, geometry validity, output warnings
- `backend/src/export_results.py` updated — writes `metadata.json` + `summary.json` per run;
  `top_counties.csv`; improved column names
- `backend/project_status.py` — checklist status summary with suggested next steps
- `backend/validate_data.py` — `--quick`, `--scoring`, `--frontend`, `--deep`, `--county`
- `backend/run_county_pipeline.py` — `--top-n`, `--min-score`, `--force` flags
- React frontend — 5-tab layout: Maryland Overview, County Detail, Top Sites,
  Methodology, Data Status
- `frontend/src/components/DataStatusPanel.jsx` — shows pipeline run history from
  `metadata.json` / `summary.json`
- `frontend/src/components/TopSitesTable.jsx` — score + benefit filters, CSV download
- `frontend/src/components/Sidebar.jsx` — county dropdown for detail tabs
- `docs/reproducibility.md`, `docs/project_pitch.md`
- `logs/.gitkeep` — logs/ directory tracked in git

### Phase 5 — Raster API support and preprocessing
- `backend/src/raster_api_client.py` — `export_imageserver_raster()`: calls ImageServer
  `/exportImage` (tries `f=json` href first, falls back to `f=image`), verifies with
  Rasterio, deletes partial files on failure, never creates fake rasters
- `backend/src/raster_preprocess.py` — `clip_raster_to_county()` using
  `rasterio.mask.mask`; reprojects county boundary to raster CRS automatically
- `backend/preprocess_rasters.py` — CLI: `--clip-canopy`, `--clip-landcover`, `--all`,
  `--force`; updates manifest
- `backend/inspect_rasters.py` — windowed inspection without full memory load: CRS, bounds,
  pixel size, value range, unique LULC class codes, county overlap check, comparison against
  config class lists
- `backend/download_data.py` updated — `--canopy-raster --pixel-size 30` (ImageServer
  export), `--landcover-raster` (prints "not implemented" message)
- `backend/src/load_data.py` updated — `resolve_canopy_raster_path()` /
  `resolve_landcover_raster_path()` prefer county-specific raster, fall back to statewide,
  exit clearly if neither exists
- `backend/run_county_pipeline.py` updated — uses `resolve_*_raster_path(county_name)`;
  records actual raster path used in `metadata.json`
- `backend/validate_data.py` updated — `--rasters` flag with LULC config check; county
  validation always runs a brief raster check
- `backend/project_status.py` updated — Rasters section, updated suggested next steps
- `frontend/src/components/DataStatusPanel.jsx` updated — shows canopy/landcover filenames
  from `metadata.input_files`
- `manifest.py` updated — `update_manifest_raster()` for raster entries

---

## Current File Structure (actual)

```text
TreeGIS/
├── CLAUDE.md
├── README.md
├── requirements.txt
├── .gitignore
│
├── backend/
│   ├── download_data.py          statewide + county vector + canopy raster download
│   ├── preprocess_rasters.py     clip statewide rasters to county
│   ├── inspect_rasters.py        raster metadata + LULC value inspection
│   ├── validate_data.py          --quick/--scoring/--rasters/--frontend/--county/--deep
│   ├── project_status.py         checklist overview with suggested next steps
│   ├── run_statewide_pipeline.py scores all 24 counties
│   ├── run_county_pipeline.py    scores one county grid
│   │
│   └── src/
│       ├── __init__.py
│       ├── config.py             all constants, CRS, LULC classes, weights, API_ENDPOINTS
│       ├── api_client.py         ArcGIS REST paginated downloader
│       ├── raster_api_client.py  ImageServer exportImage client
│       ├── raster_preprocess.py  rasterio.mask clipping utilities
│       ├── county_utils.py       county name matching, envelope, clip
│       ├── manifest.py           download manifest JSON tracker
│       ├── load_data.py          vector + raster loaders with county/statewide fallback
│       ├── create_grid.py        250m county grid with sliver removal
│       ├── raster_metrics.py     canopy gap + landcover percentages via rasterstats
│       ├── vector_metrics.py     stream/community/feasibility scores via proximity
│       ├── statewide_scoring.py  county-level scoring
│       ├── county_scoring.py     grid-cell scoring
│       ├── recommend_trees.py    species recommendations
│       ├── export_results.py     GeoJSON/CSV export + frontend sync + JSON metadata
│       ├── quality_checks.py     score range/geometry/output warnings
│       ├── logger.py             console + file logging
│       └── utils.py              shared helpers
│
├── frontend/
│   ├── package.json
│   ├── index.html
│   ├── vite.config.js
│   ├── public/processed/         runtime output of pipelines (gitignored)
│   └── src/
│       ├── main.jsx
│       ├── App.jsx               5-tab shell
│       ├── styles.css
│       └── components/
│           ├── MarylandOverviewMap.jsx
│           ├── CountyDetailMap.jsx
│           ├── TopSitesTable.jsx
│           ├── MethodologyPanel.jsx
│           ├── Sidebar.jsx
│           └── DataStatusPanel.jsx
│
├── data/
│   ├── raw/
│   │   ├── maryland_counties/    maryland_counties.geojson
│   │   ├── canopy/               maryland_canopy.tif (manual) + canopy_catalog.json
│   │   ├── landcover/            chesapeake_lulc.tif (manual)
│   │   ├── streams/              streams.geojson
│   │   ├── roads/                roads.geojson
│   │   ├── schools/              schools.geojson
│   │   ├── parks/                parks.geojson
│   │   ├── parcels/              parcels.geojson (optional, large)
│   │   ├── soils/                ssurgo_soils.geojson (optional, large)
│   │   ├── counties/             per-county cached data (geojson + rasters)
│   │   └── download_manifest.json
│   │
│   └── processed/               gitignored — regenerated by pipelines
│       ├── statewide/            county_summary.geojson/csv, top_counties.csv,
│       │                         metadata.json, summary.json
│       └── counties/{Name}/      candidate_grid.geojson, scored_sites.geojson,
│                                  top_sites.csv, metadata.json, summary.json
│
├── docs/
│   ├── methodology.md
│   ├── datasets.md               raster workflow (API export / clip / manual)
│   ├── scoring.md
│   ├── reproducibility.md        step-by-step run guide
│   └── project_pitch.md          project overview for presentations
│
└── logs/
    └── .gitkeep                  log files written here (gitignored)
```

---

## Key Design Decisions

### Coordinate reference systems
- `ANALYSIS_CRS = EPSG:26985` (NAD83 / Maryland State Plane, metres) — all
  distance/area calculations
- `WEB_CRS = EPSG:4326` (WGS84) — all exports and frontend files

### Raster resolution strategy (Phase 5)
County pipeline resolves rasters in this order:
1. `data/raw/counties/{CountyFolder}/canopy.tif` — county-specific (preferred)
2. `data/raw/canopy/maryland_canopy.tif` — statewide fallback
3. Exit with clear error + fix commands if neither exists

Same pattern for landcover. The actual path used is recorded in `metadata.json`
under `input_files.canopy` and `input_files.landcover`.

### LULC class codes (Chesapeake Bay 1m raster)
Configured in `backend/src/config.py`:
```python
IMPERVIOUS_LULC_CLASSES    = [5, 6]
PLANTABLE_LULC_CLASSES     = [3, 4, 7]
NOT_PLANTABLE_LULC_CLASSES = [8, 9]
TREE_CANOPY_LULC_CLASSES   = [1, 2]
WATER_LULC_CLASSES         = [9]
```
These match the Chesapeake Conservancy 1m product. If the user's raster uses
different codes, `inspect_rasters.py --landcover` will show the actual values.
**Do not auto-guess class codes.**

### Scoring weights
Statewide:
- canopy_gap 0.35, impervious_surface 0.30, heat_proxy 0.20, stream_buffer 0.15

County grid:
- canopy_gap 0.30, impervious 0.25, heat_score 0.15, stormwater 0.15,
  community 0.10, feasibility 0.05

### Grid cell size
Default 250m × 250m (`COUNTY_GRID_SIZE_METERS = 250` in config.py).
Override with `--grid-size` on the county pipeline.

### Manifest tracking
`data/raw/download_manifest.json` records every download/export with timestamp,
source URL, feature count (vectors) or raster metadata (rasters), scope, and
county. Use `update_manifest()` for vectors, `update_manifest_raster()` for rasters.

### Frontend data flow
All five tabs read static files from `frontend/public/processed/`:
- Overview: `statewide/county_summary.geojson`
- County Detail: `counties/{Name}/scored_sites.geojson`
- Top Sites: `counties/{Name}/top_sites.csv`
- Data Status: `statewide/metadata.json`, `statewide/summary.json`,
  `counties/{Name}/metadata.json`, `counties/{Name}/summary.json`

Pipeline scripts copy outputs to `frontend/public/processed/` automatically
after writing to `data/processed/`.

---

## What Still Needs Work

The following have NOT been implemented and should be built in a future prompt:

1. **`docs/methodology.md`** — the file exists but content should be verified
   against the actual scoring formulas (Phase 3 rewrote them).

2. **Statewide raster scoring uses statewide rasters only** — `run_statewide_pipeline.py`
   still hardcodes `CANOPY_RASTER_PATH` and `LANDCOVER_RASTER_PATH`. It does not
   call `resolve_*_raster_path()`. Fine for now since statewide scoring uses the
   full Maryland extent, but worth noting.

3. **Chesapeake Bay LULC auto-download is not implemented** — `--landcover-raster`
   prints a "not implemented" message. The Chesapeake Conservancy does not provide
   a machine-readable API. Manual download is the only path. If the user wants to
   automate this, they would need to investigate whether the data is available via
   a different API (NLCD, C-CAP, etc.).

4. **ImageServer exportImage may be rate-limited or restricted** — the Maryland iMAP
   ImageServer may not support the `exportImage` endpoint for all rasters. If
   `--canopy-raster` fails, the fallback is always manual download + clip.

5. **County pipeline `--min-score` is not applied to `scored_sites.geojson`** — it
   only filters `top_sites.csv`. All cells go into the full scored GeoJSON regardless
   of score. This is intentional (the map should show all scored cells) but worth
   knowing.

6. **Parcel ownership filtering** — parcels are downloaded but not used in scoring.
   A future phase could filter grid cells to public/institutional land only.

7. **Equity layer** — EJScreen or HOLC redlining data is not integrated. High-scoring
   cells in disadvantaged communities are not weighted differently.

8. **CountyDetailMap.jsx** — the county detail map component exists but its styling
   and interactivity have not been polished to the same level as the overview map.
   Specifically: per-cell popup content, color scale legend, and score filter slider
   are good candidates for improvement.

9. **`run_statewide_pipeline.py` and `run_county_pipeline.py` docstrings** — the
   module-level docstrings still mention some old flag names from before Phase 4.
   Minor inconsistency, not a bug.

10. **No test suite** — there are no unit tests or integration tests. The quality checks
    in `quality_checks.py` are runtime warnings, not tests. Consider adding pytest
    tests for scoring formulas and the county name matcher if the codebase grows.

---

## Common Commands Reference

```bash
# Status and validation
python backend/project_status.py
python backend/validate_data.py --quick
python backend/validate_data.py --scoring
python backend/validate_data.py --rasters
python backend/validate_data.py --county Frederick --rasters
python backend/validate_data.py --frontend
python backend/validate_data.py --deep

# Downloads
python backend/download_data.py --all
python backend/download_data.py --county Frederick --county-layers --skip-large
python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30
python backend/download_data.py --county Frederick --large-county-layers

# Raster inspection and preprocessing
python backend/inspect_rasters.py --canopy
python backend/inspect_rasters.py --landcover
python backend/inspect_rasters.py --county Frederick
python backend/preprocess_rasters.py --county Frederick --all
python backend/preprocess_rasters.py --county Frederick --clip-canopy --force

# Pipelines
python backend/run_statewide_pipeline.py
python backend/run_county_pipeline.py Frederick
python backend/run_county_pipeline.py Frederick --grid-size 250 --top-n 50 --force

# Frontend
cd frontend && npm install
cd frontend && npm run dev
# open http://localhost:5173
```

---

## Git Remote

Repository: https://github.com/achalla18/gis-tree.git  
Branch: main  
Last push: Phase 5 complete (commit e7ff9af)
