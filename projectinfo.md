# TreePrioritize Maryland — Project Overview

A real-data GIS decision-support tool that identifies the highest-impact locations
for tree planting across Maryland counties.

---

## What It Is

TreePrioritize Maryland is an open-source Python + React application that answers
one specific question for tree clubs, conservation groups, schools, and local planners:

> **"If we can plant 50 trees this year, exactly where do they go?"**

It is not a static map showing where trees are missing. It is a prioritization engine
that combines canopy gap data, urban heat exposure, stormwater runoff potential,
community proximity, soil conditions, and stewardship feasibility into a single ranked
score for every 250-meter grid cell in a county.

The project covers three Maryland counties with full results: Frederick (963 sites),
Howard (2,011 sites), and Montgomery (1,767 sites), for a total of **4,741 recommended
planting sites**.

---

## The Problem

Most tree-planting programs rely on informal site selection. Someone drives around,
notices a bare lot, and marks it on a map. This approach consistently misses:

- Areas with the highest canopy deficits relative to surrounding neighborhoods
- Sites where trees would reduce urban heat island effects most
- Locations near schools and parks where community benefit is highest
- Areas where soil conditions make long-term tree survival likely
- Sites where community stewardship capacity will keep trees alive

The result: trees get planted where it is easy, not where they are needed most.

---

## Development History

The project was built in six phases.

### Phase 1 — Scaffold and API Downloader

The foundation: directory structure, a paginated ArcGIS REST API downloader, a
download manifest to track data provenance, and the initial requirements file.

Key files: `backend/src/api_client.py`, `backend/download_data.py`, `backend/src/manifest.py`

All Maryland iMAP public vector layers (streams, roads, schools, parks, county
boundaries) are downloaded via the ArcGIS FeatureServer REST API with automatic
pagination and Esri-to-GeoJSON geometry conversion.

### Phase 2 — County-Bounded Downloads

Statewide vector layers are enormous (500k+ road centerlines, 2M+ parcels). Phase 2
added county-bounded downloads: the county polygon boundary is used as a spatial
filter, the API returns only intersecting features, and GeoPandas clips to the exact
county boundary before saving.

This reduced download size by 10-50x per layer (e.g., 500k statewide roads to ~6-17k
per county).

Key files: `backend/src/county_utils.py`, updated `backend/download_data.py`

### Phase 3 — Real GIS Scoring Pipeline

The core of the project. A two-stage scoring model was designed and implemented:

**Stage 1 - Plantability Gate:** Each 250m grid cell is eliminated if it is too
impervious (>= 70%), too wet (>= 20% water), already well-treed (>= 75% canopy),
or has no planting space (< 10% plantable land, when LULC data exists).

**Stage 2 - Six-Component Priority Score:** Surviving cells are scored on six
components derived from real raster and vector GIS data. The final score is the
product of the plantability gate, a stewardship multiplier, and the weighted sum
of the six components.

Key files: `backend/src/config.py`, `backend/src/raster_metrics.py`,
`backend/src/vector_metrics.py`, `backend/src/create_grid.py`,
`backend/src/county_scoring.py`, `backend/src/statewide_scoring.py`,
`backend/src/recommend_trees.py`, `backend/src/export_results.py`

### Phase 4 — Polish, Tooling, and Frontend

This phase added operational tooling and a complete React frontend:

- `backend/project_status.py` — checklist showing what data is ready
- `backend/validate_data.py` — multi-mode validation (quick, scoring, frontend, deep)
- `backend/src/logger.py` — file + console logging
- `backend/src/quality_checks.py` — runtime score range and geometry warnings
- React frontend with five tabs: Maryland Overview, County Detail, Top Sites,
  Methodology, and Data Status

The frontend reads static GeoJSON and CSV files produced by the pipeline. It never
calls live GIS APIs. All five tabs are informed by real pipeline outputs.

### Phase 5 — Raster API Support and Preprocessing

The canopy cover raster is served by Maryland iMAP's ArcGIS ImageServer. Phase 5
added an ImageServer `exportImage` client that downloads a county-bounded raster tile
via the API, verifies it with Rasterio, and saves it to the county data folder.

