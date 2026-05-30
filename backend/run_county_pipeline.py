"""
County-level pipeline: score a planting-priority grid for one Maryland county.

Required data (checked in order):
  1. County-specific cache: data/raw/counties/{CountyFolder}/
  2. Statewide fallback:    data/raw/{layer}/{layer}.geojson
  3. Rasters:               data/raw/canopy/maryland_canopy.tif
                            data/raw/landcover/chesapeake_lulc.tif

Optional data (pipeline continues with warnings if missing):
  data/raw/counties/{CountyFolder}/parcels.geojson
  data/raw/counties/{CountyFolder}/ssurgo_soils.geojson

Usage
-----
python backend/run_county_pipeline.py Frederick
python backend/run_county_pipeline.py "Prince George's"
python backend/run_county_pipeline.py Frederick --grid-size 200
python backend/run_county_pipeline.py Frederick --top-n 50 --min-score 55
python backend/run_county_pipeline.py Frederick --force
"""

import argparse
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.src.config import (
    COUNTY_BOUNDARIES_PATH,
    COUNTIES_PROCESSED_DIR,
    COUNTY_GRID_SIZE_METERS,
    COUNTY_GRID_WEIGHTS,
    REQUIRED_FOR_SCORING,
    safe_county_folder,
    get_county_canopy_path,
    get_county_landcover_path,
    COUNTY_RAW_DIR,
    get_county_raw_path,
    ANALYSIS_CRS,
    WEB_CRS,
)
from backend.src.utils import print_section
from backend.src.county_utils import find_county
from backend.src.load_data import (
    load_county_boundaries,
    load_streams,
    load_roads,
    load_schools,
    load_parks,
    load_parcels,
    load_soils,
    resolve_canopy_raster_path,
    resolve_landcover_raster_path,
)
from backend.src.create_grid import create_county_grid
from backend.src.county_scoring import score_county_grid
from backend.src.recommend_trees import add_tree_recommendations
from backend.src.quality_checks import check_processed_outputs
from backend.src.export_results import export_county_results, rebuild_county_overview
from backend.src.logger import get_logger

log = get_logger("county_pipeline")


def _cache_county_vectors(county_name: str, county_gdf) -> None:
    """Clip statewide vectors to county boundary and save as county-specific files.

    Called automatically when county-specific files are missing.
    After this runs once, subsequent pipeline runs skip the statewide load
    entirely and are much faster.
    """
    import geopandas as gpd

    county_dir = COUNTY_RAW_DIR / safe_county_folder(county_name)
    county_dir.mkdir(parents=True, exist_ok=True)

    county_poly = county_gdf.to_crs(ANALYSIS_CRS).union_all()

    for layer in ("streams", "roads", "schools", "parks"):
        out_path = get_county_raw_path(county_name, layer)
        if out_path.exists():
            continue
        statewide_path = REQUIRED_FOR_SCORING.get(layer)
        if statewide_path is None or not statewide_path.exists():
            continue
        print(f"  Caching {layer} for {county_name} (one-time clip from statewide) …")
        gdf = gpd.read_file(statewide_path).to_crs(ANALYSIS_CRS)
        clipped = gdf[gdf.intersects(county_poly)].copy().reset_index(drop=True)
        clipped.to_crs(WEB_CRS).to_file(out_path, driver="GeoJSON")
        print(f"    Saved {len(clipped):,} {layer} features -> {out_path.name}")


def _check_rasters(county_name: str) -> tuple:
    """Resolve and return (canopy_path, landcover_path) for the county.

    Prefers county-specific rasters, then falls back to statewide.
    Exits clearly if neither is available for a given raster type.
    """
    canopy_path   = resolve_canopy_raster_path(county_name)
    landcover_path = resolve_landcover_raster_path(county_name)
    return canopy_path, landcover_path


