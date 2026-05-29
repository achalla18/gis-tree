# Reproducibility Guide

This guide walks through every step required to reproduce the full
TreePrioritize Maryland analysis from a clean machine.

All scores are derived from public GIS datasets. No synthetic data is used.
If a required file is missing, the pipeline stops and tells you exactly
what to download.

---

## Prerequisites

- Python 3.10 or later
- Node.js 18 or later (for the frontend only)
- ~5 GB disk space for rasters + vector cache

---

## Step 0 — Clone and check status

```bash
git clone https://github.com/achalla18/gis-tree.git
cd gis-tree
python backend/project_status.py
```

`project_status.py` prints a checklist of every required file. Run it
after each step to see what is still missing.

---

## Step 1 — Install Python dependencies

```bash
pip install -r requirements.txt
```

Key packages: geopandas, rasterio, rasterstats, shapely, pyproj, requests.

Verify the install:

```bash
python -c "import geopandas, rasterio, rasterstats; print('OK')"
```

---

## Step 2 — Download public vector data

This downloads county boundaries, streams, roads, schools, and parks via
the Maryland iMAP ArcGIS REST API. All files are cached to `data/raw/`.

```bash
python backend/download_data.py --all
```

To also download parcels and soils (large, optional):

```bash
python backend/download_data.py --all --include-large
```

To force re-download of already-cached files:

```bash
python backend/download_data.py --all --force
```

Each downloaded file is recorded in `data/raw/download_manifest.json`
with a timestamp.

---

## Step 3 — Get the canopy raster

There are three ways to get the canopy raster. Use whichever works for you.

**Option A — Export county canopy via API (recommended if working county-by-county)**

If you have county boundaries downloaded, export the raster directly:

```bash
python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30
```

Output: `data/raw/counties/Frederick/canopy.tif`

If the export fails, the script prints a clear message describing the
alternative manual paths.

**Option B — Clip a statewide raster to county**

If you have the statewide raster, clip it:

```bash
python backend/preprocess_rasters.py --county Frederick --clip-canopy
```

**Option C — Manual download**

**Source:** Maryland iMAP — MD_CanopyCover ImageServer  
**Portal:** https://mdgeodata.md.gov/imap/

1. Go to the portal and search for "Canopy Cover".
2. Download the statewide 30m GeoTIFF.
3. Save it to:

```
data/raw/canopy/maryland_canopy.tif
```

Inspect the raster after getting it:

```bash
python backend/inspect_rasters.py --canopy
```

---

## Step 4 — Download the LULC raster (manual)

The Chesapeake Bay Program 1m High Resolution Land Use / Land Cover raster
must also be downloaded manually.

**Source:** Chesapeake Conservancy  
**URL:** https://www.chesapeakeconservancy.org/conservation-innovation-center/high-resolution-data/land-use-data-project/

1. Download the Maryland extent (or the full Bay watershed extent clipped
   to Maryland).
2. Save it to:

```
data/raw/landcover/chesapeake_lulc.tif
```

Expected class codes:

| Code | Class |
|------|-------|
| 1 | Tree Canopy over Turf/Grass |
| 2 | Tree Canopy over Impervious |
| 3 | Low Vegetation / Grass |
| 4 | Scrub / Shrub |
| 5 | Impervious Roads |
| 6 | Impervious Non-Road |
| 7 | Bare Soil |
| 8 | Wetlands |
| 9 | Open Water |

---

## Step 5 — Inspect rasters and validate inputs

Inspect canopy and landcover rasters (shows CRS, bounds, pixel size, value range):

```bash
python backend/inspect_rasters.py --canopy
python backend/inspect_rasters.py --landcover
python backend/inspect_rasters.py --county Frederick
```

The landcover inspection shows unique class values and compares them to the
configured `LULC_*_CLASSES` lists in `backend/src/config.py`. Update the
config if the values don't match.

Validate inputs:

```bash
python backend/validate_data.py --quick          # dirs + config
python backend/validate_data.py --scoring        # all scoring inputs
python backend/validate_data.py --rasters        # raster availability + LULC config
python backend/validate_data.py --county Frederick --rasters   # county rasters
python backend/validate_data.py --deep           # open each file (slow but thorough)
```

The validator prints a grouped checklist and exits with a non-zero code
if any required file is missing or unreadable.

---

## Step 6 — Run the statewide pipeline

```bash
python backend/run_statewide_pipeline.py
```

This scores all 24 Maryland counties on four components:

