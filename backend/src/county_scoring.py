"""
County-level grid scoring — two-stage model.

Stage 1 — Plantability Gate
    Filter cells where trees cannot realistically grow: mostly water, already
    mostly impervious, already dense forest, or no plantable land.

Stage 2 — Priority Score
    Rank remaining cells by six components that reflect need, benefit,
    feasibility, and long-term success.

Formula
-------
tree_priority_score =
    plantability_gate
  × stewardship_gate                   ← multiplier, not additive
  × (
      0.27 × canopy_opportunity_score
    + 0.22 × heat_mitigation_score
    + 0.18 × stormwater_benefit_score
    + 0.13 × community_benefit_score
    + 0.12 × feasibility_score
    + 0.08 × long_term_success_score
    )

Research basis
--------------
• Locke et al. (2010) USDA/NRS — separates need from suitability; uses
  possible UTC, plantable area, and feasibility constraints.
• i-Tree Landscape — tree stocking need = 1 - (tree_cover / (tree_cover + plantable))
• USDA Forest Service UTC assessment (2021) — recommends combining canopy,
  impervious, socioeconomic, and heat-island data.
• Nyelele & King (2022) — comparison of i-Tree vs. spatial decision-support
  tools; weighted index with multiple ecosystem-service scores.
• Philadelphia stewardship study — community capacity and public land access
  matter as much as environmental need.
• USFS spatial decision-support (Baltimore) — heat, stormwater, and pollution-
  removal tradeoffs require multi-factor spatial scoring.
"""

from pathlib import Path
from typing import Optional

import numpy as np
import geopandas as gpd
import pandas as pd

from .config import COUNTY_GRID_WEIGHTS
from .raster_metrics import add_canopy_gap_score, add_landcover_percentages
from .vector_metrics import add_stream_data, add_community_data, add_road_data, add_soil_data


# ── Stage 1: Plantability Gate ────────────────────────────────────────────────

def _plantability_gate(result: gpd.GeoDataFrame) -> pd.Series:
    """
    Return 1 (plantable) or 0 (not plantable) for each cell.

    Excludes cells that are:
    • ≥20 % water            — no room for trees in water bodies
    • ≥70 % impervious       — dominated by buildings/roads; planting not feasible
    • ≥75 % canopy           — already well-treed; additional planting not needed
    • < 10 % plantable land  — insufficient ground for a new tree (only when
                               LULC coverage exists for the cell)

    Follows the "Possible UTC" concept from Locke et al. (2010), which excludes
    roads, buildings, and water from planting candidates.
    """
    gate = pd.Series(1, index=result.index)

    gate[result["water_percent"].fillna(0) >= 20] = 0
    gate[result["impervious_percent"].fillna(0) >= 70] = 0
    gate[result["canopy_percent"].fillna(0) >= 75] = 0

    # Only apply the plantable-land floor when LULC coverage exists for the cell.
    # Cells with no LULC data (raster doesn't cover the area) pass by default.
    has_lulc = result["impervious_percent"].notna()
    gate[has_lulc & (result["plantable_percent"].fillna(0) < 10)] = 0

    return gate


# ── Stewardship readiness ─────────────────────────────────────────────────────

def _stewardship_readiness_score(result: gpd.GeoDataFrame) -> pd.Series:
    """
    Proxy for community stewardship capacity and public-land access.

    Research (Philadelphia study) shows that even environmentally suitable sites
    fail if there is no realistic steward. Schools, parks, and public land near
    access corridors indicate higher planting success.

    Score tiers (no parcel data available → proximity-based proxy):
    100 = likely on school/park grounds (centroid ≤50 m from institution)
     80 = within 250 m of a school or park
     65 = accessible road corridor (road ≤100 m) + meaningful plantable land
     45 = private/unknown ownership (default)
    """
    score = pd.Series(45.0, index=result.index)

    road_dists   = result["distance_to_road_m"].fillna(99_999)
    school_dists = result["distance_to_school_m"].fillna(99_999)
    park_dists   = result["distance_to_park_m"].fillna(99_999)
    plantable    = result["plantable_percent"].fillna(0)

    near_road_plantable = (road_dists <= 100) & (plantable >= 10)
    score[near_road_plantable] = 65.0

    near_institution = (school_dists <= 250) | (park_dists <= 250)
    score[near_institution] = 80.0

    # Within 50 m is likely on the institution's own grounds
    on_public = (school_dists <= 50) | (park_dists <= 50)
    score[on_public] = 100.0

    return score


