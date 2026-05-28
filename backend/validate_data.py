"""
Validate that required and optional datasets are present and configured correctly.

Usage
-----
python backend/validate_data.py --api-cache
python backend/validate_data.py --full
python backend/validate_data.py --scoring
python backend/validate_data.py --optional
python backend/validate_data.py --county Frederick
python backend/validate_data.py --county Frederick --optional
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.src.config import (
    REQUIRED_FOR_SCORING,
    REQUIRED_VECTORS,
    OPTIONAL_DATASETS,
    MANUAL_DOWNLOAD_INSTRUCTIONS,
    RAW_DATA_DIR,
    COUNTY_BOUNDARIES_PATH,
    get_county_raw_path,
    LARGE_COUNTY_LAYERS,
    COUNTY_DOWNLOADABLE_LAYERS,
)
from backend.src.utils import print_section


def _check(label: str, path: Path, required: bool) -> bool:
    exists = path.exists()
    tag = "[OK]" if exists else ("[MISSING - REQUIRED]" if required else "[MISSING - optional]")
    print(f"  {tag:26s}  {path}")
    return exists


def check_api_cache() -> bool:
    print_section("API cache check")
    ok = True

    print("\nRequired vector layers (statewide):")
    for label, path in REQUIRED_VECTORS.items():
        if not _check(label, path, required=True):
            ok = False
            print(f"    Fix: python backend/download_data.py --vectors")

    print("\nCanopy catalog (optional metadata):")
    _check("canopy_catalog", OPTIONAL_DATASETS["canopy_catalog"], required=False)

    return ok


def check_full() -> bool:
    print_section("Full scoring requirements check")
    ok = True

    print("\nRequired for scoring:")
    for label, path in REQUIRED_FOR_SCORING.items():
        if not _check(label, path, required=True):
            ok = False
            instr = MANUAL_DOWNLOAD_INSTRUCTIONS.get(label)
            if instr:
                print()
                for line in instr.strip().splitlines():
                    print(f"    {line}")
                print()

    return ok


def check_lulc_config() -> bool:
    """Check that LULC class code lists are configured in config.py."""
    print_section("LULC class code configuration")

    from backend.src.config import (
        IMPERVIOUS_LULC_CLASSES,
        PLANTABLE_LULC_CLASSES,
        NOT_PLANTABLE_LULC_CLASSES,
        TREE_CANOPY_LULC_CLASSES,
        WATER_LULC_CLASSES,
    )

    checks = {
        "IMPERVIOUS_LULC_CLASSES":    IMPERVIOUS_LULC_CLASSES,
        "PLANTABLE_LULC_CLASSES":     PLANTABLE_LULC_CLASSES,
        "NOT_PLANTABLE_LULC_CLASSES": NOT_PLANTABLE_LULC_CLASSES,
        "TREE_CANOPY_LULC_CLASSES":   TREE_CANOPY_LULC_CLASSES,
        "WATER_LULC_CLASSES":         WATER_LULC_CLASSES,
    }

    ok = True
    print()
    for name, classes in checks.items():
        if classes:
            print(f"  [OK]  {name} = {classes}")
        else:
            print(f"  [EMPTY]  {name} — update in backend/src/config.py")
            ok = False

    if not ok:
        print(
            "\n  Open backend/src/config.py and fill in the LULC class code lists.\n"
            "  Reference values for the Chesapeake Bay 1m LULC raster are in the\n"
            "  comments above each list in config.py."
        )

    return ok


def check_optional() -> bool:
    print_section("Optional statewide datasets check")
    for label in ["parcels", "soils"]:
        path = OPTIONAL_DATASETS[label]
        if not _check(label, path, required=False):
            print(f"    Fix: python backend/download_data.py --all --include-large")
    return True


def check_county(county_name: str, check_optional_layers: bool = False) -> bool:
    print_section(f"County data check: {county_name}")
    ok = True

    print("\nCounty boundaries:")
    if not _check("county_boundaries", COUNTY_BOUNDARIES_PATH, required=True):
        print(
            "    Fix: python backend/download_data.py --counties\n"
            "    or download manually from Maryland iMAP."
        )
        return False

    required_layers = [k for k in COUNTY_DOWNLOADABLE_LAYERS if k not in LARGE_COUNTY_LAYERS]
    optional_layers = LARGE_COUNTY_LAYERS

    print(f"\nRequired county layers:")
    for key in required_layers:
        county_path    = get_county_raw_path(county_name, key)
        statewide_path = REQUIRED_FOR_SCORING.get(key)
        exists_county    = county_path.exists()
        exists_statewide = statewide_path is not None and statewide_path.exists()

        if exists_county:
            _check(key, county_path, required=True)
        elif exists_statewide:
            tag = "[STATEWIDE FALLBACK]"
            print(f"  {tag:26s}  {county_path}")
            print(
                f"    County-specific {key} missing; pipeline will use statewide fallback.\n"
                f"    To download county-specific: "
                f"python backend/download_data.py --county \"{county_name}\" --county-layers --skip-large"
            )
        else:
            _check(key, county_path, required=True)
            print(
                f"    Neither county-specific nor statewide {key} found.\n"
                f"    Fix: python backend/download_data.py --county \"{county_name}\" --county-layers"
            )
            ok = False

    if check_optional_layers:
        print(f"\nOptional county layers (parcels, soils):")
        for key in optional_layers:
            county_path = get_county_raw_path(county_name, key)
            if not _check(key, county_path, required=False):
                print(
                    f"    Fix: python backend/download_data.py "
                    f"--county \"{county_name}\" --large-county-layers"
                )

    return ok


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate required datasets and configuration.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--api-cache", action="store_true",
                        help="Check statewide API-downloaded vector files.")
    parser.add_argument("--full", action="store_true",
                        help="Check all files required for scoring (includes rasters).")
    parser.add_argument("--scoring", action="store_true",
                        help="Full check + verify LULC class codes are configured.")
    parser.add_argument("--optional", action="store_true",
                        help="Also check optional datasets (parcels, soils).")
    parser.add_argument("--county", type=str, metavar="NAME",
                        help="Check county-specific cached data for a named county.")

    args = parser.parse_args()

    if not any([args.api_cache, args.full, args.scoring, args.optional, args.county]):
        parser.print_help()
        sys.exit(0)

    all_ok = True

    if args.api_cache:
        if not check_api_cache():
            all_ok = False

    if args.full:
        if not check_full():
            all_ok = False

    if args.scoring:
        if not check_full():
            all_ok = False
        if not check_lulc_config():
            all_ok = False

    if args.optional and not args.county:
        check_optional()

    if args.county:
        if not check_county(args.county, check_optional_layers=args.optional):
            all_ok = False

    if not all_ok:
        print(
            "\nSome required files or configurations are missing. "
            "See messages above.",
            file=sys.stderr,
        )
        sys.exit(1)
    else:
        print("\nAll checked files and configurations are present.")


if __name__ == "__main__":
    main()
