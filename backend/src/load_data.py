"""
Load cached GIS datasets from data/raw/ into GeoPandas GeoDataFrames.

For county-specific pipelines, loaders accept an optional county_name
parameter. When provided, they look for county-specific cached data first:

    data/raw/counties/{CountyFolder}/{layer}.geojson

and fall back to statewide:

    data/raw/{layer}/{layer}.geojson

If a REQUIRED layer is missing from both locations, the process exits clearly.
If an OPTIONAL layer is missing, a warning is printed and None is returned.
"""

import sys
from pathlib import Path
from typing import Optional

import geopandas as gpd
import rasterio

from .config import (
    ANALYSIS_CRS,
    WEB_CRS,
    REQUIRED_FOR_SCORING,
    CANOPY_RASTER_PATH,
    LANDCOVER_RASTER_PATH,
    get_county_raw_path,
    get_county_canopy_path,
    get_county_landcover_path,
)
from .utils import check_required_files


def _load_vector(
    statewide_path: Path,
    layer_key: str,
    county_name: Optional[str] = None,
    required: bool = True,
) -> Optional[gpd.GeoDataFrame]:
    """
    Load a vector layer, preferring county-specific data if available.

    Resolution order:
    1. data/raw/counties/{CountyFolder}/{layer}.geojson  (if county_name given)
    2. data/raw/{layer}/{layer}.geojson                  (statewide fallback)
    3. Fail clearly (required=True) or return None (required=False)
    """
    if county_name:
        county_path = get_county_raw_path(county_name, layer_key)
        if county_path.exists():
            gdf = gpd.read_file(county_path).to_crs(ANALYSIS_CRS)
            print(f"  Loaded {len(gdf):,} {layer_key} features from county cache ({county_path.name})")
            return gdf
        if statewide_path.exists():
            print(
                f"  County-specific {layer_key} not found at {county_path.name}\n"
                f"  Falling back to statewide {statewide_path.name} "
                f"(will be clipped to {county_name} during processing)."
            )
        else:
            hint = f"  Fix: python backend/download_data.py --county \"{county_name}\" --county-layers"
            if required:
                print(
                    f"\nMissing {layer_key} for county '{county_name}'.\n"
                    f"  Tried county cache : {county_path}\n"
                    f"  Tried statewide    : {statewide_path}\n"
                    f"{hint}",
                    file=sys.stderr,
                )
                sys.exit(1)
            else:
                print(f"  Warning: {layer_key} not found (county or statewide). Skipping.")
                return None

    if statewide_path.exists():
        gdf = gpd.read_file(statewide_path).to_crs(ANALYSIS_CRS)
        print(f"  Loaded {len(gdf):,} {layer_key} features from {statewide_path.name}")
        return gdf

    if required:
        check_required_files({layer_key: statewide_path}, context=f"load_{layer_key}")
    print(f"  Warning: optional layer '{layer_key}' not found at {statewide_path}. Skipping.")
    return None


def load_county_boundaries() -> gpd.GeoDataFrame:
    """Load all Maryland county boundaries."""
    path = REQUIRED_FOR_SCORING["county_boundaries"]
    check_required_files({"county_boundaries": path}, context="load_county_boundaries")
    gdf = gpd.read_file(path).to_crs(ANALYSIS_CRS)
    print(f"  Loaded {len(gdf)} county boundaries from {path.name}")
    return gdf