A raster preprocessing module clips statewide rasters to county boundaries using
`rasterio.mask.mask`. An inspection script (`inspect_rasters.py`) reads raster
metadata without loading the full file into memory and verifies LULC class codes
against the configuration.

The county pipeline was updated to prefer county-specific rasters over the statewide
fallback and to record the exact raster path used in `metadata.json`.

Key files: `backend/src/raster_api_client.py`, `backend/src/raster_preprocess.py`,
`backend/preprocess_rasters.py`, `backend/inspect_rasters.py`

### Phase 6 — Soil Integration and Full-County LULC

The final phase integrated two improvements that significantly improved scoring quality:

**Real SSURGO soils data.** Maryland iMAP serves USDA NRCS SSURGO soil polygons via
an ArcGIS REST API. Each soil polygon has a `DRAINCLASS` field (e.g., "Well drained",
"Poorly drained") and `HYDROLGRP` field (A/B/C/D hydrologic group). These are mapped
to a soil suitability score and fed into the feasibility and long-term success scoring
components. Tree species recommendations also use soil drainage class to distinguish
riparian species (river birch, sycamore) from upland species (white oak, black gum).

**County-specific 1m LULC rasters.** The Chesapeake Bay Program 2024 Edition provides
county-level tiles at 1-meter resolution from ScienceBase. These replaced the statewide
30m fallback raster, which had partial coverage for some counties. The 1m rasters are
significantly more detailed but require 20-120 minutes of processing time per county.

All three counties were re-run with full 1m LULC coverage and real SSURGO soil data.

---

## Technical Architecture

```
TreeGIS/
+-- backend/              Python processing pipeline
|   +-- src/              Core modules
|   |   +-- config.py     All constants: CRS, LULC codes, scoring weights
|   |   +-- api_client.py ArcGIS REST paginated downloader
|   |   +-- raster_api_client.py  ImageServer exportImage client
|   |   +-- county_utils.py       County boundary matching and spatial clip
|   |   +-- load_data.py          County-specific + statewide fallback loaders
|   |   +-- create_grid.py        250m x 250m county grid
|   |   +-- raster_metrics.py     Canopy gap + LULC percentages via rasterstats
|   |   +-- vector_metrics.py     Stream/road/school/park proximity + soil scoring
|   |   +-- county_scoring.py     Six-component grid cell scoring
|   |   +-- statewide_scoring.py  County-level ranking
|   |   +-- recommend_trees.py    Rule-based species recommendations
|   |   +-- export_results.py     GeoJSON/CSV export + frontend sync
|   +-- download_data.py          Vector + raster download CLI
|   +-- run_county_pipeline.py    End-to-end county scoring run
|   +-- run_statewide_pipeline.py End-to-end statewide scoring run
|
+-- frontend/             React + Vite + Leaflet
|   +-- src/components/
|       +-- MarylandOverviewMap.jsx    Choropleth of all 24 counties
|       +-- CountyDetailMap.jsx        250m grid with per-cell scores
|       +-- TopSitesTable.jsx          Filterable ranked planting sites
|       +-- MethodologyPanel.jsx       Scoring formulas and documentation
|       +-- DataStatusPanel.jsx        Pipeline run history and inputs
|
+-- data/
|   +-- raw/              Cached API downloads and manual rasters
|   +-- processed/        Pipeline outputs (GeoJSON, CSV, JSON)
|
+-- docs/                 Methodology, datasets, scoring, reproducibility
```

**No database. No server-side API. No authentication.** The backend writes static
files to `data/processed/`, which the pipeline copies to `frontend/public/processed/`.
The React app reads those files at page load. This design means the frontend can be
served from any static file host without a backend.

---

## Data Sources

| Layer | Source | Resolution | How Obtained |
|---|---|---|---|
| Tree canopy cover | Maryland iMAP / UMD | 30m | ImageServer API or manual |
| Land use / land cover | Chesapeake Conservancy 2024 Ed. | 1m | Manual from ScienceBase |
| Streams / waterbodies | Maryland iMAP FeatureServer | Vector | ArcGIS REST API |
| Road centerlines | Maryland iMAP FeatureServer | Vector | ArcGIS REST API |
| Public schools | Maryland iMAP FeatureServer | Vector | ArcGIS REST API |
| Parks / protected lands | Maryland iMAP FeatureServer | Vector | ArcGIS REST API |
| SSURGO soils | USDA NRCS via Maryland iMAP | Vector | ArcGIS REST API |
| County boundaries | Maryland iMAP FeatureServer | Vector | ArcGIS REST API |