def _build_county_summary(scored, county_name: str, grid_size: int) -> dict:
    """Compute summary statistics from the scored grid."""
    scores = scored["tree_priority_score"].dropna()
    labels = scored.get("priority_label", None)

    def count_label(lbl):
        return int((scored.get("priority_label", scored.index.to_series()) == lbl).sum()
                   if labels is None else (labels == lbl).sum())

    top_benefit = ""
    if "main_benefit" in scored.columns:
        freq = Counter(scored["main_benefit"].dropna())
        top_benefit = freq.most_common(1)[0][0] if freq else ""

    top_trees: list = []
    if "recommended_trees" in scored.columns:
        tree_freq: Counter = Counter()
        for val in scored["recommended_trees"].dropna():
            for t in val.split(","):
                tree_freq[t.strip()] += 1
        top_trees = [t for t, _ in tree_freq.most_common(3)]

    import math
    mean_s = float(scores.mean()) if len(scores) > 0 else None
    max_s  = float(scores.max())  if len(scores) > 0 else None

    return {
        "county": county_name,
        "grid_size_meters": grid_size,
        "total_cells": int(len(scored)),
        "mean_score": round(mean_s, 1) if mean_s is not None and not math.isnan(mean_s) else None,
        "max_score":  round(max_s,  1) if max_s  is not None and not math.isnan(max_s)  else None,
        "very_high_priority_cells": count_label("Highest priority"),
        "high_priority_cells": count_label("High priority"),
        "medium_priority_cells": count_label("Moderate priority"),
        "top_main_benefit": top_benefit,
        "top_recommended_trees": top_trees,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Score a planting-priority grid for one Maryland county."
    )
    parser.add_argument("county", nargs="+", help="County name (quote multi-word names)")
    parser.add_argument(
        "--grid-size", type=int, default=COUNTY_GRID_SIZE_METERS,
        help=f"Grid cell size in metres (default: {COUNTY_GRID_SIZE_METERS}m)",
    )
    parser.add_argument(
        "--top-n", type=int, default=50,
        help="Number of top sites to save in top_sites.csv (default: 50)",
    )
    parser.add_argument(
        "--min-score", type=float, default=None,
        help="Minimum tree_priority_score for top_sites.csv (e.g. 55.0)",
    )
    parser.add_argument(
        "--force", action="store_true",
        help="Overwrite existing processed outputs",
    )
    args = parser.parse_args()
    county_name = " ".join(args.county)
    grid_size   = args.grid_size

    print_section(f"County Pipeline — {county_name}")
    log.info(f"County pipeline started for {county_name}")

    if not COUNTY_BOUNDARIES_PATH.exists():
        print(
            f"\nMissing county boundaries: {COUNTY_BOUNDARIES_PATH}\n"
            "Fix: python backend/download_data.py --counties",
            file=sys.stderr,
        )
        sys.exit(1)

    print("\nStep 0/4  Resolving raster inputs …")
    canopy_path, landcover_path = _check_rasters(county_name)

    # Check if outputs already exist
    safe = safe_county_folder(county_name)
    output_check = COUNTIES_PROCESSED_DIR / safe / "scored_sites.geojson"
    if output_check.exists() and not args.force:
        print(
            f"\n  Outputs already exist for {county_name}.\n"
            f"  {output_check}\n"
            "  Use --force to re-run and overwrite existing outputs."
        )
        sys.exit(0)

    print("\nStep 1/4  Loading data …")
    log.info(f"Loading data for {county_name}")
    t0 = time.time()
    counties = load_county_boundaries()

    try:
        county_gdf = find_county(counties, county_name)
    except ValueError as exc:
        print(f"\n{exc}", file=sys.stderr)
        sys.exit(1)

    print(f"  Matched county: {county_name} ({len(county_gdf)} polygon(s))")

    _cache_county_vectors(county_name, county_gdf)

    streams = load_streams(county_name)
    roads   = load_roads(county_name)
    schools = load_schools(county_name)
    parks   = load_parks(county_name)
    parcels = load_parcels(county_name)
    soils   = load_soils(county_name)
    print(f"  Data loaded in {time.time() - t0:.1f}s")

    # Track notes about missing optional data
    notes = []
    if parcels is None:
        notes.append("Parcels missing; feasibility does not include parcel ownership.")
    if soils is None:
        notes.append("Soils missing; tree recommendations do not include soil drainage.")

    print(f"\nStep 2/4  Creating {grid_size}m × {grid_size}m candidate grid …")
    grid = create_county_grid(county_gdf, cell_size_m=grid_size, county_name=county_name)

    if len(grid) > 50_000:
        print(
            f"\n  WARNING: {len(grid):,} cells is a large grid. "
            f"Scoring may take 15–30+ minutes. "
            f"Consider --grid-size 500 to speed this up.\n"
        )

    print(f"\nStep 3/4  Computing scores ({len(grid):,} cells) …")
    log.info(f"Scoring {len(grid):,} cells for {county_name}")
    t0 = time.time()
    scored = score_county_grid(
        grid,
        canopy_path=canopy_path,
        landcover_path=landcover_path,
        streams=streams,
        roads=roads,
        schools=schools,
        parks=parks,
        parcels=parcels,
        soils=soils,
    )

    print("    Tree recommendations …")
    scored = add_tree_recommendations(scored, soils=soils)
    print(f"  Scoring complete in {time.time() - t0:.1f}s")

    print("\n  Running quality checks …")
    check_processed_outputs(scored)

    print(f"\nStep 4/4  Exporting results …")
    log.info(f"Exporting results for {county_name}")

    metadata = {
        "project": "TreePrioritize Maryland",
        "scope": "county",
        "county": county_name,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "grid_size_meters": grid_size,
        "input_files": {
            "county_boundaries": str(COUNTY_BOUNDARIES_PATH),
            "canopy":      str(canopy_path),
            "landcover":   str(landcover_path),
            "streams":     str(REQUIRED_FOR_SCORING["streams"]),
            "roads":       str(REQUIRED_FOR_SCORING["roads"]),
            "schools":     str(REQUIRED_FOR_SCORING["schools"]),
            "parks":       str(REQUIRED_FOR_SCORING["parks"]),
            "parcels":     None if parcels is None else str(REQUIRED_FOR_SCORING.get("parcels", "")),
            "soils":       None if soils is None else "ssurgo_soils.geojson",
        },
        "output_files": {
            "candidate_grid": f"data/processed/counties/{safe}/candidate_grid.geojson",
            "scored_sites":   f"data/processed/counties/{safe}/scored_sites.geojson",
            "top_sites":      f"data/processed/counties/{safe}/top_sites.csv",
        },
        "scoring_weights": COUNTY_GRID_WEIGHTS,
        "notes": notes,
    }

    summary = _build_county_summary(scored, county_name, grid_size)

    export_county_results(
        county_name, grid, scored,
        top_n=args.top_n,
        min_score=args.min_score,
        metadata=metadata,
        summary=summary,
    )

    print("\n  Rebuilding county overview map …")
    rebuild_county_overview()

    log.info(f"County pipeline complete for {county_name}")
    print(
        f"\nCounty pipeline complete for {county_name}.\n"
        f"  data/processed/counties/{safe}/scored_sites.geojson\n"
        f"  data/processed/counties/{safe}/top_sites.csv\n"
        f"  data/processed/counties/{safe}/summary.json\n"
        "Open the frontend to view results."
    )


if __name__ == "__main__":
    main()
