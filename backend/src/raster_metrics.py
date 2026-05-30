"""
Extract raster-based metrics for grid cells and county polygons using rasterstats.

All inputs must be real GeoTIFF files. This module never fabricates values.
"""

import sys
import numpy as np
import geopandas as gpd
import rasterio
from pathlib import Path
from rasterstats import zonal_stats

from .config import (
    ANALYSIS_CRS,
    CANOPY_VALUES_ARE_PERCENT,
    IMPERVIOUS_LULC_CLASSES,
    PLANTABLE_LULC_CLASSES,
    NOT_PLANTABLE_LULC_CLASSES,
    TREE_CANOPY_LULC_CLASSES,
    WATER_LULC_CLASSES,
    ensure_lulc_classes_configured,
)


def validate_raster_exists(path: Path, label: str) -> None:
    """Exit with a clear error if the raster file does not exist."""
    if not path.exists():
        print(
            f"\nMissing required raster: {label}\n"
            f"  Expected: {path}\n"
            f"  See docs/datasets.md for download instructions.\n",
            file=sys.stderr,
        )
        sys.exit(1)


def percent_from_category_counts(counts: dict, class_codes: list) -> float:
    """
    Return % of pixels belonging to class_codes from a categorical zonal_stats result.

    Parameters
    ----------
    counts : dict from rasterstats with integer LULC class codes as keys
    class_codes : list of integer LULC class codes to include
    """
    # Sum all category counts (numeric keys = LULC class codes)
    total = sum(v for k, v in counts.items() if isinstance(k, (int, float)) and v is not None)
    if total == 0:
        return np.nan
    matched = sum(counts.get(cls, 0) or 0 for cls in class_codes)
    return round((matched / total) * 100.0, 2)


def add_canopy_gap_score(
    zones: gpd.GeoDataFrame,
    canopy_raster_path: Path,
) -> gpd.GeoDataFrame:
    """
    Add canopy_percent and canopy_gap_score (100 - canopy_percent) to zones.

    Uses rasterstats zonal mean. Handles both percent (0-100) and binary (0-1)
    canopy rasters based on CANOPY_VALUES_ARE_PERCENT in config.
    """
    validate_raster_exists(canopy_raster_path, "canopy raster")
    with rasterio.open(str(canopy_raster_path)) as src:
        raster_crs = src.crs
    projected = zones.to_crs(raster_crs)

    stats = zonal_stats(
        projected,
        str(canopy_raster_path),
        stats=["mean"],
        nodata=-9999,
        all_touched=True,
    )

    result = zones.copy()
    canopy_pcts = []
    for s in stats:
        mean_val = s.get("mean")
        if mean_val is None:
            canopy_pcts.append(np.nan)
        else:
            if CANOPY_VALUES_ARE_PERCENT:
                val = float(np.clip(mean_val, 0, 100))
            else:
                val = float(np.clip(mean_val * 100, 0, 100))
            canopy_pcts.append(round(val, 2))

    result["canopy_percent"] = canopy_pcts
    result["canopy_gap_score"] = [
        round(100.0 - v, 2) if not np.isnan(v) else np.nan
        for v in canopy_pcts
    ]
    return result


def add_landcover_percentages(
    zones: gpd.GeoDataFrame,
    landcover_raster_path: Path,
) -> gpd.GeoDataFrame:
    """
    Add LULC-derived percentage columns to zones using categorical zonal stats.

    Columns added:
        impervious_percent        — % pixels in IMPERVIOUS_LULC_CLASSES
        plantable_percent         — % pixels in PLANTABLE_LULC_CLASSES
        not_plantable_percent     — % pixels in NOT_PLANTABLE_LULC_CLASSES
        tree_canopy_lulc_percent  — % pixels in TREE_CANOPY_LULC_CLASSES
        water_percent             — % pixels in WATER_LULC_CLASSES
        impervious_score          — alias for impervious_percent (raw, pre-normalization)
    """
    ensure_lulc_classes_configured([
        "IMPERVIOUS_LULC_CLASSES",
        "PLANTABLE_LULC_CLASSES",
        "NOT_PLANTABLE_LULC_CLASSES",
        "TREE_CANOPY_LULC_CLASSES",
        "WATER_LULC_CLASSES",
    ])
    validate_raster_exists(landcover_raster_path, "landcover raster")
    with rasterio.open(str(landcover_raster_path)) as src:
        raster_crs = src.crs
    projected = zones.to_crs(raster_crs)

    stats = zonal_stats(
        projected,
        str(landcover_raster_path),
        stats=["count"],
        categorical=True,
        nodata=0,
        all_touched=True,
    )

    def pct(s, codes):
        return percent_from_category_counts(s, codes)

    result = zones.copy()
    result["impervious_percent"]       = [pct(s, IMPERVIOUS_LULC_CLASSES)    for s in stats]
    result["plantable_percent"]        = [pct(s, PLANTABLE_LULC_CLASSES)     for s in stats]
    result["not_plantable_percent"]    = [pct(s, NOT_PLANTABLE_LULC_CLASSES) for s in stats]
    result["tree_canopy_lulc_percent"] = [pct(s, TREE_CANOPY_LULC_CLASSES)  for s in stats]
    result["water_percent"]            = [pct(s, WATER_LULC_CLASSES)         for s in stats]
    result["impervious_score"]         = result["impervious_percent"]
    return result
