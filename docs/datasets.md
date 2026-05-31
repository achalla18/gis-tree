# Datasets

All data used by TreePrioritize Maryland is real public GIS data.
No synthetic, mock, or placeholder data is used at any point in the pipeline.

---

## API Endpoint Reference

All Maryland iMAP services use the base URL:
`https://mdgeodata.md.gov/imap/rest/services/`

| Layer | Type | Query URL | Notes |
|---|---|---|---|
| Canopy (30m) | ImageServer | `Biota/MD_CanopyCover/ImageServer/query` | Exported per county |
| Streams | FeatureServer/2 | `Hydrology/MD_Waterbodies/FeatureServer/2/query` | Required |
| Roads | MapServer/0 | `Transportation/MD_RoadCenterlinesComprehensive/MapServer/0/query` | Required |
| Schools | FeatureServer/5 | `Education/MD_EducationFacilities/FeatureServer/5/query` | Required |
| Parks | FeatureServer/5 | `Environment/MD_ProtectedLands/FeatureServer/5/query` | Required |
| Parcels | MapServer/0 | `PlanningCadastre/MD_ParcelBoundaries/MapServer/0/query` | Optional, large |
| Soils (SSURGO) | MapServer/0 | `Geoscientific/MD_SSURGOSoils/MapServer/0/query` | Optional, improves scoring |
| County Boundaries | FeatureServer/0 | `Boundaries/MD_PhysicalBoundaries/FeatureServer/0/query` | Required |

---

## Raster Datasets

### Canopy Cover Raster (30m resolution)

| Field | Value |
|---|---|
| Source | University of Maryland / Maryland iMAP |
| Service | MD_CanopyCover ImageServer |
| Resolution | 30m |
| Values | 0–100 (percent canopy cover per pixel) |
| County path | `data/raw/counties/{CountyFolder}/canopy.tif` |
| Statewide path | `data/raw/canopy/maryland_canopy.tif` |
| Download | `python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30` |

### Chesapeake Bay LULC Raster (1m resolution) — 2024 Edition

| Field | Value |
|---|---|
| Source | Chesapeake Conservancy / University of Vermont / USGS |
| Dataset | Chesapeake Bay Land Use/Land Cover Database, 2024 Edition |
| Resolution | 1 meter |
| Year | 2021 snapshot (2024 Edition release) |
| ScienceBase | https://www.sciencebase.gov/catalog/item/66d099c9d34e98e8a924e574 |
| County path | `data/raw/counties/{CountyFolder}/landcover.tif` |
| Download | Manual — download county tile from ScienceBase, place at county path |

**How to download a county tile:**
1. Visit the ScienceBase link above
2. Navigate to the child item for your county (e.g. `howa_24027_lulc_2021_2024-Edition.tif`)
3. Download the `_2021_2024-Edition.tif` file
4. Move it to `data/raw/counties/{CountyFolder}/landcover.tif`

**LULC Class Codes (Chesapeake Conservancy 2024 Edition):**

| Code Range | Class |
|---|---|
| 11–15 | Tree Canopy (over turf, impervious, bare soil, water, other) |
| 20–28 | Low Vegetation / Scrub / Grass |
| 30–38 | Impervious (roads, non-road, sidewalks) |
| 40–46 | Bare Soil / Barren |
| 50–55 | Open Water |
| 60–65 | Wetlands / Floodplain |
| 80–86 | Agricultural / Crops / Pasture |

These codes are configured in `backend/src/config.py`. Run `inspect_rasters.py --county Frederick`
to verify actual values in your downloaded file.

---

## SSURGO Soils Data

| Field | Value |
|---|---|
| Source | USDA NRCS / Maryland iMAP |
| Key fields | DRAINCLASS (drainage class), HYDROLGRP (hydrologic group) |
| County path | `data/raw/counties/{CountyFolder}/ssurgo_soils.geojson` |
| Download | `python backend/download_data.py --county Frederick --large-county-layers` |

Used in scoring for:
- `soil_suitability_score` in feasibility and long-term success components
- Tree species recommendations (DRAINCLASS drives riparian vs. upland species selection)

Feature counts per county: Frederick ~12k, Howard ~12k, Montgomery ~22k polygons.

---

## County-Bounded Download Process

For large layers (parcels, soils) the download is spatially bounded to the county:

1. Read county boundary from `data/raw/maryland_counties/maryland_counties.geojson`
2. Send county bounding box as spatial filter to ArcGIS REST API
3. Save features to temporary file
4. GeoPandas clips result precisely to county polygon boundary
5. Save clipped file to `data/raw/counties/{CountyFolder}/{layer}.geojson`
6. Delete temporary file

This reduces download size dramatically:

| Layer | Statewide (est.) | Per-county (est.) |
|---|---|---|
| Parcels | 2M+ features | 20–170k features |
| Soils | 200k+ features | 12–30k features |
| Roads | 500k+ features | 6–17k features |

---

## Data Precedence (County Pipeline)

The county pipeline resolves each layer in this order:

1. `data/raw/counties/{CountyFolder}/{layer}.geojson` — county-specific (preferred)
2. `data/raw/{layer}/{layer}.geojson` — statewide fallback
3. Exit with clear error if neither exists (required layers only)

Same pattern for rasters:
1. `data/raw/counties/{CountyFolder}/canopy.tif` — county-specific
2. `data/raw/canopy/maryland_canopy.tif` — statewide fallback
3. Exit with error if neither exists

---

## Download Manifest

Every API download appends an entry to `data/raw/download_manifest.json` recording
the URL, output path, timestamp, feature count, and county scope. Inspect it to check
when your data cache was last refreshed.
