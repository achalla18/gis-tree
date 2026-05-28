"""
Statewide pipeline: compute Tree Need Scores for all Maryland counties.

Requires:
  data/raw/maryland_counties/maryland_counties.geojson
  data/raw/canopy/maryland_canopy.tif
  data/raw/landcover/chesapeake_lulc.tif
  data/raw/streams/streams.geojson

Usage
-----
python backend/run_statewide_pipeline.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.src.config import (
    REQUIRED_FOR_STATEWIDE,
    CANOPY_RASTER_PATH,
    LANDCOVER_RASTER_PATH,
)
from backend.src.utils import check_required_files, print_section
from backend.src.load_data import load_county_boundaries, load_streams
from backend.src.statewide_scoring import score_statewide_counties
from backend.src.export_results import export_statewide_summary


def main() -> None:
    print_section("Statewide Pipeline — Maryland County Tree Need Scores")

    check_required_files(REQUIRED_FOR_STATEWIDE, context="statewide pipeline")

    print("\nStep 1/3  Loading data …")
    t0 = time.time()
    counties = load_county_boundaries()
    streams  = load_streams()
    print(f"  Done in {time.time() - t0:.1f}s")

    print("\nStep 2/3  Computing scores (raster zonal stats may take several minutes) …")
    t0 = time.time()
    counties = score_statewide_counties(
        counties,
        canopy_path=CANOPY_RASTER_PATH,
        landcover_path=LANDCOVER_RASTER_PATH,
        streams=streams,
    )
    print(f"  Done in {time.time() - t0:.1f}s")

    print(f"\n  County scores (top 5 by tree need):")
    name_col = next(
        (c for c in counties.columns if c.upper() in ("NAME", "COUNTY_NAME", "CNTYNAME")),
        counties.columns[0],
    )
    top5 = counties.nlargest(5, "tree_need_score")[[name_col, "tree_need_score", "priority_label"]]
    for _, row in top5.iterrows():
        print(f"    {row[name_col]:20s}  score={row['tree_need_score']:.1f}  ({row['priority_label']})")

    print("\nStep 3/3  Exporting results …")
    export_statewide_summary(counties)

    print(
        "\nStatewide pipeline complete.\n"
        "  data/processed/statewide/county_summary.geojson\n"
        "  data/processed/statewide/county_summary.csv\n"
        "Open the frontend to view county scores."
    )


if __name__ == "__main__":
    main()
