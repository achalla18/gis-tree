"""
Recommend tree species for each grid cell based on site conditions.

Rules (applied in priority order):
1. distance_to_stream_m <= 100              → River birch, Sycamore, Swamp white oak
2. impervious_percent >= 60 AND canopy_percent <= 30 → White oak, Black gum, Red maple
3. distance_to_road_m <= 30                 → Serviceberry, Eastern redbud, Black gum
4. soil_drainage contains "poorly"          → River birch, Red maple, Swamp white oak
5. soil_drainage contains "well"            → White oak, Black gum, Serviceberry
6. Otherwise                                → White oak, Red maple, Serviceberry
"""

from typing import Optional

import geopandas as gpd
import pandas as pd


_DEFAULT_TREES = "White oak, Red maple, Serviceberry"


def _recommend_row(row: pd.Series) -> str:
    # Near stream → riparian/flood-tolerant species
    if row.get("distance_to_stream_m", 9999) <= 100:
        return "River birch, Sycamore, Swamp white oak"
    # High impervious + low canopy → urban heat-tolerant species
    if row.get("impervious_percent", 0) >= 60 and row.get("canopy_percent", 100) <= 30:
        return "White oak, Black gum, Red maple"
    # Roadside / sidewalk site → ornamental street-friendly species
    if row.get("distance_to_road_m", 9999) <= 30:
        return "Serviceberry, Eastern redbud, Black gum"
    drainage = str(row.get("soil_drainage", "")).lower()
    if "poorly" in drainage:
        return "River birch, Red maple, Swamp white oak"
    if "well" in drainage:
        return "White oak, Black gum, Serviceberry"
    return _DEFAULT_TREES


def _join_soil_drainage(
    grid: gpd.GeoDataFrame,
    soils: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Spatial join to add soil drainage class to each grid cell centroid."""
    from .config import ANALYSIS_CRS

    drainage_col = None
    for col in ["DRAINCLASS", "DRCLASSDCD", "drclassdcd", "DRAINAGE", "drainage", "drainagecl", "hydgrp"]:
        if col in soils.columns:
            drainage_col = col
            break

    if drainage_col is None:
        print(
            f"  Warning: no drainage column found in soils "
            f"(checked columns: {list(soils.columns)[:8]}). Skipping soil join."
        )
        result = grid.copy()
        result["soil_drainage"] = ""
        return result

    grid_proj  = grid.to_crs(ANALYSIS_CRS)
    soils_proj = soils[[drainage_col, "geometry"]].to_crs(ANALYSIS_CRS)

    centroids = grid_proj.copy()
    centroids["geometry"] = centroids.geometry.centroid

    joined = gpd.sjoin(centroids[["geometry"]], soils_proj, how="left", predicate="within")

    result = grid.copy()
    if drainage_col in joined.columns:
        result["soil_drainage"] = joined[drainage_col].fillna("").values
    else:
        result["soil_drainage"] = ""

    print(f"  Joined soil drainage from column '{drainage_col}'")
    return result


def add_tree_recommendations(
    grid: gpd.GeoDataFrame,
    soils: Optional[gpd.GeoDataFrame] = None,
) -> gpd.GeoDataFrame:
    """
    Add recommended_trees column to grid based on site conditions.

    If soils is provided and soil_drainage column is not already present,
    a spatial join is performed to assign drainage class to each grid cell.

    Required columns: distance_to_stream_m, impervious_score, canopy_gap_score,
                      is_near_sidewalk
    Optional columns: soil_drainage (added automatically if soils is provided)
    """
    result = grid.copy()

    if soils is not None and "soil_drainage" not in result.columns:
        result = _join_soil_drainage(result, soils)

    if "soil_drainage" not in result.columns:
        result["soil_drainage"] = ""

    result["recommended_trees"] = result.apply(_recommend_row, axis=1)
    return result
