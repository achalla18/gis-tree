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
        "canopy_opportunity_score", "heat_mitigation_score",
        "stormwater_benefit_score", "community_benefit_score",
        "feasibility_score", "long_term_success_score",
        "stewardship_readiness_score", "tree_priority_score",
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

    # Warn if plantability gate removes almost everything
    if "plantability_gate" in scored_gdf.columns:
        pct_pass = (scored_gdf["plantability_gate"] == 1).mean()
        if pct_pass < 0.10:
            print(
                f"  [WARN] only {pct_pass*100:.0f}% of cells pass the plantability gate.\n"
                "         Check LULC class codes or raster coverage."
            )

    # Warn if all stewardship scores are at the minimum (no park/school data?)
    if "stewardship_readiness_score" in scored_gdf.columns:
        min_only = (scored_gdf["stewardship_readiness_score"] <= 45).mean()
        if min_only > 0.95:
            print(
                f"  [WARN] {min_only*100:.0f}% of cells have minimum stewardship score.\n"
                "         Check that school/park layers were loaded correctly."
            )

    # Report recommended site count
    if "is_recommended" in scored_gdf.columns:
        n_rec = (scored_gdf["is_recommended"] == 1).sum()
        print(f"    {n_rec:,} cells meet full recommendation criteria (score>=55, public access, plantable)")

    print(f"  Quality checks complete ({len(scored_gdf):,} cells checked)")
