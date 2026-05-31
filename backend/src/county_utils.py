"""
County name matching, geometry helpers, and spatial clipping utilities.

County name matching is flexible:
  - Ignores capitalization
  - Strips the word "County" from either side
  - Removes apostrophes when comparing
  - Handles spaces and underscores

Column name detection tries these candidates in order:
  COUNTY, COUNTYNAME, COUNTY_NAME, NAME, JURISDICTION
"""

import json
import re
import sys
from pathlib import Path
from typing import Optional

import geopandas as gpd

from .config import (
    COUNTY_BOUNDARIES_PATH,
    ANALYSIS_CRS,
    WEB_CRS,
    MANUAL_DOWNLOAD_INSTRUCTIONS,
)

# ---------------------------------------------------------------------------
# Name normalisation
# ---------------------------------------------------------------------------

# Column names to probe when looking for the county name field
_NAME_COLS = ["COUNTY", "COUNTYNAME", "COUNTY_NAME", "NAME", "JURISDICTION", "JURSDICTION"]


def safe_county_folder_name(name: str) -> str:
    """Return a filesystem-safe folder name from a county name.

    Examples:
        "Frederick"         → "Frederick"
        "Prince George's"   → "Prince_Georges"
        "Baltimore City"    → "Baltimore_City"
        "St. Mary's"        → "St_Marys"
    """
    return (
        name.strip()
        .replace("'", "")
        .replace(".", "")
        .replace(" ", "_")
        .replace("-", "_")
        .replace("/", "_")
    )


def _normalise_for_match(name: str) -> str:
    """Lower-case, strip spaces, remove apostrophes, strip the word 'county'."""
    n = name.lower().strip()
    n = n.replace("'", "").replace("`", "")
    # Remove trailing " county" or " co"
    n = re.sub(r"\s+county\s*$", "", n)
    n = re.sub(r"\s+co\s*$", "", n)
    # Collapse whitespace
    n = re.sub(r"\s+", " ", n).strip()
    return n


# ---------------------------------------------------------------------------
# Loading and finding counties
# ---------------------------------------------------------------------------

def load_counties() -> gpd.GeoDataFrame:
    """Load Maryland county boundaries from the cached GeoJSON.

    Exits with a clear message if the file is missing.
    """
    if not COUNTY_BOUNDARIES_PATH.exists():
        print(
            f"\nCannot load county boundaries — file not found:\n"
            f"  {COUNTY_BOUNDARIES_PATH}\n\n"
            f"Fix:\n"
            f"  {MANUAL_DOWNLOAD_INSTRUCTIONS['county_boundaries']}",
            file=sys.stderr,
        )
        sys.exit(1)
    gdf = gpd.read_file(COUNTY_BOUNDARIES_PATH)
    return gdf


def _detect_name_column(gdf: gpd.GeoDataFrame) -> str:
    """Return the county name column, or raise clearly."""
    for col in _NAME_COLS:
        if col in gdf.columns:
            return col
    raise ValueError(
        f"Cannot find a county name column in the boundaries file.\n"
        f"Tried: {_NAME_COLS}\n"
        f"Available columns: {list(gdf.columns)}\n"
        f"Open {COUNTY_BOUNDARIES_PATH} and check the attribute table, "
        f"then update _NAME_COLS in county_utils.py if needed."
    )


def find_county(counties: gpd.GeoDataFrame, county_name: str) -> gpd.GeoDataFrame:
    """Return the row(s) matching *county_name* using flexible matching.

    Matching ignores:
    - capitalisation
    - apostrophes
    - the word "County" / "Co"
    - extra whitespace

    So "Frederick", "frederick county", and "Frederick County" all match.
    "Prince Georges" matches "Prince George's County".

    Raises ValueError clearly if nothing is found.
    """
    name_col = _detect_name_column(counties)
    target = _normalise_for_match(county_name)

    mask = counties[name_col].apply(
        lambda v: _normalise_for_match(str(v)) == target
    )
    result = counties[mask]

    if result.empty:
        available = sorted(counties[name_col].dropna().unique().tolist())
        raise ValueError(
            f"County '{county_name}' not found in the boundaries file.\n"
            f"Available names (column '{name_col}'): {available}\n"
            f"Tip: omit the word 'County' — use 'Frederick' not 'Frederick County'."
        )
    return result


