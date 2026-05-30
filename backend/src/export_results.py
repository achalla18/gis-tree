"""Export scored GeoDataFrames to GeoJSON, CSV, and JSON metadata for the frontend."""

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import geopandas as gpd
import pandas as pd

from .config import (
    STATEWIDE_PROCESSED_DIR,
    COUNTIES_PROCESSED_DIR,
    FRONTEND_PROCESSED_DIR,
    WEB_CRS,
    safe_county_folder,
    STATEWIDE_WEIGHTS,
    COUNTY_GRID_WEIGHTS,
)

# Preferred column order for top_sites.csv
_TOP_SITES_COLUMNS = [
    "rank", "cell_id", "county_name", "tree_priority_score", "priority_label",
    "main_benefit", "canopy_gap_score", "impervious_score", "heat_score",
    "stormwater_score", "community_score", "feasibility_score",
    "distance_to_stream_m", "distance_to_school_m", "distance_to_park_m",
    "distance_to_road_m", "plantable_percent", "recommended_trees",
]


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _copy_to_frontend(src: Path, relative_dest: str) -> None:
    dest = FRONTEND_PROCESSED_DIR / relative_dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    print(f"  Copied to frontend -> {dest}")


def write_json(data: dict, out_dir: Path, filename: str, frontend_rel: str) -> None:
    """Write a JSON file to the processed dir and copy to frontend."""
    _ensure_dir(out_dir)
    path = out_dir / filename
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)
    print(f"  Saved -> {path}")
    _copy_to_frontend(path, f"{frontend_rel}/{filename}")


def export_statewide_summary(counties: gpd.GeoDataFrame) -> None:
    """Save county_summary.geojson and county_summary.csv."""
    _ensure_dir(STATEWIDE_PROCESSED_DIR)
    counties_4326 = counties.to_crs(WEB_CRS)

    geojson_path = STATEWIDE_PROCESSED_DIR / "county_summary.geojson"
    counties_4326.to_file(geojson_path, driver="GeoJSON")
    print(f"  Saved -> {geojson_path}")

    csv_path = STATEWIDE_PROCESSED_DIR / "county_summary.csv"
    cols = [c for c in counties_4326.columns if c != "geometry"]
    counties_4326[cols].to_csv(csv_path, index=False)
    print(f"  Saved -> {csv_path}")

    _copy_to_frontend(geojson_path, "statewide/county_summary.geojson")
    _copy_to_frontend(csv_path,     "statewide/county_summary.csv")


def export_statewide_extras(
    counties: gpd.GeoDataFrame,
    name_col: str,
    metadata: Optional[dict] = None,
    summary: Optional[dict] = None,
) -> None:
    """Save top_counties.csv, metadata.json, and summary.json for the statewide run."""
    _ensure_dir(STATEWIDE_PROCESSED_DIR)

    # top_counties.csv with readable renamed columns
    col_map = {
        "priority_rank":      "rank",
        name_col:             "county_name",
        "tree_need_score":    "county_tree_need_score",
        "priority_label":     "county_priority_label",
        "canopy_gap_score":   "county_canopy_gap",
        "impervious_score":   "county_impervious_score",
        "heat_proxy_score":   "county_heat_proxy",
        "stream_buffer_score": "county_stream_need",
    }
    available = [c for c in col_map if c in counties.columns]
    top_csv = counties[available].rename(columns=col_map).sort_values("rank")
    top_path = STATEWIDE_PROCESSED_DIR / "top_counties.csv"
    top_csv.to_csv(top_path, index=False)
    print(f"  Saved -> {top_path}")
    _copy_to_frontend(top_path, "statewide/top_counties.csv")

    if metadata:
        write_json(metadata, STATEWIDE_PROCESSED_DIR, "metadata.json", "statewide")
    if summary:
        write_json(summary, STATEWIDE_PROCESSED_DIR, "summary.json", "statewide")