# ── Priority labels ───────────────────────────────────────────────────────────

def _priority_label(score) -> str:
    import math
    if score is None or (isinstance(score, float) and math.isnan(score)):
        return "Not plantable"
    if score == 0:
        return "Not plantable"
    if score >= 85:
        return "Very High Priority"
    if score >= 70:
        return "High Priority"
    if score >= 55:
        return "Medium Priority"
    if score >= 40:
        return "Low Priority"
    return "Not Recommended"


# ── Main benefit ──────────────────────────────────────────────────────────────

def assign_main_benefit(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Add main_benefit column: the component where this cell ranks highest
    within the county (percentile-based).

    Percentile rank is used so that a cell extremely close to a stream
    correctly shows "Stormwater benefit" rather than always defaulting to
    the highest-weighted component (canopy opportunity).
    """
    result = grid.copy()

    benefit_cols = {
        "Canopy opportunity":  "canopy_opportunity_score",
        "Heat mitigation":     "heat_mitigation_score",
        "Stormwater benefit":  "stormwater_benefit_score",
        "Community benefit":   "community_benefit_score",
        "Feasibility":         "feasibility_score",
        "Long-term success":   "long_term_success_score",
    }

    pct_df = pd.DataFrame(index=result.index)
    for label, col in benefit_cols.items():
        if col in result.columns:
            pct_df[label] = result[col].rank(pct=True, na_option="bottom")
        else:
            pct_df[label] = 0.0

    result["main_benefit"] = pct_df.idxmax(axis=1)
    return result


# ── Main scoring function ─────────────────────────────────────────────────────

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
    Full county grid scoring pipeline (two-stage model).

    Stage 1: Plantability gate — cells that cannot support trees are zeroed out.
    Stage 2: Six-component weighted score, multiplied by a stewardship gate that
             reflects community capacity and public-land access.

    All component scores are in the 0–100 range and are NOT normalized within
    the county, so scores are directly comparable across counties.

    Parameters
    ----------
    grid           : GeoDataFrame from create_county_grid(), in ANALYSIS_CRS
    canopy_path    : path to county canopy GeoTIFF (percent cover, 0–100)
    landcover_path : path to Chesapeake Conservancy LULC GeoTIFF
    streams / roads / schools / parks : required vector layers
    parcels / soils : optional (parcels not yet used; soils use SSURGO if present)
    """
    print("    Canopy raster metrics …")
    result = add_canopy_gap_score(grid, canopy_path)

    print("    Landcover raster metrics …")
    result = add_landcover_percentages(result, landcover_path)

    print("    Stream proximity scores …")
    result = add_stream_data(result, streams)

    print("    Community proximity scores …")
    result = add_community_data(result, schools, parks)

    print("    Road proximity scores …")
    result = add_road_data(result, roads)

    if soils is not None:
        print("    Soil suitability scores …")
        result = add_soil_data(result, soils)
    else:
        result["soil_suitability_score"] = 50.0

    # ── Stage 1: Plantability gate ────────────────────────────────────────────
    print("    Stage 1: plantability gate …")
    result["plantability_gate"] = _plantability_gate(result)
    n_pass = (result["plantability_gate"] == 1).sum()
    pct    = n_pass / len(result) * 100
    print(f"    {n_pass:,} / {len(result):,} cells pass plantability gate ({pct:.0f}%)")

    # ── Stage 2: Component scores ─────────────────────────────────────────────
    print("    Stage 2: component scores …")

    # Shared building blocks
    canopy_gap   = (100 - result["canopy_percent"].fillna(50)).clip(0, 100)
    impervious   = result["impervious_percent"].fillna(0)
    plantable    = result["plantable_percent"].fillna(0)
    not_plantable = result["not_plantable_percent"].fillna(0)
    tree_can_lulc = result["tree_canopy_lulc_percent"].fillna(0)

    # Stewardship readiness (used in feasibility, long-term success, and gate)
    result["stewardship_readiness_score"] = _stewardship_readiness_score(result)

    # Constraint avoidance: higher = fewer physical obstacles
    constraint_avoidance = (100 - not_plantable).clip(0, 100)

    # 1. Canopy Opportunity Score (i-Tree stocking need + canopy gap)
    #    Tree stocking need: how much of "possible canopy space" is unfilled?
    can_denom = tree_can_lulc + plantable
    stocking_need = pd.Series(50.0, index=result.index)  # default when no LULC
    has_denom = can_denom > 0
    stocking_need[has_denom] = (
        100.0 * (1.0 - tree_can_lulc[has_denom] / can_denom[has_denom])
    ).clip(0, 100)

    result["canopy_opportunity_score"] = (
        0.60 * canopy_gap + 0.40 * stocking_need
    ).clip(0, 100).round(2)

    # 2. Heat Mitigation Score
    #    High impervious + low canopy + road adjacency = most heat benefit from trees
    result["heat_mitigation_score"] = (
        0.55 * impervious
        + 0.35 * canopy_gap
        + 0.10 * result["road_adjacency_score"]
    ).clip(0, 100).round(2)

    # 3. Stormwater Benefit Score
    #    Trees near impervious surfaces and streams intercept the most runoff
    result["stormwater_benefit_score"] = (
        0.45 * impervious
        + 0.35 * result["stream_buffer_score"]
        + 0.20 * plantable
    ).clip(0, 100).round(2)

    # 4. Community Benefit Score
    #    Schools, parks, and accessible corridors maximize community impact
    result["community_benefit_score"] = (
        0.45 * result["school_score"]
        + 0.35 * result["park_score"]
        + 0.20 * result["access_score"]
    ).clip(0, 100).round(2)

    soil_suitability = result["soil_suitability_score"].fillna(50.0)

    # 5. Feasibility Score
    #    Can a tree club realistically plant here?
    result["feasibility_score"] = (
        0.35 * result["stewardship_readiness_score"]   # ownership/public-access proxy
        + 0.30 * plantable                              # room for a tree
        + 0.20 * soil_suitability                       # soil drainage/quality (SSURGO or 50)
        + 0.15 * constraint_avoidance                   # absence of physical obstacles
    ).clip(0, 100).round(2)

    # 6. Long-Term Success Score
    #    Will the tree survive and be maintained? (Philadelphia stewardship insight)
    result["long_term_success_score"] = (
        0.35 * soil_suitability                         # soil drainage/quality (SSURGO or 50)
        + 0.25 * result["stewardship_readiness_score"]  # community/org capacity
        + 0.20 * constraint_avoidance                   # no physical obstacles
        + 0.20 * result["access_score"]                 # maintenance crew access
    ).clip(0, 100).round(2)

    # ── Final score ───────────────────────────────────────────────────────────
    w = COUNTY_GRID_WEIGHTS
    stewardship_gate = result["stewardship_readiness_score"] / 100.0

    result["tree_priority_score"] = (
        result["plantability_gate"]
        * stewardship_gate
        * (
            w["canopy_opportunity"]  * result["canopy_opportunity_score"]
            + w["heat_mitigation"]   * result["heat_mitigation_score"]
            + w["stormwater_benefit"] * result["stormwater_benefit_score"]
            + w["community_benefit"] * result["community_benefit_score"]
            + w["feasibility"]       * result["feasibility_score"]
            + w["long_term_success"] * result["long_term_success_score"]
        )
    ).round(2)

    # ── Recommendation flag ───────────────────────────────────────────────────
    # Only sites that score well AND are realistically actionable are flagged.
    # These results identify candidate zones for review — not final approvals.
    has_lulc = result["impervious_percent"].notna()
    result["is_recommended"] = (
        (result["tree_priority_score"] >= 55)
        & (result["plantability_gate"] > 0)
        & (result["stewardship_readiness_score"] >= 50)
        & (result["feasibility_score"] >= 40)
        & (~has_lulc | (result["plantable_percent"].fillna(0) >= 10))
    ).astype(int)

    # ── Rankings and labels ───────────────────────────────────────────────────
    result["priority_rank"] = (
        result["tree_priority_score"]
        .rank(ascending=False, method="min", na_option="bottom")
        .fillna(len(result))
        .astype(int)
    )
    result["priority_label"] = result["tree_priority_score"].apply(_priority_label)
    result = assign_main_benefit(result)

    return result
