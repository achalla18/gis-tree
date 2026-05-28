"""
County-level grid scoring: compute Tree Priority Score for each grid cell.

Formula
-------
Tree Priority Score =
  0.30 × Canopy Gap Score
  0.25 × Impervious Surface Score
  0.15 × Heat Score  (0.6 × impervious + 0.4 × canopy_gap)
  0.15 × Stormwater Score
  0.10 × Community Score
  0.05 × Feasibility Score

All component scores are min-max normalized within the county → 0–100.
"""

from pathlib import Path
from typing import Optional

import geopandas as gpd
import pandas as pd

from .config import COUNTY_GRID_WEIGHTS, HEAT_PROXY_WEIGHTS
from .raster_metrics import add_canopy_gap_score, add_landcover_percentages
from .vector_metrics import add_stormwater_score, add_community_score, add_feasibility_score


def _normalize_0_100(series: pd.Series) -> pd.Series:
    """Min-max normalize to 0–100, ignoring NaN."""
    mn, mx = series.min(), series.max()
    if mx == mn:
        return pd.Series(50.0, index=series.index)
    return ((series - mn) / (mx - mn)) * 100


def _priority_label(score: float) -> str:
    if score >= 80:
        return "Highest priority"
    if score >= 60:
        return "High priority"
    if score >= 40:
        return "Moderate priority"
    if score >= 20:
        return "Lower priority"
    return "Lowest priority"


def assign_main_benefit(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Add main_benefit column: the component contributing most to tree_priority_score.
    """
    result = grid.copy()
    score_cols = {
        "Canopy gap":        ("canopy_gap_score", COUNTY_GRID_WEIGHTS["canopy_gap"]),
        "Impervious surface": ("impervious_score", COUNTY_GRID_WEIGHTS["impervious"]),
        "Heat reduction":    ("heat_score",        COUNTY_GRID_WEIGHTS["heat_score"]),
        "Stormwater":        ("stormwater_score",  COUNTY_GRID_WEIGHTS["stormwater"]),
        "Community benefit": ("community_score",   COUNTY_GRID_WEIGHTS["community"]),
        "Feasibility":       ("feasibility_score", COUNTY_GRID_WEIGHTS["feasibility"]),
    }

    def _get_main(row):
        best_label = "Canopy gap"
        best_val = -1.0
        for label, (col, w) in score_cols.items():
            val = row.get(col, 0.0)
            if pd.isna(val):
                val = 0.0
            weighted = float(val) * w
            if weighted > best_val:
                best_val = weighted
                best_label = label
        return best_label

    result["main_benefit"] = result.apply(_get_main, axis=1)
    return result


def score_county_grid(
    grid: gpd.GeoDataFrame,
    canopy_path: Path,
    landcover_path: Path,
    streams: gpd.GeoDataFrame,
    roads: gpd.GeoDataFrame,
    schools: gpd.GeoDataFrame,
    parks: gpd.GeoDataFrame,
    parcels: Optional[gpd.GeoDataFrame] = None,
    soils: Optional[gpd.GeoDataFrame] = None,
) -> gpd.GeoDataFrame:
    """
    Full county grid scoring pipeline.

    Steps:
      1. Canopy raster metrics  → canopy_percent, canopy_gap_score (raw)
      2. Landcover raster metrics → impervious_percent, …
      3. Stream distance + stormwater_score (raw)
      4. School/park distances + community_score (raw)
      5. Road distance + is_near_sidewalk + feasibility_score
      6. Normalize all component scores within county → 0–100
      7. Compute tree_priority_score, priority_rank, priority_label
      8. Assign main_benefit

    Parameters
    ----------
    grid : GeoDataFrame in ANALYSIS_CRS, from create_county_grid()
    canopy_path / landcover_path : Paths to required GeoTIFF rasters
    streams / roads / schools / parks : required vector layers
    parcels / soils : optional (currently reserved for future use)

    Returns
    -------
    Input grid with all metric and score columns added.
    """
    print("    Canopy raster metrics …")
    result = add_canopy_gap_score(grid, canopy_path)

    print("    Landcover raster metrics …")
    result = add_landcover_percentages(result, landcover_path)

    print("    Stream distances / stormwater score …")
    result = add_stormwater_score(result, streams)

    print("    School and park distances / community score …")
    result = add_community_score(result, schools, parks)

    print("    Road distances / feasibility score …")
    result = add_feasibility_score(result, roads)

    print("    Normalizing and scoring …")
    result["canopy_gap_score"] = _normalize_0_100(result["canopy_gap_score"])
    result["impervious_score"] = _normalize_0_100(result["impervious_percent"])
    result["heat_score"] = (
        HEAT_PROXY_WEIGHTS["impervious"] * result["impervious_score"]
        + HEAT_PROXY_WEIGHTS["canopy_gap"] * result["canopy_gap_score"]
    )
    result["stormwater_score"] = _normalize_0_100(result["stormwater_score"])
    result["community_score"]  = _normalize_0_100(result["community_score"])
    # feasibility_score is already 0 or 100 (binary sidewalk flag × 100)

    w = COUNTY_GRID_WEIGHTS
    result["tree_priority_score"] = (
        w["canopy_gap"]  * result["canopy_gap_score"]
        + w["impervious"]  * result["impervious_score"]
        + w["heat_score"]  * result["heat_score"]
        + w["stormwater"]  * result["stormwater_score"]
        + w["community"]   * result["community_score"]
        + w["feasibility"] * result["feasibility_score"]
    ).round(2)

    result["priority_rank"] = (
        result["tree_priority_score"].rank(ascending=False, method="min").astype(int)
    )
    result["priority_label"] = result["tree_priority_score"].apply(_priority_label)
    result = assign_main_benefit(result)

    return result