def export_county_results(
    county_name: str,
    candidate_grid: gpd.GeoDataFrame,
    scored_sites: gpd.GeoDataFrame,
    top_n: int = 50,
    min_score: Optional[float] = None,
    metadata: Optional[dict] = None,
    summary: Optional[dict] = None,
) -> None:
    """
    Save candidate_grid.geojson, scored_sites.geojson, top_sites.csv,
    and optionally metadata.json and summary.json.

    Top sites filter:
      - feasibility_score > 0
      - recommended_trees != "Not Recommended"
      - tree_priority_score >= min_score  (if given)
      - top top_n rows
    """
    safe = safe_county_folder(county_name)
    out_dir = COUNTIES_PROCESSED_DIR / safe
    _ensure_dir(out_dir)

    grid_4326   = candidate_grid.to_crs(WEB_CRS)
    scored_4326 = scored_sites.to_crs(WEB_CRS)

    grid_path = out_dir / "candidate_grid.geojson"
    grid_4326.to_file(grid_path, driver="GeoJSON")
    print(f"  Saved -> {grid_path}")

    scored_path = out_dir / "scored_sites.geojson"
    scored_4326.to_file(scored_path, driver="GeoJSON")
    print(f"  Saved -> {scored_path}")

    # Build filtered top sites: drop rows with no score, apply optional min_score
    top = scored_4326.copy()
    top = top[top["tree_priority_score"].notna()]
    if min_score is not None:
        top = top[top["tree_priority_score"] >= min_score]
    top = top.nlargest(top_n, "tree_priority_score").copy()
    top.insert(0, "rank", range(1, len(top) + 1))

    # Select preferred columns (skip missing ones gracefully)
    csv_cols = [c for c in _TOP_SITES_COLUMNS if c in top.columns]
    csv_path = out_dir / "top_sites.csv"
    top[csv_cols].to_csv(csv_path, index=False)
    print(f"  Saved top {len(top)} sites -> {csv_path}")

    _copy_to_frontend(grid_path,   f"counties/{safe}/candidate_grid.geojson")
    _copy_to_frontend(scored_path, f"counties/{safe}/scored_sites.geojson")
    _copy_to_frontend(csv_path,    f"counties/{safe}/top_sites.csv")

    if metadata:
        write_json(metadata, out_dir, "metadata.json", f"counties/{safe}")
    if summary:
        write_json(summary, out_dir, "summary.json", f"counties/{safe}")


def rebuild_county_overview() -> None:
    """Build county_summary.geojson from all available county pipeline outputs.

    Reads all 24 county boundaries, merges in scores from any counties that
    have been run (from their summary.json), writes a GeoJSON that the
    Overview map can display immediately — processed counties show scores,
    unprocessed counties show as grey.
    """
    from .config import COUNTY_BOUNDARIES_PATH, COUNTIES_PROCESSED_DIR

    if not COUNTY_BOUNDARIES_PATH.exists():
        print("  Overview rebuild skipped — county boundaries not found.")
        return

    import geopandas as gpd

    counties = gpd.read_file(COUNTY_BOUNDARIES_PATH).to_crs(WEB_CRS)

    # Detect the name column
    name_col = next(
        (c for c in ("COUNTY_NAME", "COUNTY", "NAME", "name", "cntyname") if c in counties.columns),
        None,
    )
    if name_col is None:
        print("  Overview rebuild skipped — could not find county name column.")
        return

    score_cols = ["tree_need_score", "canopy_gap_score", "impervious_score",
                  "heat_proxy_score", "stream_buffer_score", "priority_label",
                  "priority_rank", "mean_priority_score"]
    for col in score_cols:
        if col not in counties.columns:
            counties[col] = None

    # Merge scores from each county's summary.json
    merged = 0
    for county_dir in sorted(COUNTIES_PROCESSED_DIR.iterdir()) if COUNTIES_PROCESSED_DIR.exists() else []:
        summary_path = county_dir / "summary.json"
        if not summary_path.exists():
            continue
        try:
            with open(summary_path, encoding="utf-8") as f:
                s = json.load(f)
        except Exception:
            continue

        county_name = s.get("county") or s.get("county_name") or county_dir.name
        # Try exact match first, then "X County" variant, then folder name
        candidates = [
            county_name.lower(),
            (county_name + " County").lower(),
            county_name.lower().replace("_", " "),
            county_dir.name.lower().replace("_", " "),
        ]
        mask = counties[name_col].str.lower().isin(candidates)
        if not mask.any():
            continue

        mean_score = s.get("mean_score") or s.get("mean_priority_score")
        counties.loc[mask, "tree_need_score"] = mean_score
        counties.loc[mask, "mean_score"]      = mean_score
        counties.loc[mask, "max_score"]       = s.get("max_score")
        counties.loc[mask, "total_cells"]     = s.get("total_cells")
        counties.loc[mask, "priority_label"]  = s.get("top_main_benefit") or s.get("top_benefit")
        merged += 1

    _ensure_dir(STATEWIDE_PROCESSED_DIR)
    out_path = STATEWIDE_PROCESSED_DIR / "county_summary.geojson"
    counties.to_file(out_path, driver="GeoJSON")
    print(f"  Overview rebuilt ({merged} counties with data) -> {out_path}")
    _copy_to_frontend(out_path, "statewide/county_summary.geojson")
