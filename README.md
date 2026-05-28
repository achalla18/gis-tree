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

### 3. Download manual rasters

Two datasets cannot be downloaded automatically via the API and must be
downloaded manually:

**Maryland 30m canopy cover raster:**
```
data/raw/canopy/maryland_canopy.tif
```
Source: Maryland iMAP — MD_CanopyCover ImageServer  
URL: https://mdgeodata.md.gov/imap/rest/services/Biota/MD_CanopyCover/ImageServer

> **Important:** The `canopy_catalog.json` downloaded by `--canopy-catalog` is
> **catalog metadata only** — it lists dataset names and spatial reference info.
> It is NOT the raster. The actual 30m GeoTIFF requires using the ImageServer
> `exportImage` endpoint or manually downloading it through the Maryland iMAP
> portal. See `docs/datasets.md` for instructions.

**Chesapeake Bay Program LULC raster:**
```
data/raw/landcover/chesapeake_lulc.tif
```
Source: Chesapeake Conservancy High Resolution Land Use Data  
URL: https://www.chesapeakeconservancy.org/conservation-innovation-center/high-resolution-data/land-use-data-project/

### 4. Validate your data

Check API-downloaded files:

```bash
python backend/validate_data.py --api-cache
```

Check everything needed to run scoring:

```bash
python backend/validate_data.py --full
```

Check optional datasets too:

```bash
python backend/validate_data.py --optional
```

### 5. Run the statewide pipeline

Scores all 24 Maryland counties. Requires county boundaries, canopy raster,
landcover raster, and streams.

```bash
python backend/run_statewide_pipeline.py
```

Output:
- `data/processed/statewide/county_summary.geojson`
- `data/processed/statewide/county_summary.csv`

### 6. Run a county pipeline

Scores a 200m grid of planting candidates for a specific county.

```bash
python backend/run_county_pipeline.py Frederick
python backend/run_county_pipeline.py "Prince George's"
```

Output:
- `data/processed/counties/Frederick/candidate_grid.geojson`
- `data/processed/counties/Frederick/scored_sites.geojson`
- `data/processed/counties/Frederick/top_sites.csv`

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
python backend/validate_data.py --county Frederick --optional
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

### 7. Run the frontend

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

### Statewide

```
Tree Need Score =
  0.35 × Canopy Gap Score
+ 0.30 × Impervious Surface Score
+ 0.20 × Heat Proxy Score
+ 0.15 × Stream Buffer Need Score

Heat Proxy = 0.6 × Impervious + 0.4 × Canopy Gap
```

### County Grid (200m cells)

```
Tree Priority Score =
  0.30 × Canopy Gap Score
+ 0.25 × Impervious Surface Score
+ 0.15 × Heat Proxy Score
+ 0.15 × Stormwater/Stream Score
+ 0.10 × Community Benefit Score
+ 0.05 × Feasibility Score
```

See `docs/methodology.md` for full details.

---

## Limitations

- Canopy raster must be downloaded manually (no automated raster export yet).
- LULC raster must be downloaded manually.
- Parcel and soil data are large and optional.
- Fine-scale gaps may be missed at 30m canopy resolution.
- Private vs. public land ownership is not yet distinguished.

---

## Future Improvements

- Automated canopy raster export via ImageServer `exportImage`
- County-bounded parcel and soil downloads (avoid full-state download)
- Equity layer (EJ Screen / HOLC redlining)
- Canopy change detection (multi-year)
- Tree canopy goal targets (e.g. 40% canopy cover)
- Export PDF planting plans
