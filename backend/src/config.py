from pathlib import Path
import sys

# ---------------------------------------------------------------------------
# Project root and data directories
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"

STATEWIDE_PROCESSED_DIR = PROCESSED_DATA_DIR / "statewide"
COUNTIES_PROCESSED_DIR  = PROCESSED_DATA_DIR / "counties"

FRONTEND_PROCESSED_DIR = PROJECT_ROOT / "frontend" / "public" / "processed"

DOWNLOAD_MANIFEST_PATH = RAW_DATA_DIR / "download_manifest.json"

# ---------------------------------------------------------------------------
# Coordinate reference systems
# ---------------------------------------------------------------------------
CRS_WGS84         = "EPSG:4326"
CRS_MD_STATE_PLANE = "EPSG:26985"   # NAD83 / Maryland (metres)
CRS_WEB_MERCATOR  = "EPSG:3857"

ANALYSIS_CRS         = CRS_MD_STATE_PLANE   # all distance/area work
WEB_CRS              = CRS_WGS84            # all outputs/exports
ARCGIS_WEB_MERCATOR  = 3857                 # WKID integer for API queries

# ---------------------------------------------------------------------------
# Grid resolution
# ---------------------------------------------------------------------------
GRID_CELL_SIZE_M = 200       # legacy constant kept for back-compat
COUNTY_GRID_SIZE_METERS = 250  # default for scoring pipeline

# ---------------------------------------------------------------------------
# Key file paths
# ---------------------------------------------------------------------------
COUNTY_BOUNDARIES_PATH  = RAW_DATA_DIR / "maryland_counties" / "maryland_counties.geojson"
CANOPY_RASTER_PATH      = RAW_DATA_DIR / "canopy" / "maryland_canopy.tif"
LANDCOVER_RASTER_PATH   = RAW_DATA_DIR / "landcover" / "chesapeake_lulc.tif"

# County-specific raw data layout
COUNTY_RAW_DIR = RAW_DATA_DIR / "counties"

COUNTY_LAYER_FILENAMES = {
    "streams": "streams.geojson",
    "roads":   "roads.geojson",
    "schools": "schools.geojson",
    "parks":   "parks.geojson",
    "parcels": "parcels.geojson",
    "soils":   "ssurgo_soils.geojson",
}

# County-specific raster filenames
COUNTY_RASTER_FILENAMES = {
    "canopy":    "canopy.tif",
    "landcover": "landcover.tif",
}

COUNTY_DOWNLOADABLE_LAYERS = ["streams", "roads", "schools", "parks", "parcels", "soils"]
LARGE_COUNTY_LAYERS        = ["parcels", "soils"]

# ---------------------------------------------------------------------------
# Maryland iMAP ArcGIS REST API endpoints
# ---------------------------------------------------------------------------
_IMAP_BASE = "https://mdgeodata.md.gov/imap/rest/services"

CANOPY_IMAGESERVER_URL = f"{_IMAP_BASE}/Biota/MD_CanopyCover/ImageServer"

API_ENDPOINTS: dict = {
    "streams": {
        "query_url":   f"{_IMAP_BASE}/Hydrology/MD_Waterbodies/FeatureServer/2/query",
        "output_path": RAW_DATA_DIR / "streams" / "streams.geojson",
    },
    "roads": {
        "query_url":   f"{_IMAP_BASE}/Transportation/MD_RoadCenterlinesComprehensive/MapServer/0/query",
        "output_path": RAW_DATA_DIR / "roads" / "roads.geojson",
    },
    "schools": {
        "query_url":   f"{_IMAP_BASE}/Education/MD_EducationFacilities/FeatureServer/5/query",
        "output_path": RAW_DATA_DIR / "schools" / "schools.geojson",
    },
    "parks": {
        "query_url":   f"{_IMAP_BASE}/Environment/MD_ProtectedLands/FeatureServer/5/query",
        "output_path": RAW_DATA_DIR / "parks" / "parks.geojson",
    },
    "parcels": {
        "query_url":   f"{_IMAP_BASE}/PlanningCadastre/MD_ParcelBoundaries/MapServer/0/query",
        "output_path": RAW_DATA_DIR / "parcels" / "parcels.geojson",
    },
    "soils": {
        "query_url":   f"{_IMAP_BASE}/Geoscientific/MD_SSURGOSoils/MapServer/0/query",
        "output_path": RAW_DATA_DIR / "soils" / "ssurgo_soils.geojson",
    },
    "county_boundaries": {
        "query_url":   f"{_IMAP_BASE}/Boundaries/MD_PhysicalBoundaries/FeatureServer/0/query",
        "output_path": COUNTY_BOUNDARIES_PATH,
    },
    "canopy_imageserver": {
        "service_url": CANOPY_IMAGESERVER_URL,
        "query_url":   f"{CANOPY_IMAGESERVER_URL}/query",
        "output_path": RAW_DATA_DIR / "canopy" / "canopy_catalog.json",
    },
}

