"""
Compute vector-based proximity scores for grid cells using spatial indexing.

All distance-based scores use ecologically motivated step functions instead of
continuous 1/distance formulas. Step functions give stable, interpretable thresholds
and avoid the extreme right-skew that makes 1/(d+1) scores near-zero for most cells
after min-max normalization.
"""

import numpy as np
import geopandas as gpd

from .config import ANALYSIS_CRS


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
    """Return min distances (metres) from each grid cell centroid to reference features.

    Uses sjoin_nearest with a spatial index — much faster than union_all() for
    large reference layers. Falls back to a large sentinel (99 999 m) if empty.
    """
    grid_proj = grid.to_crs(ANALYSIS_CRS)
    ref_proj  = reference.to_crs(ANALYSIS_CRS).copy()
    ref_proj.geometry = ref_proj.geometry.make_valid()
    ref_proj = ref_proj[~ref_proj.geometry.is_empty].reset_index(drop=True)

    if len(ref_proj) == 0:
        return np.full(len(grid_proj), 99_999.0)

    centroids = gpd.GeoDataFrame(
        index=grid_proj.index,
        geometry=grid_proj.geometry.centroid,
        crs=grid_proj.crs,
    )

    joined = gpd.sjoin_nearest(
        centroids,
        ref_proj[["geometry"]],
        how="left",
        distance_col="_dist",
    )
    dists = joined["_dist"].groupby(level=0).min()
    return dists.to_numpy()


# ── Step-function helpers ─────────────────────────────────────────────────────
# All return arrays of scores in the range 10–100.
# Thresholds are based on walkability distances, riparian science, and urban
# heat-island research cited in the project methodology.

def _stream_buffer_score(dists: np.ndarray) -> np.ndarray:
    """
    Stormwater/riparian benefit by stream proximity.
    ≤30 m  : maximum runoff interception and water-quality benefit (riparian buffer)
    ≤100 m : significant benefit
    ≤250 m : moderate benefit
    ≤500 m : low but measurable benefit
    >500 m : minimal benefit
    """
    scores = np.full(len(dists), 10.0)
    scores[dists <= 500] = 25.0
    scores[dists <= 250] = 60.0
    scores[dists <= 100] = 85.0
    scores[dists <= 30]  = 100.0
    return scores


def _road_adjacency_score(dists: np.ndarray) -> np.ndarray:
    """
    Urban-heat contribution from road/pavement proximity.
    Pavement within 30 m directly elevates local surface temperature; beyond
    150 m the radiative heat contribution is minimal.
    """
    scores = np.full(len(dists), 10.0)
    scores[dists <= 150] = 40.0
    scores[dists <= 75]  = 70.0
    scores[dists <= 30]  = 100.0
    return scores


def _access_score(dists: np.ndarray) -> np.ndarray:
    """
    Pedestrian and maintenance accessibility by road proximity.
    Used both for community visibility (people experience the tree) and
    practical access for planting crews.
    """
    scores = np.full(len(dists), 10.0)
    scores[dists <= 250] = 40.0
    scores[dists <= 100] = 70.0
    scores[dists <= 50]  = 100.0
    return scores


def _school_score(dists: np.ndarray) -> np.ndarray:
    """
    School proximity for community benefit.
    ≤250 m : on or directly adjacent to school grounds
    ≤500 m : within easy walking distance (6 min)
    ≤1000 m: within walking distance (12 min / typical walk-zone)
    >1000 m: low direct benefit to school population
    """
    scores = np.full(len(dists), 10.0)
    scores[dists <= 1000] = 40.0
    scores[dists <= 500]  = 70.0
    scores[dists <= 250]  = 100.0
    return scores


def _park_score(dists: np.ndarray) -> np.ndarray:
    """
    Park/protected-land proximity for community benefit.
    ≤100 m : adjacent to park — high recreational tree-canopy benefit
    ≤250 m : short walk (3 min)
    ≤500 m : walkable distance (6 min)
    >500 m : low direct park-recreation benefit
    """
    scores = np.full(len(dists), 10.0)
    scores[dists <= 500]  = 50.0
    scores[dists <= 250]  = 80.0
    scores[dists <= 100]  = 100.0
    return scores


# ── Public API ────────────────────────────────────────────────────────────────

def add_stream_data(
    grid: gpd.GeoDataFrame,
    streams: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Add distance_to_stream_m and stream_buffer_score (step function)."""
    result = grid.copy()
    dists = _nearest_distance(grid, streams)
    result["distance_to_stream_m"] = np.round(dists, 1)
    result["stream_buffer_score"]  = _stream_buffer_score(dists)
    return result


def add_community_data(
    grid: gpd.GeoDataFrame,
    schools: gpd.GeoDataFrame,
    parks: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Add school/park distances and step-function proximity scores."""
    result = grid.copy()
    school_dists = _nearest_distance(grid, schools)
    park_dists   = _nearest_distance(grid, parks)
    result["distance_to_school_m"] = np.round(school_dists, 1)
    result["distance_to_park_m"]   = np.round(park_dists, 1)
    result["school_score"]         = _school_score(school_dists)
    result["park_score"]           = _park_score(park_dists)
    return result


def add_road_data(
    grid: gpd.GeoDataFrame,
    roads: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """Add distance_to_road_m, road_adjacency_score (heat proxy), and access_score."""
    result = grid.copy()
    dists = _nearest_distance(grid, roads)
    result["distance_to_road_m"]   = np.round(dists, 1)
    result["road_adjacency_score"] = _road_adjacency_score(dists)
    result["access_score"]         = _access_score(dists)
    return result
