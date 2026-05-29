# Datasets

All data used by TreePrioritize Maryland is real public GIS data. No synthetic
or mock data is used at any point.

---

## API Endpoint Reference

| Layer | Type | Query URL | Default Scope | Notes |
|---|---|---|---|---|
| Canopy | ImageServer | `…/MD_CanopyCover/ImageServer/query` | catalog only | raster export later |
| Streams | FeatureServer/2 | `…/MD_Waterbodies/FeatureServer/2/query` | statewide or county | required |
| Roads | MapServer/0 | `…/MD_RoadCenterlinesComprehensive/MapServer/0/query` | statewide or county | required |
| Schools | FeatureServer/5 | `…/MD_EducationFacilities/FeatureServer/5/query` | statewide or county | required |
| Parks | FeatureServer/5 | `…/MD_ProtectedLands/FeatureServer/5/query` | statewide or county | required |
| Parcels | MapServer/0 | `…/MD_ParcelBoundaries/MapServer/0/query` | county only preferred | large |
| Soils | MapServer/0 | `…/MD_SSURGOSoils/MapServer/0/query` | county only preferred | large |
| County Boundaries | FeatureServer/0 | `…/MD_PhysicalBoundaries/FeatureServer/0/query` | statewide | required for county work |

Base URL for all Maryland iMAP services: `https://mdgeodata.md.gov/imap/rest/services/`

---

## Statewide API-Downloaded Datasets

These are downloaded via `python backend/download_data.py --all`.

### Canopy Cover — ImageServer Catalog

| Field | Value |
|---|---|
| Service type | ArcGIS ImageServer |
| Service URL | `https://mdgeodata.md.gov/imap/rest/services/Biota/MD_CanopyCover/ImageServer` |
| Catalog query | `https://mdgeodata.md.gov/imap/rest/services/Biota/MD_CanopyCover/ImageServer/query` |
| Cached output | `data/raw/canopy/canopy_catalog.json` |

**Important:** `canopy_catalog.json` contains catalog metadata (dataset names,
spatial reference). It is **not** the raster. See Manual Datasets below.

Known catalog record:
- OBJECTID: 1  
- Name: `Biota_MD_CanopyCover_30m_UMD`  
- Spatial Reference: 102100 / 3857 (Web Mercator)

### Maryland Rivers and Streams

| Field | Value |
|---|---|
| Layer URL | `https://mdgeodata.md.gov/imap/rest/services/Hydrology/MD_Waterbodies/FeatureServer/2` |
| Query URL | `…/FeatureServer/2/query` |
| Statewide output | `data/raw/streams/streams.geojson` |
| County output | `data/raw/counties/{CountyFolder}/streams.geojson` |

The `f=geojson` query may fail on this endpoint in some browsers. The downloader
automatically falls back to `f=json` with Esri-to-GeoJSON conversion.

### Maryland Road Centerlines

| Field | Value |
|---|---|
| Layer URL | `https://mdgeodata.md.gov/imap/rest/services/Transportation/MD_RoadCenterlinesComprehensive/MapServer/0` |
| Statewide output | `data/raw/roads/roads.geojson` |
| County output | `data/raw/counties/{CountyFolder}/roads.geojson` |

### Maryland Public Schools

| Field | Value |
|---|---|
| Layer URL | `https://mdgeodata.md.gov/imap/rest/services/Education/MD_EducationFacilities/FeatureServer/5` |
| Statewide output | `data/raw/schools/schools.geojson` |
| County output | `data/raw/counties/{CountyFolder}/schools.geojson` |

### Maryland Protected Lands (Parks)

| Field | Value |
|---|---|
| Layer URL | `https://mdgeodata.md.gov/imap/rest/services/Environment/MD_ProtectedLands/FeatureServer/5` |
| Statewide output | `data/raw/parks/parks.geojson` |
| County output | `data/raw/counties/{CountyFolder}/parks.geojson` |

### Maryland County Boundaries

| Field | Value |
|---|---|
| Layer URL | `https://mdgeodata.md.gov/imap/rest/services/Boundaries/MD_PhysicalBoundaries/FeatureServer/0` |
| Output | `data/raw/maryland_counties/maryland_counties.geojson` |

---

## Optional Large Datasets (county-bounded preferred)

Parcel and soil data are large. Downloading them statewide is impractical.
The preferred approach is to download only for the county you are analyzing.

### Maryland Parcel Boundaries

| Field | Value |
|---|---|
| Layer URL | `https://mdgeodata.md.gov/imap/rest/services/PlanningCadastre/MD_ParcelBoundaries/MapServer/0` |
| County output | `data/raw/counties/{CountyFolder}/parcels.geojson` |
| Statewide (large) | `data/raw/parcels/parcels.geojson` |
| Download | `python backend/download_data.py --county Frederick --large-county-layers` |