# ---------------------------------------------------------------------------
# Land cover (LULC) class codes — Chesapeake Conservancy 2024 Edition
#
# Hierarchical codes: tens digit = major class, units = subclass
#   1x (11-15)  Tree Canopy  (over turf, impervious, bare soil, water, other)
#   2x (20-28)  Low Vegetation / Scrub / Grass / Agriculture
#   3x (30-38)  Impervious  (roads, non-road, sidewalks, etc.)
#   4x (40-46)  Bare Soil / Barren
#   5x (50-55)  Open Water
#   6x (60-65)  Wetlands / Floodplain
#   8x (80-86)  Agricultural / Crops / Pasture
#
# Update these lists if your raster uses different codes.
# Run: python backend/inspect_rasters.py --county Frederick --landcover
# to see the actual values in your raster.
# ---------------------------------------------------------------------------

# Surfaces that block tree planting and contribute to heat / runoff
IMPERVIOUS_LULC_CLASSES = [30, 31, 32, 33, 34, 35, 36, 37, 38]

# Surfaces suitable for planting (grass, scrub, bare soil, agricultural)
PLANTABLE_LULC_CLASSES = [20, 21, 22, 23, 24, 25, 26, 27, 28,
                           40, 41, 42, 43, 44, 45, 46,
                           80, 81, 82, 83, 84, 85, 86]

# Surfaces where planting is not feasible (water, wetlands)
NOT_PLANTABLE_LULC_CLASSES = [50, 51, 52, 53, 54, 55,
                               60, 61, 62, 63, 64, 65]

# Existing tree canopy classes
TREE_CANOPY_LULC_CLASSES = [11, 12, 13, 14, 15]

# Water pixels
WATER_LULC_CLASSES = [50, 51, 52, 53, 54, 55]

# ---------------------------------------------------------------------------
# Canopy raster interpretation
#
# Set CANOPY_VALUES_ARE_PERCENT = True  if pixel values are 0–100 (percent cover)
# Set CANOPY_VALUES_ARE_PERCENT = False if pixel values are 0 or 1 (binary)
# ---------------------------------------------------------------------------
CANOPY_VALUES_ARE_PERCENT = True

# ---------------------------------------------------------------------------
# Required datasets — scoring will refuse to run if any of these are missing
# ---------------------------------------------------------------------------
REQUIRED_FOR_SCORING = {
    "county_boundaries": COUNTY_BOUNDARIES_PATH,
    "canopy_raster":     CANOPY_RASTER_PATH,
    "landcover_raster":  LANDCOVER_RASTER_PATH,
    "streams":           RAW_DATA_DIR / "streams" / "streams.geojson",
    "roads":             RAW_DATA_DIR / "roads" / "roads.geojson",
    "schools":           RAW_DATA_DIR / "schools" / "schools.geojson",
    "parks":             RAW_DATA_DIR / "parks" / "parks.geojson",
}

REQUIRED_FOR_STATEWIDE = {
    "county_boundaries": REQUIRED_FOR_SCORING["county_boundaries"],
    "canopy_raster":     REQUIRED_FOR_SCORING["canopy_raster"],
    "landcover_raster":  REQUIRED_FOR_SCORING["landcover_raster"],
    "streams":           REQUIRED_FOR_SCORING["streams"],
}

REQUIRED_VECTORS = {
    "streams": REQUIRED_FOR_SCORING["streams"],
    "roads":   REQUIRED_FOR_SCORING["roads"],
    "schools": REQUIRED_FOR_SCORING["schools"],
    "parks":   REQUIRED_FOR_SCORING["parks"],
}

OPTIONAL_DATASETS = {
    "parcels":        RAW_DATA_DIR / "parcels" / "parcels.geojson",
    "soils":          RAW_DATA_DIR / "soils" / "ssurgo_soils.geojson",
    "canopy_catalog": RAW_DATA_DIR / "canopy" / "canopy_catalog.json",
}

