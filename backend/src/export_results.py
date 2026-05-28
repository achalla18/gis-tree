"""Export scored GeoDataFrames to GeoJSON and CSV for the frontend."""

import shutil
from pathlib import Path

import geopandas as gpd

from .config import (
    STATEWIDE_PROCESSED_DIR,
    COUNTIES_PROCESSED_DIR,
    FRONTEND_PROCESSED_DIR,
    WEB_CRS,
    safe_county_folder,
)


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _copy_to_frontend(src: Path, relative_dest: str) -> None:
    dest = FRONTEND_PROCESSED_DIR / relative_dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    print(f"  Copied to frontend → {dest}")


def export_statewide_summary(counties: gpd.GeoDataFrame) -> None:
    """Save county_summary.geojson and county_summary.csv to processed/statewide/."""
    _ensure_dir(STATEWIDE_PROCESSED_DIR)
    counties_4326 = counties.to_crs(WEB_CRS)

    geojson_path = STATEWIDE_PROCESSED_DIR / "county_summary.geojson"
    counties_4326.to_file(geojson_path, driver="GeoJSON")
    print(f"  Saved → {geojson_path}")

    csv_path = STATEWIDE_PROCESSED_DIR / "county_summary.csv"
    cols = [c for c in counties_4326.columns if c != "geometry"]
    counties_4326[cols].to_csv(csv_path, index=False)
    print(f"  Saved → {csv_path}")

    _copy_to_frontend(geojson_path, "statewide/county_summary.geojson")
    _copy_to_frontend(csv_path,     "statewide/county_summary.csv")


def export_county_results(
    county_name: str,
    candidate_grid: gpd.GeoDataFrame,
    scored_sites: gpd.GeoDataFrame,
    top_n: int = 50,
) -> None:
    """
    Save candidate_grid.geojson, scored_sites.geojson, and top_sites.csv.

    Top sites filter:
    - Exclude cells where feasibility_score == 0 (not near a sidewalk)
    - Exclude cells where recommended_trees == "Not Recommended"
    - Return the top_n by tree_priority_score
    """
    safe = safe_county_folder(county_name)
    out_dir = COUNTIES_PROCESSED_DIR / safe
    _ensure_dir(out_dir)

    grid_4326   = candidate_grid.to_crs(WEB_CRS)
    scored_4326 = scored_sites.to_crs(WEB_CRS)

    grid_path = out_dir / "candidate_grid.geojson"
    grid_4326.to_file(grid_path, driver="GeoJSON")
    print(f"  Saved → {grid_path}")

    scored_path = out_dir / "scored_sites.geojson"
    scored_4326.to_file(scored_path, driver="GeoJSON")
    print(f"  Saved → {scored_path}")

    top = scored_4326.copy()
    if "feasibility_score" in top.columns:
        top = top[top["feasibility_score"] > 0]
    if "recommended_trees" in top.columns:
        top = top[top["recommended_trees"] != "Not Recommended"]
    top = top.nlargest(top_n, "tree_priority_score")

    cols = [c for c in top.columns if c != "geometry"]
    csv_path = out_dir / "top_sites.csv"
    top[cols].to_csv(csv_path, index=False)
    print(f"  Saved top {len(top)} sites → {csv_path}")

    _copy_to_frontend(grid_path,   f"counties/{safe}/candidate_grid.geojson")
    _copy_to_frontend(scored_path, f"counties/{safe}/scored_sites.geojson")
    _copy_to_frontend(csv_path,    f"counties/{safe}/top_sites.csv")