All Maryland iMAP layers are served from `https://mdgeodata.md.gov/imap/rest/services/`.
All downloads are cached to `data/raw/` and tracked in `data/raw/download_manifest.json`.

---

## The Scoring Model

### Coordinate Reference Systems

All distance and area calculations use **EPSG:26985** (NAD83 / Maryland State Plane,
in metres). All exports and frontend files use **EPSG:4326** (WGS84). Reprojection
happens automatically before analysis and after export.

### Stage 1 — Plantability Gate

Each 250m x 250m grid cell is assigned a gate value of 1 (plantable) or 0 (not
plantable). A cell is excluded if ANY of the following are true:

| Condition | Threshold | Why |
|---|---|---|
| Water coverage | >= 20% | No room for trees in water bodies |
| Impervious coverage | >= 70% | Dominated by buildings and roads |
| Canopy coverage | >= 75% | Already well-treed |
| Plantable land | < 10% | Insufficient ground for a new tree |

The "Possible UTC" concept from Locke et al. (2010) forms the basis of this gate.

### Stage 2 — Six-Component Priority Score

```
tree_priority_score =
    plantability_gate                        (0 or 1)
  x (stewardship_readiness_score / 100)      (0.45 to 1.0 multiplier)
  x (
      0.27 x canopy_opportunity_score
    + 0.22 x heat_mitigation_score
    + 0.18 x stormwater_benefit_score
    + 0.13 x community_benefit_score
    + 0.12 x feasibility_score
    + 0.08 x long_term_success_score
    )
```

All component scores are 0-100 and are NOT normalized within a county, so scores
remain directly comparable across counties.

#### Component Formulas

**Canopy Opportunity (weight 0.27)**
```
stocking_need = 100 x (1 - tree_canopy_lulc / (tree_canopy_lulc + plantable))
canopy_opportunity = 0.60 x canopy_gap + 0.40 x stocking_need
```
canopy_gap = 100 - canopy_percent. Stocking need is the i-Tree formula: how much of
the possible canopy space is currently unfilled?

**Heat Mitigation (weight 0.22)**
```
heat_mitigation = 0.55 x impervious_percent + 0.35 x canopy_gap + 0.10 x road_adjacency_score
```
High impervious cover + low canopy + proximity to roads = greatest urban heat island
benefit from new trees.

**Stormwater Benefit (weight 0.18)**
```
stormwater_benefit = 0.45 x impervious_percent + 0.35 x stream_buffer_score + 0.20 x plantable_percent
```
Trees near impervious surfaces and streams intercept the most runoff.

**Community Benefit (weight 0.13)**
```
community_benefit = 0.45 x school_score + 0.35 x park_score + 0.20 x access_score
```
Sites near schools and parks provide the greatest visible community benefit.

**Feasibility (weight 0.12)**
```
feasibility = 0.35 x stewardship_readiness + 0.30 x plantable_percent
            + 0.20 x soil_suitability_score + 0.15 x constraint_avoidance
```
Can a volunteer tree club realistically plant and maintain a tree here?

**Long-Term Success (weight 0.08)**
```
long_term_success = 0.35 x soil_suitability_score + 0.25 x stewardship_readiness
                  + 0.20 x constraint_avoidance   + 0.20 x access_score
```
Will the tree survive long-term? Soil drainage is the strongest predictor.

### Stewardship Readiness Multiplier

The stewardship score is a continuous multiplier (0.45-1.0) that reflects community
capacity and public land access. Based on the Philadelphia urban stewardship study,
which found community support matters as much as environmental need.

| Tier | Score | Condition |
|---|---|---|
| On public grounds | 100 | Cell centroid within 50m of a school or park |
| Near institution | 80 | Within 250m of a school or park |
| Road corridor | 65 | Road within 100m AND plantable >= 10% |
| Default | 45 | Private/unknown ownership |

