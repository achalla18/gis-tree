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
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.src.config import (
    REQUIRED_FOR_STATEWIDE,
    CANOPY_RASTER_PATH,
    LANDCOVER_RASTER_PATH,
    STATEWIDE_WEIGHTS,
    HEAT_PROXY_WEIGHTS,
)
from backend.src.utils import check_required_files, print_section
from backend.src.load_data import load_county_boundaries, load_streams
from backend.src.statewide_scoring import score_statewide_counties
from backend.src.export_results import (
    export_statewide_summary,
    export_statewide_extras,
)
from backend.src.logger import get_logger

log = get_logger("statewide_pipeline")


def _county_name_col(counties):
    """Find the column that holds county names."""
    for col in counties.columns:
        if col.upper() in ("NAME", "COUNTY_NAME", "CNTYNAME", "COUNTY"):
            return col
    return counties.columns[0]


def _build_summary(counties, name_col: str) -> dict:
    scores = counties["tree_need_score"].dropna()
    labels = counties.get("priority_label", None)

    def count_label(lbl):
        if labels is None:
            return 0
        return int((labels == lbl).sum())

    best_row = counties.loc[counties["tree_need_score"].idxmax()]
    return {
        "total_counties": int(len(counties)),
        "highest_need_county": str(best_row[name_col]),
        "highest_need_score": round(float(best_row["tree_need_score"]), 1),
        "mean_need_score": round(float(scores.mean()), 1),
        "very_high_need_counties": count_label("Highest need"),
        "high_need_counties": count_label("High need"),
        "medium_need_counties": count_label("Moderate need"),
    }


def main() -> None:
    print_section("Statewide Pipeline — Maryland County Tree Need Scores")
    log.info("Statewide pipeline started")

    check_required_files(REQUIRED_FOR_STATEWIDE, context="statewide pipeline")

    print("\nStep 1/3  Loading data …")
    log.info("Loading county boundaries and streams")
    t0 = time.time()
    counties = load_county_boundaries()
    streams  = load_streams()
    print(f"  Done in {time.time() - t0:.1f}s")

    print("\nStep 2/3  Computing scores (raster zonal stats may take several minutes) …")
    log.info("Computing statewide scores")
    t0 = time.time()
    counties = score_statewide_counties(
        counties,
        canopy_path=CANOPY_RASTER_PATH,
        landcover_path=LANDCOVER_RASTER_PATH,
        streams=streams,
    )
    print(f"  Done in {time.time() - t0:.1f}s")

    name_col = _county_name_col(counties)

    print(f"\n  Top 5 counties by tree need:")
    top5 = counties.nlargest(5, "tree_need_score")
    for _, row in top5.iterrows():
        print(
            f"    #{int(row['priority_rank']):2d}  {str(row[name_col]):20s}  "
            f"score={row['tree_need_score']:.1f}  ({row.get('priority_label', '')})"
        )

    print("\nStep 3/3  Exporting results …")
    log.info("Exporting statewide results")
    export_statewide_summary(counties)

    metadata = {
        "project": "TreePrioritize Maryland",
        "scope": "statewide",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "input_files": {
            "county_boundaries": str(REQUIRED_FOR_STATEWIDE["county_boundaries"]),
            "canopy":            str(CANOPY_RASTER_PATH),
            "landcover":         str(LANDCOVER_RASTER_PATH),
            "streams":           str(REQUIRED_FOR_STATEWIDE["streams"]),
        },
        "output_files": {
            "county_summary":  "data/processed/statewide/county_summary.geojson",
            "top_counties":    "data/processed/statewide/top_counties.csv",
        },
        "scoring_weights": STATEWIDE_WEIGHTS,
    }

    summary = _build_summary(counties, name_col)

    export_statewide_extras(counties, name_col=name_col, metadata=metadata, summary=summary)

    log.info("Statewide pipeline complete")
    print(
        "\nStatewide pipeline complete.\n"
        "  data/processed/statewide/county_summary.geojson\n"
        "  data/processed/statewide/top_counties.csv\n"
        "  data/processed/statewide/summary.json\n"
        "Open the frontend to view county scores."
    )


if __name__ == "__main__":
    main()
