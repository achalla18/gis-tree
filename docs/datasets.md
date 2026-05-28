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

## Manual Download Datasets

These datasets cannot be downloaded automatically.

### Maryland Canopy Cover Raster

**Required for scoring.**  
Path: `data/raw/canopy/maryland_canopy.tif`

The canopy cover raster is a 30m resolution GeoTIFF showing percent tree
canopy cover across Maryland, produced by the University of Maryland.

To download:
1. Visit `https://mdgeodata.md.gov/imap/rest/services/Biota/MD_CanopyCover/ImageServer`
2. Use the `exportImage` endpoint to export as GeoTIFF, or download the packaged
   raster from the Maryland iMAP Open Data Portal.
3. Save to `data/raw/canopy/maryland_canopy.tif`.

### Chesapeake Bay Program LULC Raster

**Required for scoring.**  
Path: `data/raw/landcover/chesapeake_lulc.tif`

High-resolution land use / land cover raster from the Chesapeake Bay Program.
Used to compute impervious surface fractions per grid cell.

Relevant LULC classes:
| Class | Description |
|---|---|
| 1 | Tree canopy over grass/shrub |
| 2 | Tree canopy over impervious |
| 3 | Impervious roads |
| 4 | Impervious non-road |
| 7 | Open water |

Download: https://www.chesapeakeconservancy.org/conservation-innovation-center/high-resolution-data/land-use-data-project/

---

## Download Manifest

Every successful API download appends an entry to:
```
data/raw/download_manifest.json
```

The manifest records the URL, output path, timestamp, feature count, and scope
(statewide or county) for each download. This lets you audit what data is
cached and when it was last refreshed.
