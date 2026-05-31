# TreePrioritize Maryland

A real-data Python + React GIS decision-support tool that helps tree clubs,
schools, and local environmental groups identify where trees should be planted
in Maryland.

---

## What This Is

TreePrioritize Maryland downloads real public GIS data from Maryland iMAP and
the Chesapeake Bay Program, processes it through a transparent scoring model,
and produces interactive maps showing which locations need trees most.

**This is not a map with fake scores.** If required data is missing, the
pipeline fails with a clear error telling you exactly what to download.

---

## Rules This Project Never Breaks

- No Streamlit. No Dash. The frontend is React + Vite + Leaflet.
- No synthetic data. No invented scores. No placeholder columns.
- If data is missing, the pipeline stops and tells you what to do.
- All raw data is cached to `data/raw/`. Processed outputs go to `data/processed/`.
- The frontend reads static GeoJSON/CSV files — it never calls live GIS APIs directly.

---

## Quick Start

### 1. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 2. Download public GIS data

Download all required vector layers (streams, roads, schools, parks, county
boundaries) and the canopy ImageServer catalog:

```bash
python backend/download_data.py --all
```

To also download large optional datasets (parcels and soils):

```bash
python backend/download_data.py --all --include-large
```

To re-download already-cached files:

```bash
python backend/download_data.py --all --force
```

### 3. Get rasters

**Canopy raster** — three options (pick one):

```bash
# Option A: Export county canopy via ImageServer API
python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30

# Option B: Clip statewide raster to county (if you downloaded it manually)
python backend/preprocess_rasters.py --county Frederick --clip-canopy

# Option C: Place statewide GeoTIFF manually
# data/raw/canopy/maryland_canopy.tif
# URL: https://mdgeodata.md.gov/imap/rest/services/Biota/MD_CanopyCover/ImageServer
```

> **Note:** `canopy_catalog.json` (downloaded by `--canopy-catalog`) is catalog
> metadata only — it is **not** the raster. The GeoTIFF requires the ImageServer
> export or a manual download from the iMAP portal.

**Chesapeake Bay LULC raster (1m, 2024 Edition)** — manual download required per county:

1. Visit https://www.sciencebase.gov/catalog/item/66d099c9d34e98e8a924e574
2. Find the child item for your county (e.g., `howa_24027_lulc_2021_2024-Edition.tif`)
3. Download the `_2021_2024-Edition.tif` file
4. Move it to the county folder:

```
data/raw/counties/Frederick/landcover.tif   (fred_24021_lulc_2021_2024-Edition.tif)
data/raw/counties/Howard/landcover.tif      (howa_24027_lulc_2021_2024-Edition.tif)
data/raw/counties/Montgomery/landcover.tif  (mont_24031_lulc_2021_2024-Edition.tif)
```

County-specific tiles are preferred over a clipped statewide raster because they
provide complete 1m coverage with no gaps at county edges.

### 4. Check project status and validate

Check overall status (what's ready, what's missing):

```bash
python backend/project_status.py
```

Quick validation (directories + configuration):

```bash
python backend/validate_data.py --quick
```

Full validation (all files needed for scoring):

```bash
python backend/validate_data.py --scoring
```

Check frontend outputs are synced:

```bash
python backend/validate_data.py --frontend
```

Deep validation (open each file and check structure):

```bash
python backend/validate_data.py --deep
```

### 5. Get rasters and inspect them

**Option A — Export county canopy from ImageServer (API):**

```bash
python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30
```

**Option B — Clip statewide rasters to county (if you have them locally):**

```bash
python backend/preprocess_rasters.py --county Frederick --clip-canopy
python backend/preprocess_rasters.py --county Frederick --clip-landcover
python backend/preprocess_rasters.py --county Frederick --all
```

**Inspect rasters** (shows CRS, bounds, pixel size, unique LULC values):