- Canopy gap (weight 0.35)
- Impervious surface (weight 0.30)
- Heat proxy (weight 0.20)
- Stream buffer need (weight 0.15)

All component scores are min-max normalized across the 24 counties before
weighting. The final `tree_need_score` is 0–100.

**Expected runtime:** 2–10 minutes depending on raster size.

**Outputs written to `data/processed/statewide/`:**

```
county_summary.geojson   — GeoJSON with all 24 counties + scores
county_summary.csv       — Flat CSV version of the above
top_counties.csv         — Ranked table for quick reference
metadata.json            — Pipeline run metadata (timestamp, weights)
summary.json             — Summary stats (highest need county, mean, etc.)
```

**Frontend sync:** All files are also copied to
`frontend/public/processed/statewide/`.

---

## Step 7 — Run a county pipeline

```bash
python backend/run_county_pipeline.py Frederick
```

This creates a 250m × 250m candidate grid over the county and scores each
cell on six components:

- Canopy gap (weight 0.30)
- Impervious surface (weight 0.25)
- Heat score (weight 0.15)
- Stormwater / stream proximity (weight 0.15)
- Community benefit (weight 0.10)
- Feasibility / sidewalk access (weight 0.05)

Optional flags:

```bash
python backend/run_county_pipeline.py Frederick --grid-size 250   # cell size in metres
python backend/run_county_pipeline.py Frederick --top-n 100       # rows in top_sites.csv
python backend/run_county_pipeline.py Frederick --min-score 60    # filter low scores
python backend/run_county_pipeline.py Frederick --force           # overwrite existing
```

**Expected runtime:** 5–30 minutes depending on county size and grid size.

**Outputs written to `data/processed/counties/Frederick/`:**

```
candidate_grid.geojson   — All grid cells within county boundary
scored_sites.geojson     — Cells with all scores + tree recommendations
top_sites.csv            — Top N highest-priority planting sites
metadata.json            — Pipeline run metadata (timestamp, weights)
summary.json             — Summary stats (mean score, top benefit, top trees)
```

**Frontend sync:** All files are also copied to
`frontend/public/processed/counties/Frederick/`.

To run multiple counties:

```bash
for county in Frederick Montgomery "Prince George's" "Anne Arundel"; do
    python backend/run_county_pipeline.py "$county"
done
```

---

## Step 8 — Run the frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 in a browser.

The app has five tabs:

| Tab | What it shows |
|-----|---------------|
| Maryland Overview | Choropleth map of all 24 counties by tree need score |
| County Detail | Interactive 250m grid map for the selected county |
| Top Sites | Filterable table of the highest-priority planting sites |
| Methodology | Scoring formulas, data sources, limitations |
| Data Status | Shows which pipelines have been run and when |

The frontend reads only static GeoJSON and CSV files from
`frontend/public/processed/`. It never calls live GIS APIs directly.

---

## Step 9 — Verify outputs

Check that all pipeline outputs are present and synced to the frontend:

```bash
python backend/validate_data.py --frontend
python backend/project_status.py
```

Check data quality of a specific county's outputs (the pipeline prints
quality warnings automatically, but you can re-run checks manually via
`backend/src/quality_checks.py`).

---

## Reproducing a specific county from scratch

Complete example for Frederick County:

```bash
# 1. Check status
python backend/project_status.py

# 2. Download Frederick-specific layers (faster than full-state download)
python backend/download_data.py --county Frederick --county-layers

# 3. Validate
python backend/validate_data.py --county Frederick

# 4. Run statewide (if not already done)
python backend/run_statewide_pipeline.py

# 5. Run county
python backend/run_county_pipeline.py Frederick --grid-size 250 --top-n 50

# 6. Confirm frontend has the files
python backend/validate_data.py --frontend
```

---

## Log files

All pipeline runs write logs to `logs/treeprioritize.log`. The log
includes timestamps and DEBUG-level detail that is not printed to the
console. Useful for diagnosing issues after the fact.

```bash
# View the last 50 lines of the log
tail -50 logs/treeprioritize.log
```

---

## Notes on reproducibility

- All score formulas are documented in `docs/scoring.md` and
  `docs/methodology.md`.
- The `metadata.json` file in each processed directory records the exact
  timestamp, scoring weights, and input file paths used for that run.
- Raster data versions affect results — if the canopy or LULC raster is
  updated by its source, re-run the pipeline to reflect the new data.
- The download manifest (`data/raw/download_manifest.json`) records when
  each API layer was downloaded, so you can tell if your cache is stale.
