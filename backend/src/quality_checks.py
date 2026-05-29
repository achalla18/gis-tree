"""
Data quality checks run before exporting pipeline outputs.

All functions print warnings but do NOT halt the pipeline.
They are informational — the scorer decides how to proceed.
"""

import numpy as np
import geopandas as gpd


def check_required_columns(gdf: gpd.GeoDataFrame, required_columns: list, label: str) -> bool:
    """Warn if any required columns are missing from gdf."""
    missing = [c for c in required_columns if c not in gdf.columns]
    if missing:
        print(f"  [WARN] {label}: missing expected columns: {missing}")
        return False
    return True


def check_score_ranges(gdf: gpd.GeoDataFrame, score_columns: list, label: str) -> None:
    """Warn if score columns contain values outside 0–100, or are all identical."""
    for col in score_columns:
        if col not in gdf.columns:
            continue
        vals = gdf[col].dropna()
        if len(vals) == 0:
            print(f"  [WARN] {label}: {col} has no valid values")
            continue
        mn, mx = vals.min(), vals.max()
        if mn < -0.1 or mx > 100.1:
            print(f"  [WARN] {label}: {col} out of range [{mn:.1f}, {mx:.1f}]")
        if mx - mn < 0.5:
            print(
                f"  [WARN] {label}: {col} all values identical ({mn:.1f}) — "
                "check LULC class codes or raster coverage"
            )


def check_geometry_validity(gdf: gpd.GeoDataFrame, label: str) -> None:
    """Warn if geometries are invalid."""
    invalid = (~gdf.geometry.is_valid).sum()
    if invalid > 0:
        print(f"  [WARN] {label}: {invalid} invalid geometries detected")


def check_empty_geometries(gdf: gpd.GeoDataFrame, label: str) -> None:
    """Warn if any geometries are empty."""
    empty = gdf.geometry.is_empty.sum()
    if empty > 0:
        print(f"  [WARN] {label}: {empty} empty geometries detected")


def check_processed_outputs(scored_gdf: gpd.GeoDataFrame) -> None:
    """
    Run all relevant quality checks on a fully scored grid GeoDataFrame.
    Prints warnings for any issues found. Does not raise exceptions.
    """
    label = "scored grid"

    score_cols = [
        "canopy_gap_score", "impervious_score", "heat_score",
        "stormwater_score", "community_score", "feasibility_score",
        "tree_priority_score",
    ]
    check_score_ranges(scored_gdf, score_cols, label)
    check_geometry_validity(scored_gdf, label)
    check_empty_geometries(scored_gdf, label)

    # Warn if all priority scores are nearly identical (bad raster config)
    if "tree_priority_score" in scored_gdf.columns:
        vals = scored_gdf["tree_priority_score"].dropna()
        if len(vals) > 1 and (vals.max() - vals.min()) < 1.0:
            print(
                "  [WARN] tree_priority_score range is < 1 — all cells scored nearly identically.\n"
                "         Check raster class codes and file paths in config.py."
            )

    # Warn if >90% of cells have feasibility_score == 0
    if "feasibility_score" in scored_gdf.columns:
        zero_feas = (scored_gdf["feasibility_score"] == 0).sum()
        pct = zero_feas / len(scored_gdf)
        if pct > 0.9:
            print(
                f"  [WARN] {pct*100:.0f}% of cells have feasibility_score = 0.\n"
                "         Check road data coverage for this county."
            )

    # Warn if any top cells are "Not Recommended"
    if "recommended_trees" in scored_gdf.columns:
        not_rec = (scored_gdf["recommended_trees"] == "Not Recommended").sum()
        if not_rec > 0:
            print(
                f"  [WARN] {not_rec} cells are marked 'Not Recommended'.\n"
                "         Review recommend_trees.py rules if this is unexpected."
            )

    print(f"  Quality checks complete ({len(scored_gdf):,} cells checked)")