MANUAL_DOWNLOAD_INSTRUCTIONS = {
    "canopy_raster": (
        "Option A — Export county canopy via API (if county boundaries are downloaded):\n"
        "  python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30\n"
        "  Output: data/raw/counties/Frederick/canopy.tif\n"
        "\n"
        "Option B — Clip statewide raster to county (if statewide raster already exists):\n"
        "  python backend/preprocess_rasters.py --county Frederick --clip-canopy\n"
        "\n"
        "Option C — Download statewide raster manually:\n"
        "  URL: https://mdgeodata.md.gov/imap/rest/services/Biota/MD_CanopyCover/ImageServer\n"
        "  Save to: data/raw/canopy/maryland_canopy.tif\n"
        "  Note: canopy_catalog.json is NOT the raster. See docs/datasets.md."
    ),
    "landcover_raster": (
        "Option A — Clip statewide LULC raster to county (if statewide raster exists):\n"
        "  python backend/preprocess_rasters.py --county Frederick --clip-landcover\n"
        "\n"
        "Option B — Download statewide raster manually:\n"
        "  URL: https://www.chesapeakeconservancy.org/conservation-innovation-center/\n"
        "        high-resolution-data/land-use-data-project/\n"
        "  Save to: data/raw/landcover/chesapeake_lulc.tif\n"
        "\n"
        "Automatic Chesapeake Bay LULC download via API is not implemented yet."
    ),
    "county_boundaries": (
        "Download Maryland county boundaries GeoJSON from Maryland iMAP:\n"
        "  python backend/download_data.py --counties\n"
        "Save it to: data/raw/maryland_counties/maryland_counties.geojson"
    ),
}

# ---------------------------------------------------------------------------
# Scoring weights
# ---------------------------------------------------------------------------
STATEWIDE_WEIGHTS = {
    "canopy_gap":         0.35,
    "impervious_surface": 0.30,
    "heat_proxy":         0.20,
    "stream_buffer_need": 0.15,
}

COUNTY_GRID_WEIGHTS = {
    "canopy_opportunity":  0.27,
    "heat_mitigation":     0.22,
    "stormwater_benefit":  0.18,
    "community_benefit":   0.13,
    "feasibility":         0.12,
    "long_term_success":   0.08,
}

# Legacy aliases kept for backward compat
IMPERVIOUS_CLASSES   = IMPERVIOUS_LULC_CLASSES
TREE_CANOPY_CLASSES  = TREE_CANOPY_LULC_CLASSES
OPEN_WATER_CLASSES   = WATER_LULC_CLASSES

# ---------------------------------------------------------------------------
# Tree recommendation distance thresholds (metres)
# ---------------------------------------------------------------------------
STREAM_BUFFER_NEAR_M  = 100
ROAD_BUFFER_SIDEWALK_M = 30    # updated: 30m sidewalk zone

# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------

def safe_county_folder(county_name: str) -> str:
    """Filesystem-safe folder name. 'Prince George\'s' → 'Prince_Georges'."""
    return (
        county_name.strip()
        .replace("'", "")
        .replace(".", "")
        .replace(" ", "_")
        .replace("-", "_")
        .replace("/", "_")
    )


def get_county_raw_dir(county_name: str) -> Path:
    return COUNTY_RAW_DIR / safe_county_folder(county_name)


def get_county_raw_path(county_name: str, layer_key: str) -> Path:
    filename = COUNTY_LAYER_FILENAMES.get(layer_key)
    if filename is None:
        raise ValueError(
            f"Unknown layer key '{layer_key}'. "
            f"Valid keys: {list(COUNTY_LAYER_FILENAMES.keys())}"
        )
    return get_county_raw_dir(county_name) / filename


def get_county_canopy_path(county_name: str) -> Path:
    """Return the expected county-specific canopy raster path."""
    return get_county_raw_dir(county_name) / COUNTY_RASTER_FILENAMES["canopy"]


def get_county_landcover_path(county_name: str) -> Path:
    """Return the expected county-specific landcover raster path."""
    return get_county_raw_dir(county_name) / COUNTY_RASTER_FILENAMES["landcover"]


# ---------------------------------------------------------------------------
# LULC class-code validation
# ---------------------------------------------------------------------------

def ensure_lulc_classes_configured(required_list_names: list) -> None:
    """Exit with a clear error if any LULC class list is empty.

    Parameters
    ----------
    required_list_names : list of config variable names to check,
        e.g. ["IMPERVIOUS_LULC_CLASSES", "PLANTABLE_LULC_CLASSES"]
    """
    _lulc_map = {
        "IMPERVIOUS_LULC_CLASSES":     IMPERVIOUS_LULC_CLASSES,
        "PLANTABLE_LULC_CLASSES":      PLANTABLE_LULC_CLASSES,
        "NOT_PLANTABLE_LULC_CLASSES":  NOT_PLANTABLE_LULC_CLASSES,
        "TREE_CANOPY_LULC_CLASSES":    TREE_CANOPY_LULC_CLASSES,
        "WATER_LULC_CLASSES":          WATER_LULC_CLASSES,
    }
    empty = [name for name in required_list_names if not _lulc_map.get(name, [])]
    if empty:
        print(
            "\nLand cover class codes are not configured.\n"
            "\nOpen backend/src/config.py and update:\n"
            + "\n".join(f"  - {n}" for n in empty)
            + "\n\nUse the Chesapeake Bay LULC documentation to fill in the correct class codes.\n"
            "Reference values are in the comments above each list in config.py.\n",
            file=sys.stderr,
        )
        sys.exit(1)
