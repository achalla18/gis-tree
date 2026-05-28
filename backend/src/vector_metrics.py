"""
Compute vector-based metrics (distances and derived scores) for grid cells.
"""

import numpy as np
import geopandas as gpd

from .config import ANALYSIS_CRS, STREAM_BUFFER_NEAR_M, ROAD_BUFFER_SIDEWALK_M


def clip_layer_to_county(
    layer: gpd.GeoDataFrame,
    county_gdf: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Clip a vector layer to the county polygon boundary."""
    layer_proj  = layer.to_crs(ANALYSIS_CRS)
    county_proj = county_gdf.to_crs(ANALYSIS_CRS)
    county_poly = county_proj.union_all()
    clipped = layer_proj[layer_proj.intersects(county_poly)].copy()
    return clipped.reset_index(drop=True)


def _nearest_distance(
    grid: gpd.GeoDataFrame,
    reference: gpd.GeoDataFrame,
) -> np.ndarray:
    """Return min distances (metres) from each grid cell centroid to reference features."""
    grid_proj = grid.to_crs(ANALYSIS_CRS)
    ref_proj  = reference.to_crs(ANALYSIS_CRS)
    ref_union = ref_proj.union_all()
    return grid_proj.geometry.centroid.distance(ref_union).to_numpy()


def add_stormwater_score(
    grid: gpd.GeoDataFrame,
    streams: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """
    Add distance_to_stream_m and stormwater_score (raw, pre-normalization).

    Raw stormwater_score = 1 / (distance_m + 1) * 1000 — higher near streams.
    Normalized to 0–100 by score_county_grid().
    """
    result = grid.copy()
    dists = _nearest_distance(grid, streams)
    result["distance_to_stream_m"] = np.round(dists, 1)
    result["stormwater_score"]     = 1.0 / (dists + 1.0) * 1000.0
    return result


def add_community_score(
    grid: gpd.GeoDataFrame,
    schools: gpd.GeoDataFrame,
    parks: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """
    Add distance_to_school_m, distance_to_park_m, and community_score (raw).

    Raw community_score = 0.6*(1/(school_dist+1)) + 0.4*(1/(park_dist+1)), scaled.
    Normalized to 0–100 by score_county_grid().
    """
    result = grid.copy()
    school_dists = _nearest_distance(grid, schools)
    park_dists   = _nearest_distance(grid, parks)
    result["distance_to_school_m"] = np.round(school_dists, 1)
    result["distance_to_park_m"]   = np.round(park_dists, 1)
    result["community_score"] = (
        0.6 * (1.0 / (school_dists + 1.0))
        + 0.4 * (1.0 / (park_dists  + 1.0))
    ) * 1000.0
    return result


def add_feasibility_score(
    grid: gpd.GeoDataFrame,
    roads: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """
    Add distance_to_road_m, is_near_sidewalk, and feasibility_score.

    is_near_sidewalk = 1 if distance_to_road_m <= ROAD_BUFFER_SIDEWALK_M (30m).
    feasibility_score = is_near_sidewalk * 100  (already 0 or 100).
    """
    result = grid.copy()
    dists = _nearest_distance(grid, roads)
    result["distance_to_road_m"] = np.round(dists, 1)
    result["is_near_sidewalk"]   = (dists <= ROAD_BUFFER_SIDEWALK_M).astype(int)
    result["feasibility_score"]  = result["is_near_sidewalk"] * 100.0
    return result