def load_required_county_boundary(
    county_name: str,
    counties: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Find and return a single county polygon from the loaded boundaries GeoDataFrame."""
    from .county_utils import find_county
    return find_county(counties, county_name)


def load_streams(county_name: Optional[str] = None) -> gpd.GeoDataFrame:
    return _load_vector(
        REQUIRED_FOR_SCORING["streams"], "streams",
        county_name=county_name, required=True,
    )


def load_roads(county_name: Optional[str] = None) -> gpd.GeoDataFrame:
    return _load_vector(
        REQUIRED_FOR_SCORING["roads"], "roads",
        county_name=county_name, required=True,
    )


def load_schools(county_name: Optional[str] = None) -> gpd.GeoDataFrame:
    return _load_vector(
        REQUIRED_FOR_SCORING["schools"], "schools",
        county_name=county_name, required=True,
    )


def load_parks(county_name: Optional[str] = None) -> gpd.GeoDataFrame:
    return _load_vector(
        REQUIRED_FOR_SCORING["parks"], "parks",
        county_name=county_name, required=True,
    )


def load_parcels(county_name: Optional[str] = None) -> Optional[gpd.GeoDataFrame]:
    """Load parcel boundaries. Optional — returns None if missing."""
    from .config import OPTIONAL_DATASETS
    result = _load_vector(OPTIONAL_DATASETS["parcels"], "parcels",
                          county_name=county_name, required=False)
    if result is None:
        print("  Parcels missing; feasibility score will not use parcel ownership.")
    return result


def load_soils(county_name: Optional[str] = None) -> Optional[gpd.GeoDataFrame]:
    """Load SSURGO soils. Optional — returns None if missing."""
    from .config import OPTIONAL_DATASETS
    result = _load_vector(OPTIONAL_DATASETS["soils"], "soils",
                          county_name=county_name, required=False)
    if result is None:
        print("  Soils missing; tree recommendations will not use soil drainage.")
    return result


def load_layer_for_county(
    layer_key: str,
    county_name: str,
) -> gpd.GeoDataFrame:
    """Load a required vector layer, preferring county-specific cache."""
    statewide_path = REQUIRED_FOR_SCORING.get(layer_key)
    if statewide_path is None:
        raise ValueError(
            f"Unknown layer key '{layer_key}'. "
            f"Valid keys: {list(REQUIRED_FOR_SCORING.keys())}"
        )
    return _load_vector(statewide_path, layer_key, county_name=county_name, required=True)


def load_and_clip_required_layer(
    layer_key: str,
    county_name: str,
    county_gdf: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Load a required vector layer and clip it precisely to the county boundary."""
    from .vector_metrics import clip_layer_to_county
    layer = load_layer_for_county(layer_key, county_name)
    return clip_layer_to_county(layer, county_gdf)


def resolve_canopy_raster_path(county_name: Optional[str] = None) -> Path:
    """Return the best available canopy raster path for a county.

    Resolution order:
    1. data/raw/counties/{CountyFolder}/canopy.tif    (county-specific)
    2. data/raw/canopy/maryland_canopy.tif            (statewide fallback)

    Exits with a clear error if neither exists.
    """
    if county_name:
        county_path = get_county_canopy_path(county_name)
        if county_path.exists():
            print(f"  Canopy raster: county-specific ({county_path.name})")
            return county_path
        if CANOPY_RASTER_PATH.exists():
            print(
                f"  Canopy raster: statewide fallback ({CANOPY_RASTER_PATH.name})\n"
                f"    Tip: python backend/download_data.py "
                f"--county \"{county_name}\" --canopy-raster --pixel-size 30"
            )
            return CANOPY_RASTER_PATH
        print(
            f"\nNo canopy raster found for '{county_name}'.\n"
            f"  Tried county  : {county_path}\n"
            f"  Tried statewide: {CANOPY_RASTER_PATH}\n"
            "\nTo get a canopy raster, choose one of:\n"
            f"  A) python backend/download_data.py --county \"{county_name}\" --canopy-raster --pixel-size 30\n"
            f"  B) python backend/preprocess_rasters.py --county \"{county_name}\" --clip-canopy\n"
            "  C) Manually place a GeoTIFF at the statewide path above.",
            file=sys.stderr,
        )
        sys.exit(1)

    check_required_files({"canopy_raster": CANOPY_RASTER_PATH}, context="resolve_canopy_raster")
    return CANOPY_RASTER_PATH


def resolve_landcover_raster_path(county_name: Optional[str] = None) -> Path:
    """Return the best available landcover raster path for a county.

    Resolution order:
    1. data/raw/counties/{CountyFolder}/landcover.tif   (county-specific)
    2. data/raw/landcover/chesapeake_lulc.tif           (statewide fallback)

    Exits with a clear error if neither exists.
    """
    if county_name:
        county_path = get_county_landcover_path(county_name)
        if county_path.exists():
            print(f"  Landcover raster: county-specific ({county_path.name})")
            return county_path
        if LANDCOVER_RASTER_PATH.exists():
            print(
                f"  Landcover raster: statewide fallback ({LANDCOVER_RASTER_PATH.name})\n"
                f"    Tip: python backend/preprocess_rasters.py "
                f"--county \"{county_name}\" --clip-landcover"
            )
            return LANDCOVER_RASTER_PATH
        print(
            f"\nNo landcover raster found for '{county_name}'.\n"
            f"  Tried county  : {county_path}\n"
            f"  Tried statewide: {LANDCOVER_RASTER_PATH}\n"
            "\nTo get a landcover raster, choose one of:\n"
            f"  A) python backend/preprocess_rasters.py --county \"{county_name}\" --clip-landcover\n"
            "  B) Manually download the Chesapeake Bay LULC raster and place it at\n"
            f"     {LANDCOVER_RASTER_PATH}\n"
            "  See docs/datasets.md for download instructions.",
            file=sys.stderr,
        )
        sys.exit(1)

    check_required_files({"landcover_raster": LANDCOVER_RASTER_PATH}, context="resolve_landcover_raster")
    return LANDCOVER_RASTER_PATH


def open_canopy_raster() -> rasterio.DatasetReader:
    """Open the statewide canopy raster and return a rasterio DatasetReader."""
    path = REQUIRED_FOR_SCORING["canopy_raster"]
    check_required_files({"canopy_raster": path}, context="open_canopy_raster")
    return rasterio.open(path)


def open_landcover_raster() -> rasterio.DatasetReader:
    """Open the statewide landcover raster and return a rasterio DatasetReader."""
    path = REQUIRED_FOR_SCORING["landcover_raster"]
    check_required_files({"landcover_raster": path}, context="open_landcover_raster")
    return rasterio.open(path)
