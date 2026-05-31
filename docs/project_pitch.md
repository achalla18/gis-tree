# TreePrioritize Maryland — Project Pitch

## What It Does

TreePrioritize Maryland is an open-source GIS decision-support tool that identifies
the highest-impact locations for tree planting across Maryland counties.

It is built for tree clubs, conservation groups, school environmental programs, and
local planners who want a data-driven answer to:

> *"If we can plant 50 trees this year, exactly where do they go?"*

---

## The Problem It Solves

Most tree-planting programs rely on informal site selection — a staff member drives
around, spots a bare lot, and marks it on a paper map. This approach misses:

- Areas with the highest canopy gaps relative to surrounding neighborhoods
- Sites that would reduce urban heat or intercept stormwater most effectively
- Locations near schools and parks where trees provide the greatest community benefit
- Areas where soil conditions and infrastructure make planting actually feasible
- Sites where community stewardship will ensure the tree survives long-term

The result: trees get planted where it is easy, not where they are needed most.

---

## How It Works

### Real Data Only

TreePrioritize Maryland uses eight public GIS datasets from Maryland iMAP,
Chesapeake Conservancy, and USDA NRCS. No scores are invented. If a dataset
is missing, the pipeline stops and tells you exactly what to download.

| Layer | Source | Resolution |
|---|---|---|
| Tree canopy cover raster | Maryland iMAP / UMD | 30m |
| Land use / land cover raster | Chesapeake Conservancy (2024 Edition) | 1m |
| Streams and waterbodies | Maryland iMAP FeatureServer | Vector |
| Road centerlines | Maryland iMAP FeatureServer | Vector |
| Public schools | Maryland iMAP FeatureServer | Vector |
| Parks and protected lands | Maryland iMAP FeatureServer | Vector |
| SSURGO soils (drainage class) | USDA NRCS / Maryland iMAP | Vector |
| County boundaries | Maryland iMAP FeatureServer | Vector |

### Two-Stage Scoring Model

**Stage 1 — Plantability Gate**

Each 250m × 250m grid cell is filtered. A cell fails the gate if it is:
- >= 20% covered by water
- >= 70% impervious (buildings and roads)
- >= 75% existing tree canopy (already well-treed)
- < 10% plantable land (no room for a new tree)

**Stage 2 — Six-Component Priority Score**

```
score = plantability_gate × (stewardship / 100) × weighted_sum
```

| Component | Weight | What It Measures |
|---|---|---|
| Canopy Opportunity | 27% | Canopy gap + i-Tree stocking need |
| Heat Mitigation | 22% | Impervious cover + canopy gap + road proximity |
| Stormwater Benefit | 18% | Impervious area + stream proximity + plantable land |
| Community Benefit | 13% | School and park proximity + pedestrian access |
| Feasibility | 12% | Stewardship + soil quality + plantable land + no obstacles |
| Long-Term Success | 8% | Soil drainage + stewardship + access for maintenance |

The stewardship readiness score acts as a continuous multiplier (0.45–1.0),
reflecting community capacity to maintain planted trees. Based on the Philadelphia
urban forestry stewardship study, which found community support matters as much
as environmental need.

**Priority Tiers**

| Score | Label |
|---|---|
| >= 85 | Very High Priority |
| >= 70 | High Priority |
| >= 55 | Medium Priority |
| >= 40 | Low Priority |

### Tree Species Recommendations

Each recommended site gets a species suggestion based on site conditions:
- Stream proximity → River birch, Sycamore, Swamp white oak
- High impervious + low canopy → White oak, Black gum, Red maple
- Roadside location → Serviceberry, Eastern redbud, Black gum
- Poorly-drained soil → River birch, Red maple, Swamp white oak
- Well-drained soil → White oak, Black gum, Serviceberry

All species are native to Maryland or the Mid-Atlantic region.

---

## Results (Three Counties Scored)

| County | Grid cells | Passed plantability gate | Recommended sites |
|---|---|---|---|
| Frederick | 27,723 | 20,826 (75%) | 963 |
| Howard | 10,579 | 8,008 (76%) | 2,011 |
| Montgomery | 20,830 | 16,337 (78%) | 1,767 |

Total: **4,741 recommended planting sites** identified across three counties.

---

## Who It Is For

| Audience | How They Use It |
|---|---|
| Tree clubs / volunteer planners | Find the top 50 sites in their county before a planting day |
| School environmental programs | Identify nearby high-need sites for student stewardship projects |
| Local government planners | Prioritize capital budget for street tree planting by need, not convenience |
| Conservation nonprofits | Build a data-backed case for funding in specific high-need communities |
| Researchers | Reproduce or modify the scoring methodology for other states |

---

## What Makes This Different

**Not a static map.** Other tree canopy tools show where canopy is low.
TreePrioritize Maryland shows where to plant next, accounting for feasibility,
community benefit, stewardship capacity, and stormwater impact simultaneously.

**Real data, not estimates.** Every input comes from a public authoritative source.
The methodology is documented and data provenance is tracked.

**Runnable, not just viewable.** A planner can download it, run the pipeline for
their county, and have a prioritized planting list in CSV format the same day.
No GIS license required.

**Transparent.** The scoring model is intentionally human-readable. A tree club
volunteer with no GIS background can read `docs/scoring.md` and understand why
a specific site ranked #1.

---

## Tech Stack

| Component | Technology |
|---|---|
| GIS processing | Python, GeoPandas, Rasterio, Rasterstats |
| Spatial analysis | Shapely, PyProj (EPSG:26985 analysis, EPSG:4326 export) |
| Frontend | React, Vite, Leaflet, React-Leaflet |
| Data delivery | Static GeoJSON + CSV (no live API calls from browser) |
| Data sources | Maryland iMAP ArcGIS REST API, Chesapeake Conservancy, USDA NRCS |

No Flask, FastAPI, or database. The frontend is a static React app that reads
processed GeoJSON files directly. Runs locally without a server.

---

## Future Improvements

- **Equity layer** — overlay EPA EJScreen or HOLC redlining data to prioritize underserved neighborhoods
- **Ownership filtering** — mask private parcels, focus recommendations on public and institutional land
- **Goal tracking** — set a county canopy cover target (e.g. 40%) and show how many planting cycles it takes
- **Multi-year change detection** — compare canopy rasters across years to identify loss zones
- **Field-ready export** — PDF planting plan or shapefile for download by field crews
- **Expand to all 24 Maryland counties** — currently 3 of 24 counties are scored

---

## How to Run It

```bash
pip install -r requirements.txt
python backend/download_data.py --county Frederick --county-layers
python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30
# [download LULC from ScienceBase — see docs/datasets.md]
python backend/download_data.py --county Frederick --large-county-layers
python backend/run_county_pipeline.py Frederick
cd frontend && npm install && npm run dev
```

Open http://localhost:5173