### Soil Suitability Scoring

SSURGO DRAINCLASS is mapped to a planting suitability score. This feeds into both
feasibility and long-term success components, and drives tree species selection.

| Drainage Class | Score |
|---|---|
| Well drained | 90 |
| Moderately well drained | 80 |
| Somewhat excessively drained | 60 |
| Somewhat poorly drained | 55 |
| Excessively drained | 40 |
| Poorly drained | 35 |
| Very poorly drained | 20 |

HYDROLGRP contributes 30% of the final soil score: B=85, A=75, C=60, D=40.

`soil_suitability = 0.70 x drain_score + 0.30 x hydro_score`

### Priority Tiers

| Score Range | Label |
|---|---|
| >= 85 | Very High Priority |
| >= 70 | High Priority |
| >= 55 | Medium Priority |
| >= 40 | Low Priority |
| > 0 | Not Recommended |
| 0 | Not Plantable |

A site is flagged **Recommended** (is_recommended = 1) when it scores >= 55, passes
the plantability gate, has stewardship >= 50, feasibility >= 40, and plantable >= 10%.

### Tree Species Recommendations

Each recommended site gets a native species suggestion based on site conditions.
Rules apply in priority order — first match wins.

| Priority | Condition | Recommended Species |
|---|---|---|
| 1 | Within 100m of stream | River birch, Sycamore, Swamp white oak |
| 2 | >= 60% impervious AND <= 30% canopy | White oak, Black gum, Red maple |
| 3 | Within 30m of road | Serviceberry, Eastern redbud, Black gum |
| 4 | Poorly drained soil | River birch, Red maple, Swamp white oak |
| 5 | Well drained soil | White oak, Black gum, Serviceberry |
| 6 | Default | White oak, Red maple, Serviceberry |

All species are native to Maryland or the Mid-Atlantic region.

---

## Results

Three Maryland counties have been scored with full 1m LULC and SSURGO soils data.

| County | Grid Cells | Passed Gate | Recommended Sites |
|---|---|---|---|
| Frederick | 27,723 | 20,826 (75%) | 963 |
| Howard | 10,579 | 8,008 (76%) | 2,011 |
| Montgomery | 20,830 | 16,337 (78%) | 1,767 |

**Total: 4,741 recommended planting sites across three counties.**

All three counties use county-specific 1m LULC rasters (2021 snapshot, 2024 Edition)
and county-specific SSURGO soils data. All scores are from real data — no synthetic
or placeholder values.

---

## How to Run It

### Prerequisites

- Python 3.10 or later
- Node.js 18 or later (frontend only)
- ~8 GB disk space (rasters + vector cache per county)

### Step 1 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 2 — Download public vector data

```bash
python backend/download_data.py --all
```

Downloads county boundaries, streams, roads, schools, and parks via the Maryland
iMAP ArcGIS REST API. All files go to `data/raw/`.

### Step 3 — Download county-specific data

```bash
# Vector layers
python backend/download_data.py --county Frederick --county-layers --skip-large

# Canopy raster via ImageServer API
python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30

# SSURGO soils
python backend/download_data.py --county Frederick --large-county-layers
```

### Step 4 — Download LULC raster (manual)

1. Visit https://www.sciencebase.gov/catalog/item/66d099c9d34e98e8a924e574
2. Find the child item for your county (e.g., `howa_24027_lulc_2021_2024-Edition.tif`)
3. Download the `_2021_2024-Edition.tif` file
4. Move it to `data/raw/counties/{CountyFolder}/landcover.tif`

County FIPS codes: Frederick=fred_24021, Howard=howa_24027, Montgomery=mont_24031,
Prince George's=prge_24033, Anne Arundel=anar_24003

### Step 5 — Run the county pipeline

```bash
python backend/run_county_pipeline.py Frederick
```

Expected runtime: 20-120 minutes (1m LULC rasters require significant processing).

### Step 6 — Run the frontend

```bash
cd frontend && npm install && npm run dev
```

Open http://localhost:5173

---

## Frontend Tabs

