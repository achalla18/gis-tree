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
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.src.config import (
    COUNTY_BOUNDARIES_PATH,
    COUNTY_GRID_SIZE_METERS,
    CANOPY_RASTER_PATH,
    LANDCOVER_RASTER_PATH,
    MANUAL_DOWNLOAD_INSTRUCTIONS,
    REQUIRED_FOR_SCORING,
    safe_county_folder,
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
)
from backend.src.create_grid import create_county_grid
from backend.src.county_scoring import score_county_grid
from backend.src.recommend_trees import add_tree_recommendations
from backend.src.export_results import export_county_results


def _check_rasters() -> None:
    """Exit clearly if required rasters are missing."""
    missing = {
        k: v for k, v in REQUIRED_FOR_SCORING.items()
        if k in ("canopy_raster", "landcover_raster") and not v.exists()
    }
    if not missing:
        return
    lines = ["\nMissing required rasters for county pipeline:\n"]
    for k, p in missing.items():
        lines.append(f"  [{k}]  Expected: {p}")
        instr = MANUAL_DOWNLOAD_INSTRUCTIONS.get(k, "")
        if instr:
            for line in instr.strip().splitlines():
                lines.append(f"    {line}")
        lines.append("")
    print("\n".join(lines), file=sys.stderr)
    sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Score a planting-priority grid for one Maryland county."
    )
    parser.add_argument("county", nargs="+", help="County name (quote multi-word names)")
    parser.add_argument(
        "--grid-size", type=int, default=COUNTY_GRID_SIZE_METERS,
        help=f"Grid cell size in metres (default: {COUNTY_GRID_SIZE_METERS}m)",
    )
    args = parser.parse_args()
    county_name = " ".join(args.county)
    grid_size   = args.grid_size

    print_section(f"County Pipeline — {county_name}")

    if not COUNTY_BOUNDARIES_PATH.exists():
        print(
            f"\nMissing county boundaries: {COUNTY_BOUNDARIES_PATH}\n"
            "Fix: python backend/download_data.py --counties",
            file=sys.stderr,
        )
        sys.exit(1)

    _check_rasters()

    print("\nStep 1/4  Loading data …")
    t0 = time.time()
    counties = load_county_boundaries()

    try:
        county_gdf = find_county(counties, county_name)
    except ValueError as exc:
        print(f"\n{exc}", file=sys.stderr)
        sys.exit(1)

    print(f"  Matched county: {county_name} ({len(county_gdf)} polygon(s))")

    streams = load_streams(county_name)
    roads   = load_roads(county_name)
    schools = load_schools(county_name)
    parks   = load_parks(county_name)
    parcels = load_parcels(county_name)
    soils   = load_soils(county_name)
    print(f"  Data loaded in {time.time() - t0:.1f}s")

    print(f"\nStep 2/4  Creating {grid_size}m × {grid_size}m candidate grid …")
    grid = create_county_grid(county_gdf, cell_size_m=grid_size, county_name=county_name)

    if len(grid) > 50_000:
        print(
            f"\n  WARNING: {len(grid):,} cells is a large grid. "
            f"Scoring may take 15–30+ minutes. "
            f"Consider --grid-size 500 to speed this up.\n"
        )

    print(f"\nStep 3/4  Computing scores ({len(grid):,} cells) …")
    t0 = time.time()
    scored = score_county_grid(
        grid,
        canopy_path=CANOPY_RASTER_PATH,
        landcover_path=LANDCOVER_RASTER_PATH,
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

    print(f"\nStep 4/4  Exporting results …")
    export_county_results(county_name, grid, scored)

    safe = safe_county_folder(county_name)
    print(
        f"\nCounty pipeline complete for {county_name}.\n"
        f"  data/processed/counties/{safe}/scored_sites.geojson\n"
        f"  data/processed/counties/{safe}/top_sites.csv\n"
        "Open the frontend to view results."
    )


if __name__ == "__main__":
    main()