# ---------------------------------------------------------------------------
# Geometry helpers for ArcGIS spatial filtering
# ---------------------------------------------------------------------------

def get_county_envelope_for_arcgis(county_name: str, wkid: int = 4326) -> dict:
    """Return an ArcGIS envelope dict for the county bounding box.

    The envelope is used as a spatial filter in ArcGIS query requests:
        geometry=<json envelope>
        geometryType=esriGeometryEnvelope
        inSR=4326
        spatialRel=esriSpatialRelIntersects

    Using the envelope (bounding box) is simpler and more reliable than
    sending the full polygon geometry. After download, use
    clip_geojson_to_county() to trim results to the exact boundary.

    Returns:
        {
            "xmin": ..., "ymin": ..., "xmax": ..., "ymax": ...,
            "spatialReference": {"wkid": 4326}
        }
    """
    counties = load_counties()
    county_gdf = find_county(counties, county_name)

    # Reproject to the requested output WKID
    crs = f"EPSG:{wkid}"
    county_proj = county_gdf.to_crs(crs)
    minx, miny, maxx, maxy = county_proj.total_bounds

    return {
        "xmin": round(float(minx), 8),
        "ymin": round(float(miny), 8),
        "xmax": round(float(maxx), 8),
        "ymax": round(float(maxy), 8),
        "spatialReference": {"wkid": wkid},
    }


def geojson_geometry_to_arcgis_geometry(geometry: dict) -> dict:
    """Convert a GeoJSON geometry dict to an Esri JSON geometry dict.

    Supports: Polygon, MultiPolygon.
    For MultiPolygon, all rings are merged into a single Esri polygon.

    Returns an Esri JSON geometry suitable for use as an ArcGIS
    query `geometry` parameter with geometryType=esriGeometryPolygon.
    """
    geom_type = geometry.get("type", "")
    coords = geometry.get("coordinates", [])

    if geom_type == "Polygon":
        return {"rings": coords}

    if geom_type == "MultiPolygon":
        # Flatten all polygon rings into one list
        all_rings = []
        for polygon in coords:
            all_rings.extend(polygon)
        return {"rings": all_rings}

    raise ValueError(
        f"geojson_geometry_to_arcgis_geometry only supports Polygon and MultiPolygon, "
        f"got: {geom_type}"
    )


# ---------------------------------------------------------------------------
# Post-download clipping
# ---------------------------------------------------------------------------

def clip_geojson_to_county(
    input_path: Path,
    county_name: str,
    output_path: Path,
) -> int:
    """Clip a GeoJSON file to the exact county boundary.

    The API uses an envelope filter, so downloaded features may extend outside
    the county. This function does an exact spatial clip using GeoPandas.

    Parameters
    ----------
    input_path  : Path to the envelope-filtered GeoJSON.
    county_name : County name used to look up the boundary.
    output_path : Where to save the clipped GeoJSON.

    Returns
    -------
    Number of features after clipping.
    """
    if not input_path.exists():
        raise FileNotFoundError(f"Input GeoJSON not found: {input_path}")

    counties = load_counties()
    county_gdf = find_county(counties, county_name).to_crs(ANALYSIS_CRS)
    county_boundary = county_gdf.union_all()

    data = gpd.read_file(input_path)
    if data.empty:
        print(f"  Warning: {input_path.name} has no features — writing empty file.")
        data.to_crs(WEB_CRS).to_file(output_path, driver="GeoJSON")
        return 0

    data_proj = data.to_crs(ANALYSIS_CRS)
    clipped = data_proj[data_proj.intersects(county_boundary)].copy()

    # Do a proper geometric intersection so features outside are trimmed
    try:
        clipped.geometry = clipped.geometry.intersection(county_boundary)
        clipped = clipped[~clipped.geometry.is_empty]
    except Exception as exc:
        print(f"  Warning: precise clip failed ({exc}). Using intersection filter only.")

    result = clipped.to_crs(WEB_CRS)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result.to_file(output_path, driver="GeoJSON")

    print(f"  Clipped {len(data)} -> {len(result)} features within {county_name}")
    return len(result)
