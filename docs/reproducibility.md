# Reproducibility Guide

Complete step-by-step guide to reproduce the full TreePrioritize Maryland
analysis from a clean machine.

All scores are derived from public GIS datasets. No synthetic data is used.
If a required file is missing, the pipeline stops with a clear error telling
you exactly what to download.

---

## Prerequisites

- Python 3.10 or later
- Node.js 18 or later (frontend only)
- ~8 GB disk space (rasters + vector cache per county)
- Internet connection (API downloads)

---

## Step 0 — Clone and check status

```bash
git clone https://github.com/achalla18/gis-tree.git
cd gis-tree
python backend/project_status.py
```

---

## Step 1 — Install Python dependencies

```bash
pip install -r requirements.txt
python -c "import geopandas, rasterio, rasterstats; print('OK')"
```

---

## Step 2 — Download public vector data

Downloads county boundaries, streams, roads, schools, and parks via the
Maryland iMAP ArcGIS REST API. All files are cached to `data/raw/`.

```bash
python backend/download_data.py --all
```

---

## Step 3 — Download county-specific data

For each county you want to score:

```bash
# Vector layers (streams, roads, schools, parks — fast)
python backend/download_data.py --county Frederick --county-layers --skip-large

# Canopy raster via ImageServer API
python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30

# Soils (SSURGO — needed for real soil scoring)
python backend/download_data.py --county Frederick --large-county-layers
```

---

## Step 4 — Download LULC raster (manual)

The Chesapeake Bay Program 1m LULC raster must be downloaded manually per county.

1. Visit https://www.sciencebase.gov/catalog/item/66d099c9d34e98e8a924e574
2. Find the child item for your county (e.g. `howa_24027_lulc_2021_2024-Edition.tif`)
3. Download the `_2021_2024-Edition.tif` file
4. Move it to the county folder:

```bash
# Example for Howard County
mv ~/Downloads/howa_24027_lulc_2021_2024-Edition.tif \
   data/raw/counties/Howard/landcover.tif
```

County FIPS codes for the filename:
- Frederick: `fred_24021`
- Howard: `howa_24027`
- Montgomery: `mont_24031`
- Prince George's: `prge_24033`
- Anne Arundel: `anar_24003`

---

## Step 5 — Inspect and validate

```bash
# Check raster validity and LULC class codes
python backend/inspect_rasters.py --county Frederick

# Validate all scoring inputs
python backend/validate_data.py --county Frederick --rasters
```

---

## Step 6 — Run the county pipeline

```bash
python backend/run_county_pipeline.py Frederick
```

Optional flags:
```bash
python backend/run_county_pipeline.py Frederick --force       # overwrite existing
python backend/run_county_pipeline.py Frederick --top-n 100  # top sites CSV rows
python backend/run_county_pipeline.py Frederick --grid-size 250  # cell size in metres
```

Expected runtime: 20–120 minutes depending on county size and raster resolution.
(1m LULC rasters are significantly slower than 30m rasters.)

Outputs written to `data/processed/counties/Frederick/` and copied to
`frontend/public/processed/counties/Frederick/`:

```
candidate_grid.geojson   all grid cells + scores
scored_sites.geojson     cells with full component scores + tree recommendations
top_sites.csv            top N highest-priority planting sites
metadata.json            pipeline run timestamp, weights, input file paths
summary.json             summary statistics
```

---

## Step 7 — Run the statewide pipeline (optional)

Scores all 24 Maryland counties for the Overview map:

```bash
python backend/run_statewide_pipeline.py
```

Requires county boundaries, a canopy raster, a landcover raster, and streams.

---

## Step 8 — Run the frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

| Tab | Content |
|---|---|
| Maryland Overview | Choropleth map of scored counties |
| County Detail | Interactive 250m grid with per-cell scores, tooltips, species recommendations |
| Top Sites | Filterable table of recommended planting sites |
| Methodology | Scoring formulas, weights, data sources |
| Data Status | Pipeline run history and input files used |

---

## Currently Scored Counties (as of latest run)

| County | Grid cells | Passed gate | Recommended sites |
|---|---|---|---|
| Frederick | 27,723 | 20,826 (75%) | 963 |
| Howard | 10,579 | 8,008 (76%) | 2,011 |
| Montgomery | 20,830 | 16,337 (78%) | 1,767 |

All three use county-specific 1m LULC rasters (2021 snapshot, 2024 Edition)
and county-specific SSURGO soils data.

---

## Adding a New County

```bash
# 1. Download vector layers
python backend/download_data.py --county "Anne Arundel" --county-layers --skip-large

# 2. Download canopy raster
python backend/download_data.py --county "Anne Arundel" --canopy-raster --pixel-size 30

# 3. Download soils
python backend/download_data.py --county "Anne Arundel" --large-county-layers

# 4. Download LULC manually from ScienceBase (anar_24003_lulc_2021_2024-Edition.tif)
#    Place at: data/raw/counties/Anne_Arundel/landcover.tif

# 5. Run pipeline
python backend/run_county_pipeline.py "Anne Arundel"
```

---

## Notes on Reproducibility

- `metadata.json` in each processed directory records the exact timestamp, weights,
  and input file paths for that pipeline run.
- Raster data vintage affects results — if the LULC raster is updated, re-run with `--force`.
- `data/raw/download_manifest.json` records when each API layer was downloaded.
- The scoring formula and weights are in `backend/src/config.py` (COUNTY_GRID_WEIGHTS).
