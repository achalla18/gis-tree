"""
Statewide scoring: compute Tree Need Scores for all Maryland counties.

Formula
-------
Tree Need Score =
  0.35 × Canopy Gap Score        (normalized 100 - canopy_percent)
  0.30 × Impervious Surface Score (normalized impervious_percent)
  0.20 × Heat Proxy Score         (0.6 × impervious + 0.4 × canopy_gap)
  0.15 × Stream Buffer Need Score (normalized unbuffered stream fraction)

All component scores are min-max normalized across all 24 counties → 0–100.
"""

from pathlib import Path

import geopandas as gpd
import pandas as pd

from .config import STATEWIDE_WEIGHTS, HEAT_PROXY_WEIGHTS, ANALYSIS_CRS
from .raster_metrics import add_canopy_gap_score, add_landcover_percentages


def _normalize_0_100(series: pd.Series) -> pd.Series:
    """Min-max normalize to 0–100, ignoring NaN."""
    mn, mx = series.min(), series.max()
    if mx == mn:
        return pd.Series(50.0, index=series.index)
    return ((series - mn) / (mx - mn)) * 100


def _priority_label(score: float) -> str:
    if score >= 80:
        return "Highest need"
    if score >= 60:
        return "High need"
    if score >= 40:
        return "Moderate need"
    if score >= 20:
        return "Lower need"
    return "Lowest need"


def _compute_stream_buffer_need(
    counties: gpd.GeoDataFrame,
    streams: gpd.GeoDataFrame,
    buffer_m: float = 30.0,
) -> list:
    """
    Fraction of each county's area NOT covered by a stream buffer.
    Higher value = more unbuffered stream bank = more riparian planting need.
    """
    counties_proj = counties.to_crs(ANALYSIS_CRS)
    streams_proj  = streams.to_crs(ANALYSIS_CRS)
    stream_buffer = streams_proj.buffer(buffer_m).union_all()

    needs = []
    for _, row in counties_proj.iterrows():
        county_area = row.geometry.area
        if county_area == 0:
            needs.append(0.0)
            continue
        covered = row.geometry.intersection(stream_buffer).area
        uncovered_frac = 1.0 - (covered / county_area)
        needs.append(round(uncovered_frac * 100.0, 2))

    return needs


def score_statewide_counties(
    counties: gpd.GeoDataFrame,
    canopy_path: Path,
    landcover_path: Path,
    streams: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """
    Full statewide scoring pipeline.

    Steps:
      1. Canopy raster metrics  → canopy_percent, canopy_gap_score (raw)
      2. Landcover raster metrics → impervious_percent, …
      3. Stream buffer need  → stream_buffer_need_pct
      4. Normalize all component scores → 0–100 across all counties
      5. Compute tree_need_score, priority_rank, priority_label

    Parameters
    ----------
    counties : GeoDataFrame of county boundaries (all 24 MD counties)
    canopy_path : Path to Maryland canopy cover GeoTIFF
    landcover_path : Path to Chesapeake Bay LULC GeoTIFF
    streams : GeoDataFrame of Maryland stream centerlines

    Returns
    -------
    Input GeoDataFrame with score columns added.
    """
    print("  Canopy raster metrics …")
    result = add_canopy_gap_score(counties, canopy_path)

    print("  Landcover raster metrics …")
    result = add_landcover_percentages(result, landcover_path)

    print("  Stream buffer need …")
    result["stream_buffer_need_pct"] = _compute_stream_buffer_need(result, streams)

    print("  Normalizing and scoring …")
    result["canopy_gap_score"]    = _normalize_0_100(result["canopy_gap_score"])
    result["impervious_score"]    = _normalize_0_100(result["impervious_percent"])
    result["heat_proxy_score"] = (
        HEAT_PROXY_WEIGHTS["impervious"] * result["impervious_score"]
        + HEAT_PROXY_WEIGHTS["canopy_gap"] * result["canopy_gap_score"]
    )
    result["stream_buffer_score"] = _normalize_0_100(result["stream_buffer_need_pct"])

    w = STATEWIDE_WEIGHTS
    result["tree_need_score"] = (
        w["canopy_gap"]         * result["canopy_gap_score"]
        + w["impervious_surface"] * result["impervious_score"]
        + w["heat_proxy"]         * result["heat_proxy_score"]
        + w["stream_buffer_need"] * result["stream_buffer_score"]
    ).round(2)

    result["priority_rank"] = (
        result["tree_need_score"].rank(ascending=False, method="min").astype(int)
    )
    result["priority_label"] = result["tree_need_score"].apply(_priority_label)

    return result