### Maryland SSURGO Soils

| Field | Value |
|---|---|
| Layer URL | `https://mdgeodata.md.gov/imap/rest/services/Geoscientific/MD_SSURGOSoils/MapServer/0` |
| County output | `data/raw/counties/{CountyFolder}/ssurgo_soils.geojson` |
| Statewide (large) | `data/raw/soils/ssurgo_soils.geojson` |
| Download | `python backend/download_data.py --county Frederick --large-county-layers` |

---

## County-Bounded Download Process

For large layers (parcels, soils) and for faster county-specific workflows:

1. The downloader reads `data/raw/maryland_counties/maryland_counties.geojson`
   to get the county boundary.
2. A bounding-box **envelope** is sent as a spatial filter to the ArcGIS REST
   API (`geometryType=esriGeometryEnvelope`, `spatialRel=esriSpatialRelIntersects`).
3. The envelope result is saved to a temporary file.
4. GeoPandas clips the features precisely to the county polygon boundary.
5. The clipped result is saved to `data/raw/counties/{CountyFolder}/{layer}.geojson`.
6. The temporary file is deleted (unless `--keep-temp` is passed).

This process significantly reduces download size and processing time compared
to downloading the full statewide layer.

---

## Raster Workflow

There are three ways to get raster data ready for the scoring pipeline.
Choose the one that matches your situation.

### Option A — Export county canopy from the Maryland ImageServer (recommended)

If county boundaries are downloaded, the canopy raster can be exported
directly from the Maryland iMAP ImageServer API:

```bash
python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30
```

Output: `data/raw/counties/Frederick/canopy.tif`

This exports a 30m resolution GeoTIFF for the county bounding box and
verifies it can be opened with Rasterio.

If the export fails, the script prints a clear message explaining where
to place a manually-downloaded raster.

### Option B — Clip statewide rasters to county

If you already have the statewide rasters downloaded locally, you can clip
them to any county without downloading again:

```bash
python backend/preprocess_rasters.py --county Frederick --clip-canopy
python backend/preprocess_rasters.py --county Frederick --clip-landcover
python backend/preprocess_rasters.py --county Frederick --all
```

Output:
- `data/raw/counties/Frederick/canopy.tif`
- `data/raw/counties/Frederick/landcover.tif`

### Option C — Manual download (fallback)

Place rasters at the statewide paths and the pipeline will use them:
- `data/raw/canopy/maryland_canopy.tif`
- `data/raw/landcover/chesapeake_lulc.tif`

---

## Canopy Raster Details

**Service:** Maryland Canopy Cover ImageServer  
**URL:** `https://mdgeodata.md.gov/imap/rest/services/Biota/MD_CanopyCover/ImageServer`

The canopy cover raster is a 30m resolution GeoTIFF showing percent tree
canopy cover across Maryland, produced by the University of Maryland.
Pixel values are 0–100 (percent canopy cover).

To download manually:
1. Visit the service URL above.
2. Use the `exportImage` endpoint or the Maryland iMAP Open Data Portal.
3. Save to `data/raw/canopy/maryland_canopy.tif`.

Inspect the raster after downloading:

```bash
python backend/inspect_rasters.py --canopy
python backend/inspect_rasters.py --county Frederick
```

---

## Chesapeake Bay Program LULC Raster

**Required for scoring.**  
Path: `data/raw/landcover/chesapeake_lulc.tif`

High-resolution (1m) land use / land cover raster from the Chesapeake Bay
Program and Chesapeake Conservancy. Used to compute impervious surface
fractions and plantable area per grid cell.

Download: https://www.chesapeakeconservancy.org/conservation-innovation-center/high-resolution-data/land-use-data-project/

Automatic download via API is **not implemented** — this raster must be
downloaded manually.

**Expected class codes** (Chesapeake Conservancy 1m LULC):

| Class | Description |
|---|---|
| 1 | Tree Canopy over turf / grass |
| 2 | Tree Canopy over impervious |
| 3 | Low Vegetation / Grass |
| 4 | Scrub / Shrub |
| 5 | Impervious Roads |
| 6 | Impervious Non-Road |
| 7 | Bare Soil |
| 8 | Wetlands / Floodplain |
| 9 | Open Water |

These codes are configured in `backend/src/config.py`. Use
`inspect_rasters.py` to verify the actual values in your downloaded file
before running the pipeline:

```bash
python backend/inspect_rasters.py --landcover
```

Do not guess class codes. Use the dataset documentation.

---

## Download Manifest

Every successful API download appends an entry to:
```
data/raw/download_manifest.json
```

The manifest records the URL, output path, timestamp, feature count, and scope
(statewide or county) for each download. This lets you audit what data is
cached and when it was last refreshed.