```bash
python backend/inspect_rasters.py --canopy
python backend/inspect_rasters.py --landcover
python backend/inspect_rasters.py --county Frederick
```

After inspecting, update the LULC class lists in `backend/src/config.py` if needed.

**Validate rasters:**

```bash
python backend/validate_data.py --rasters
python backend/validate_data.py --county Frederick --rasters
```

### 6. Run the statewide pipeline

Scores all 24 Maryland counties. Requires county boundaries, canopy raster,
landcover raster, and streams.

```bash
python backend/run_statewide_pipeline.py
```

Output:
- `data/processed/statewide/county_summary.geojson`
- `data/processed/statewide/county_summary.csv`
- `data/processed/statewide/top_counties.csv`
- `data/processed/statewide/metadata.json`
- `data/processed/statewide/summary.json`

### 7. Run a county pipeline

Scores a 250m grid of planting candidates for a specific county.

```bash
python backend/run_county_pipeline.py Frederick
python backend/run_county_pipeline.py "Prince George's"
python backend/run_county_pipeline.py Frederick --grid-size 250 --top-n 100
python backend/run_county_pipeline.py Frederick --min-score 60
python backend/run_county_pipeline.py Frederick --force   # overwrite existing outputs
```

Output:
- `data/processed/counties/Frederick/candidate_grid.geojson`
- `data/processed/counties/Frederick/scored_sites.geojson`
- `data/processed/counties/Frederick/top_sites.csv`
- `data/processed/counties/Frederick/metadata.json`
- `data/processed/counties/Frederick/summary.json`

---

## County-Bounded API Downloads

Parcel and soil data are very large statewide. Downloading them for the entire
state is slow and produces huge files. Instead, download them for one county
at a time using the county boundary as a spatial filter.

### Why county-bounded downloads are better

- Statewide parcels: 2M+ features, can take 30–60 minutes
- Frederick County parcels: ~30k features, takes a few minutes
- Same accuracy — GeoPandas clips to the exact county polygon after download

### How it works

1. The downloader reads the county boundary from `data/raw/maryland_counties/`.
2. It sends the county **bounding box (envelope)** as a spatial filter to the API.
3. Features intersecting the envelope are saved to a temporary file.
4. GeoPandas clips the result precisely to the county polygon.
5. The clipped file is saved. The temp file is deleted.

### Commands

Download all layers for Frederick (except parcels/soils):

```bash
python backend/download_data.py --county Frederick --county-layers --skip-large
```

Download all layers including large ones:

```bash
python backend/download_data.py --county Frederick --county-layers
```

Download only parcels and soils for Frederick:

```bash
python backend/download_data.py --county Frederick --large-county-layers
```

Download only parcels and soils for a county with a complex name:

```bash
python backend/download_data.py --county "Prince George's" --large-county-layers
```

Validate county data:

```bash
python backend/validate_data.py --county Frederick
python backend/validate_data.py --county Frederick --deep
```

### County data output location

```
data/raw/counties/Frederick/
├── streams.geojson
├── roads.geojson
├── schools.geojson
├── parks.geojson
├── parcels.geojson
└── ssurgo_soils.geojson
```

The county pipeline automatically prefers county-specific files over statewide
files when both exist. If only the statewide file exists, it is used with a
clip to the county boundary.

---

### 8. Run the frontend

```bash
cd frontend
npm install
npm run dev
```

Open: http://localhost:5173

The frontend will show setup instructions if processed files are missing. Once
you run the pipelines, refresh the page and the maps will load.

---

## API Endpoints Used

