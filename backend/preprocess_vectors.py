"""
Clip statewide vector layers to a county boundary and cache county-specific files.

Run this once per county before running the pipeline. Subsequent pipeline runs
will load the small county files directly instead of clipping 100k+ feature
statewide datasets at runtime.

Usage
-----
python backend/preprocess_vectors.py --county Frederick
python backend/preprocess_vectors.py --county "Prince George's"
python backend/preprocess_vectors.py --county Frederick --force
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import geopandas as gpd

from backend.src.config import (
    COUNTY_BOUNDARIES_PATH,
    COUNTY_RAW_DIR,
    REQUIRED_FOR_SCORING,
    ANALYSIS_CRS,
    WEB_CRS,
    safe_county_folder,
    get_county_raw_path,
)
from backend.src.county_utils import find_county
from backend.src.utils import print_section


VECTOR_LAYERS = ["streams", "roads", "schools", "parks"]


def preprocess_county_vectors(county_name: str, force: bool = False) -> None:
    print_section(f"Preprocess vectors — {county_name}")

    if not COUNTY_BOUNDARIES_PATH.exists():
        print(
            f"County boundaries not found: {COUNTY_BOUNDARIES_PATH}\n"
            "Fix: python backend/download_data.py --all",
            file=sys.stderr,
        )
        sys.exit(1)

    counties = gpd.read_file(COUNTY_BOUNDARIES_PATH).to_crs(ANALYSIS_CRS)
    try:
        county_gdf = find_county(counties, county_name)
    except ValueError as exc:
        print(f"\n{exc}", file=sys.stderr)
        sys.exit(1)

    county_dir = COUNTY_RAW_DIR / safe_county_folder(county_name)
    county_dir.mkdir(parents=True, exist_ok=True)
    county_poly = county_gdf.to_crs(ANALYSIS_CRS).union_all()

    missing_statewide = []
    for layer in VECTOR_LAYERS:
        out_path = get_county_raw_path(county_name, layer)
        if out_path.exists() and not force:
            print(f"  [{layer}] Already cached: {out_path.name}  (--force to redo)")
            continue

        statewide_path = REQUIRED_FOR_SCORING.get(layer)
        if statewide_path is None or not statewide_path.exists():
            missing_statewide.append(layer)
            print(f"  [{layer}] Statewide file not found — skipping.")
            continue

        t0 = time.time()
        print(f"  [{layer}] Loading {statewide_path.name} …", end="", flush=True)
        gdf = gpd.read_file(statewide_path).to_crs(ANALYSIS_CRS)
        clipped = gdf[gdf.intersects(county_poly)].copy().reset_index(drop=True)
        clipped.to_crs(WEB_CRS).to_file(out_path, driver="GeoJSON")
        print(f" {len(clipped):,} features -> {out_path.name}  ({time.time() - t0:.1f}s)")

    if missing_statewide:
        print(
            f"\n  Note: {len(missing_statewide)} statewide layer(s) were not found.\n"
            f"  Run  python backend/download_data.py --all  to download them.",
        )

    print(f"\nDone. Run the pipeline:\n  python backend/run_county_pipeline.py \"{county_name}\"")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Clip statewide vectors to a county and cache for fast pipeline runs."
    )
    parser.add_argument("--county", required=True, help="County name (quote multi-word)")
    parser.add_argument("--force", action="store_true", help="Overwrite existing county files")
    args = parser.parse_args()

    preprocess_county_vectors(args.county, force=args.force)


if __name__ == "__main__":
    main()
