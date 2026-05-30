"""
Clip statewide rasters to a county boundary.

This script requires that the statewide raster(s) already exist locally
and that county boundaries have been downloaded. It does NOT download
anything from the internet — use download_data.py for that.

Usage
-----
python backend/preprocess_rasters.py --county Frederick --clip-canopy
python backend/preprocess_rasters.py --county Frederick --clip-landcover
python backend/preprocess_rasters.py --county Frederick --all
python backend/preprocess_rasters.py --county Frederick --all --force
python backend/preprocess_rasters.py --county "Prince George's" --all
"""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.src.config import (
    CANOPY_RASTER_PATH,
    LANDCOVER_RASTER_PATH,
    get_county_canopy_path,
    get_county_landcover_path,
)
from backend.src.raster_preprocess import clip_canopy_to_county, clip_landcover_to_county
from backend.src.manifest import update_manifest_raster
from backend.src.utils import print_section

import rasterio


def _raster_extra_meta(path: Path) -> dict:
    """Read basic raster metadata for the manifest."""
    try:
        with rasterio.open(path) as src:
            b = src.bounds
            return {
                "crs":    str(src.crs),
                "bounds": [b.left, b.bottom, b.right, b.top],
                "width":  src.width,
                "height": src.height,
                "pixel_size": abs(src.transform.a),
            }
    except Exception:
        return {}


def do_clip_canopy(county_name: str, force: bool) -> None:
    print_section(f"Clip canopy raster -> {county_name}")

    if not CANOPY_RASTER_PATH.exists():
        print(
            f"\nStatewide canopy raster not found: {CANOPY_RASTER_PATH}\n"
            "\nTo get a canopy raster, choose one of:\n"
            f"  A) python backend/download_data.py --county \"{county_name}\" --canopy-raster --pixel-size 30\n"
            "  B) Manually download the raster from the Maryland iMAP portal.\n"
            "     See docs/datasets.md for instructions.\n"
            f"\nExpected statewide path: {CANOPY_RASTER_PATH}",
            file=sys.stderr,
        )
        sys.exit(1)

    out_path = get_county_canopy_path(county_name)
    clip_canopy_to_county(county_name, force=force)

    extra = _raster_extra_meta(out_path)
    extra["input_path"] = str(CANOPY_RASTER_PATH)
    update_manifest_raster(
        key=f"{county_name}/canopy_raster",
        output_path=out_path,
        source=f"clipped from statewide raster: {CANOPY_RASTER_PATH.name}",
        scope="county",
        county=county_name,
        extra=extra,
    )
    print(f"\n  Manifest updated for {county_name}/canopy_raster")


def do_clip_landcover(county_name: str, force: bool) -> None:
    print_section(f"Clip landcover raster -> {county_name}")

    if not LANDCOVER_RASTER_PATH.exists():
        print(
            f"\nStatewide landcover raster not found: {LANDCOVER_RASTER_PATH}\n"
            "\nAutomatic Chesapeake Bay LULC download is not implemented yet.\n"
            "\nManually download or clip the raster and save it here:\n"
            f"  data/raw/counties/{county_name}/landcover.tif\n"
            "\nOr download the statewide raster here:\n"
            f"  {LANDCOVER_RASTER_PATH}\n"
            "\nSee docs/datasets.md for instructions.",
            file=sys.stderr,
        )
        sys.exit(1)

    out_path = get_county_landcover_path(county_name)
    clip_landcover_to_county(county_name, force=force)

    extra = _raster_extra_meta(out_path)
    extra["input_path"] = str(LANDCOVER_RASTER_PATH)
    update_manifest_raster(
        key=f"{county_name}/landcover_raster",
        output_path=out_path,
        source=f"clipped from statewide raster: {LANDCOVER_RASTER_PATH.name}",
        scope="county",
        county=county_name,
        extra=extra,
    )
    print(f"\n  Manifest updated for {county_name}/landcover_raster")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Clip statewide rasters to a county boundary.\n"
            "Requires statewide rasters to already exist locally."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python backend/preprocess_rasters.py --county Frederick --clip-canopy
  python backend/preprocess_rasters.py --county Frederick --clip-landcover
  python backend/preprocess_rasters.py --county Frederick --all
  python backend/preprocess_rasters.py --county Frederick --all --force
  python backend/preprocess_rasters.py --county "Prince George's" --all
""",
    )
    parser.add_argument("--county", required=True, metavar="NAME",
                        help="County name (quote multi-word names).")
    parser.add_argument("--clip-canopy", action="store_true",
                        help="Clip statewide canopy raster to the county.")
    parser.add_argument("--clip-landcover", action="store_true",
                        help="Clip statewide LULC raster to the county.")
    parser.add_argument("--all", action="store_true",
                        help="Clip both canopy and landcover.")
    parser.add_argument("--force", action="store_true",
                        help="Overwrite existing county rasters.")

    args = parser.parse_args()

    if not any([args.clip_canopy, args.clip_landcover, args.all]):
        parser.print_help()
        sys.exit(0)

    county = args.county

    if args.clip_canopy or args.all:
        do_clip_canopy(county, force=args.force)

    if args.clip_landcover or args.all:
        do_clip_landcover(county, force=args.force)

    print(
        f"\nPreprocessing complete for {county}.\n"
        f"  Inspect rasters: python backend/inspect_rasters.py --county \"{county}\"\n"
        f"  Run pipeline   : python backend/run_county_pipeline.py \"{county}\""
    )


if __name__ == "__main__":
    main()