| Tab | Content |
|---|---|
| Maryland Overview | Choropleth map of all 24 Maryland counties by tree need score |
| County Detail | Interactive 250m grid with per-cell scores, tooltips, species recommendations |
| Top Sites | Filterable ranked table of recommended planting sites |
| Methodology | Scoring formulas, component weights, data sources |
| Data Status | Pipeline run history, input files used, timestamps |

---

## Technical Challenges Encountered

### Windows CP1252 Encoding

Python on Windows uses CP1252 for console output. Unicode characters like the
greater-than-or-equal sign and arrow characters, which display fine on Linux/Mac
terminals, cause `UnicodeEncodeError` on Windows. This caused several pipeline
crashes mid-run. Fixed by replacing all Unicode symbols with ASCII equivalents
across four files: `quality_checks.py`, `inspect_rasters.py`, `county_utils.py`.

### Partial LULC Coverage

The statewide LULC raster had incomplete coverage over some counties — only 12% of
Howard County cells had land cover data. Without LULC, `plantable_percent` was NaN,
which suppressed `feasibility_score`. This caused all Howard cells to score below the
original recommendation threshold of 70. Fixed by: (1) downloading county-specific 1m
tiles for full coverage, and (2) lowering the recommendation threshold to 55, consistent
with the "Medium Priority" tier description in all documentation.

### Git Large File Push

A 68MB county landcover raster was accidentally committed and caused HTTP 408 timeouts
during push. Resolved with `git rm --cached`, `.gitignore` update, `git reset --soft`,
and recommit without the raster. Rasters are now gitignored at
`data/raw/counties/**/*.tif`.

### SSURGO Column Name

The tree species recommendation function was looking for the drainage class under
names like `DRCLASSDCD` and `drainagecl`, but the actual SSURGO column name from
the Maryland iMAP API is `DRAINCLASS`. All species recommendations were falling
through to the default rule. Fixed by adding `DRAINCLASS` as the first entry in the
column lookup list.

### 1m Raster Processing Time

The 1m LULC rasters (covering a full county at 1-meter pixel resolution) are
significantly larger than 30m rasters. `rasterstats.zonal_stats` with categorical
mode on a 1m raster for 27,000 grid cells takes 20-120 minutes depending on county
size. This is expected behavior — higher resolution means more accurate LULC
percentages but longer runtimes.

---

## Known Limitations

- **30m canopy raster** may miss fine-grained urban gaps (a single backyard at 30m
  resolution may not register as a gap)
- **No parcel ownership data** in scoring — stewardship uses a proximity-to-schools/parks
  proxy instead of actual land ownership records
- **Equity layer not integrated** — high-need sites in historically underserved
  communities are not weighted differently
- **Climate projections not used** — scores reflect current conditions only
- **Manual LULC download** — the Chesapeake Conservancy does not provide a
  machine-readable download API; the ScienceBase file must be downloaded by hand

---

## Research Basis

| Citation | Relevance |
|---|---|
| Locke et al. (2010), USDA/NRS | Possible UTC concept; separating need from suitability |
| i-Tree Landscape | Tree stocking need formula |
| USDA Forest Service UTC Assessment (2021) | Combining canopy, impervious, heat, socioeconomic data |
| Nyelele & King (2022) | Comparison of i-Tree vs. spatial decision-support tools |
| Philadelphia stewardship study | Community capacity matters as much as environmental need |
| USFS spatial decision-support (Baltimore) | Heat, stormwater, and pollution tradeoffs |

---

## Future Improvements

- **Equity layer** — overlay EPA EJScreen or HOLC redlining data to prioritize
  underserved communities
- **Ownership filtering** — mask private parcels, focus recommendations on public
  and institutional land
- **Goal tracking** — set a county canopy cover target (e.g., 40%) and show how many
  planting cycles are required to reach it
- **Canopy change detection** — compare rasters across years to identify loss zones
- **Field-ready export** — PDF planting plan or shapefile for download by field crews
- **Expand to all 24 Maryland counties** — currently 3 of 24 counties are scored
- **Test suite** — pytest unit tests for scoring formulas and county name matcher

---

## Repository

Source code: https://github.com/achalla18/gis-tree.git

```bash
git clone https://github.com/achalla18/gis-tree.git
cd gis-tree
python backend/project_status.py
```