| Dataset | Endpoint |
|---|---|
| Canopy (ImageServer) | `https://mdgeodata.md.gov/imap/rest/services/Biota/MD_CanopyCover/ImageServer` |
| Streams | `https://mdgeodata.md.gov/imap/rest/services/Hydrology/MD_Waterbodies/FeatureServer/2` |
| Roads | `https://mdgeodata.md.gov/imap/rest/services/Transportation/MD_RoadCenterlinesComprehensive/MapServer/0` |
| Schools | `https://mdgeodata.md.gov/imap/rest/services/Education/MD_EducationFacilities/FeatureServer/5` |
| Parks | `https://mdgeodata.md.gov/imap/rest/services/Environment/MD_ProtectedLands/FeatureServer/5` |
| Parcels (optional) | `https://mdgeodata.md.gov/imap/rest/services/PlanningCadastre/MD_ParcelBoundaries/MapServer/0` |
| Soils (optional) | `https://mdgeodata.md.gov/imap/rest/services/Geoscientific/MD_SSURGOSoils/MapServer/0` |
| County Boundaries | `https://mdgeodata.md.gov/imap/rest/services/Boundaries/MD_PhysicalBoundaries/FeatureServer/0` |

---

## Scoring Formulas

### Statewide (County Ranking)

```
Tree Need Score =
  0.35 x Canopy Gap Score
+ 0.30 x Impervious Surface Score
+ 0.20 x Heat Proxy Score
+ 0.15 x Stream Buffer Need Score
```

### County Grid — Two-Stage Model (250m cells)

**Stage 1 — Plantability Gate**

A cell scores 0 (not plantable) if ANY condition is true:
- Water coverage >= 20%
- Impervious coverage >= 70%
- Canopy coverage >= 75%
- Plantable land < 10% (when LULC data exists)

**Stage 2 — Priority Score**

```
Tree Priority Score =
    plantability_gate (0 or 1)
  x (stewardship_readiness / 100)    <- 0.45 to 1.0 multiplier
  x (
      0.27 x Canopy Opportunity Score
    + 0.22 x Heat Mitigation Score
    + 0.18 x Stormwater Benefit Score
    + 0.13 x Community Benefit Score
    + 0.12 x Feasibility Score
    + 0.08 x Long-Term Success Score
    )
```

**Priority Tiers:** >= 85 Very High, >= 70 High, >= 55 Medium, >= 40 Low

See `docs/methodology.md` for full component formulas and soil scoring details.

---

## Known Limitations

**Data resolution and coverage**
- Canopy raster is at 30m resolution — fine-grained gaps (e.g., a single backyard) may
  not be detected.
- Chesapeake Bay LULC is the best open-access land cover available for the region, but
  it is not real-time; conditions may have changed since the last update year.

**What is not modeled**
- Private vs. public land ownership is not distinguished. A high-scoring cell may be on
  private property that is inaccessible for planting.
- Existing tree planting commitments or scheduled removals are not factored in.
- Climate projections are not used; scores reflect current conditions only.

**Raster downloads are manual**
- The canopy cover GeoTIFF (`maryland_canopy.tif`) and LULC raster
  (`chesapeake_lulc.tif`) cannot be downloaded via the automated API script — they must
  be downloaded by hand from the respective portals. See `docs/datasets.md`.

**Optional data improves results**
- SSURGO soils data is optional but improves tree species recommendations. Without it,
  recommendations fall back to a simpler rule set.
- Parcel data is optional and not yet incorporated into scoring.

**Model is intentionally simple**
- The scoring model is transparent and reproducible, not a machine learning black box.
  It is a decision-support tool to help prioritize outreach and planning — not a
  definitive prescription for where every tree must be planted.

---

## Future Improvements

- Automated canopy raster export via ImageServer `exportImage` (eliminating the manual
  download step)
- Equity and environmental justice layer (EPA EJScreen, HOLC redlining maps)
- Canopy change detection — compare two years' rasters to identify loss/gain zones
- Tree canopy goal targets — highlight areas below a local canopy cover goal (e.g. 40%)
- Ownership filtering — mask out parcels by owner type (public, institutional, private)
- Exportable planting plans as PDF or shapefile for field crews
- Multi-county batch processing for organizations operating across county lines
- Time-series view for displaying when counties were last run vs. raster vintage
