"""
Validate datasets, configuration, and frontend sync for TreePrioritize Maryland.

Usage
-----
python backend/validate_data.py --quick
python backend/validate_data.py --api-cache
python backend/validate_data.py --scoring
python backend/validate_data.py --frontend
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
    CANOPY_RASTER_PATH,
    LANDCOVER_RASTER_PATH,
    STATEWIDE_PROCESSED_DIR,
    COUNTIES_PROCESSED_DIR,
    FRONTEND_PROCESSED_DIR,
    get_county_raw_path,
    get_county_canopy_path,
    get_county_landcover_path,
    LARGE_COUNTY_LAYERS,
    COUNTY_DOWNLOADABLE_LAYERS,
)
from backend.src.utils import print_section


# ─────────────────────────────────────────────────────────── helpers ──────

def _check(label: str, path: Path, required: bool) -> bool:
    exists = path.exists()
    size_ok = path.stat().st_size > 0 if exists else False
    if not exists:
        tag = "[MISSING - REQUIRED]" if required else "[MISSING - optional]"
    elif not size_ok:
        tag = "[EMPTY FILE]"
    else:
        tag = "[OK]"
    print(f"  {tag:26s}  {path.name}  ({path})")
    return exists and size_ok


def _try_open_geojson(path: Path) -> bool:
    """Try to open a GeoJSON with GeoPandas. Returns True if readable."""
    try:
        import geopandas as gpd
        gdf = gpd.read_file(path)
        print(f"    -> {len(gdf):,} features loaded")
        return True
    except Exception as exc:
        print(f"    [ERROR] Cannot open with GeoPandas: {exc}")
        return False


def _try_open_raster(path: Path) -> bool:
    """Try to open a raster with Rasterio. Returns True if readable."""
    try:
        import rasterio
        with rasterio.open(path) as src:
            print(f"    -> {src.width}x{src.height}px, CRS={src.crs}, bands={src.count}")
        return True
    except Exception as exc:
        print(f"    [ERROR] Cannot open with Rasterio: {exc}")
        return False


# ─────────────────────────────────────────────────────────── checks ───────

def check_quick() -> bool:
    """Check folder structure and key configuration only."""
    print_section("Quick check — folder structure and configuration")
    ok = True

    print("\nDirectory structure:")
    dirs = [
        RAW_DATA_DIR,
        RAW_DATA_DIR / "maryland_counties",
        RAW_DATA_DIR / "streams",
        RAW_DATA_DIR / "roads",
        RAW_DATA_DIR / "schools",
        RAW_DATA_DIR / "parks",
        RAW_DATA_DIR / "canopy",
        RAW_DATA_DIR / "landcover",
        STATEWIDE_PROCESSED_DIR,
        COUNTIES_PROCESSED_DIR,
    ]
    for d in dirs:
        icon = "[✓]" if d.exists() else "[ ]"
        print(f"  {icon}  {d}")
        if not d.exists():
            ok = False

    print("\nConfiguration:")
    from backend.src.config import (
        IMPERVIOUS_LULC_CLASSES, PLANTABLE_LULC_CLASSES,
        TREE_CANOPY_LULC_CLASSES, WATER_LULC_CLASSES,
    )
    cfg = {
        "IMPERVIOUS_LULC_CLASSES":  IMPERVIOUS_LULC_CLASSES,
        "PLANTABLE_LULC_CLASSES":   PLANTABLE_LULC_CLASSES,
        "TREE_CANOPY_LULC_CLASSES": TREE_CANOPY_LULC_CLASSES,
        "WATER_LULC_CLASSES":       WATER_LULC_CLASSES,
    }
    for name, classes in cfg.items():
        icon = "[✓]" if classes else "[EMPTY]"
        print(f"  {icon}  {name} = {classes if classes else '← NOT CONFIGURED'}")
        if not classes:
            ok = False

    return ok


def check_api_cache(deep: bool = False) -> bool:
    """Check statewide API-downloaded vector files."""
    print_section("API cache check — required vector layers")
    ok = True

    print("\nRequired vector layers (statewide):")
    for label, path in REQUIRED_VECTORS.items():
        exists = _check(label, path, required=True)
        if not exists:
            ok = False
            print(f"    Fix: python backend/download_data.py --vectors")
        elif deep:
            _try_open_geojson(path)

    print("\nCanopy catalog (optional metadata):")
    _check("canopy_catalog", OPTIONAL_DATASETS["canopy_catalog"], required=False)

    return ok


def check_full(deep: bool = False) -> bool:
    """Check all files required for scoring (includes rasters)."""
    print_section("Full scoring requirements check")
    ok = True

    print("\nRequired for scoring:")
    for label, path in REQUIRED_FOR_SCORING.items():
        exists = _check(label, path, required=True)
        if not exists:
            ok = False
            instr = MANUAL_DOWNLOAD_INSTRUCTIONS.get(label)
            if instr:
                print()
                for line in instr.strip().splitlines():
                    print(f"    {line}")
                print()
        elif deep:
            if str(path).endswith(".geojson"):
                _try_open_geojson(path)
            elif str(path).endswith(".tif"):
                _try_open_raster(path)

    return ok


def check_lulc_config() -> bool:
    """Verify LULC class code lists are configured in config.py."""
    print_section("LULC class code configuration")

    from backend.src.config import (
        IMPERVIOUS_LULC_CLASSES, PLANTABLE_LULC_CLASSES,
        NOT_PLANTABLE_LULC_CLASSES, TREE_CANOPY_LULC_CLASSES, WATER_LULC_CLASSES,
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
    """Check optional statewide datasets."""
    print_section("Optional statewide datasets")
    for label in ["parcels", "soils"]:
        path = OPTIONAL_DATASETS[label]
        if not _check(label, path, required=False):
            print(f"    Fix: python backend/download_data.py --all --include-large")
    return True


def check_county(county_name: str, check_optional_layers: bool = False) -> bool:
    """Check county-specific cached files and processed outputs."""
    print_section(f"County check: {county_name}")
    ok = True

    print("\nCounty boundaries:")
    if not _check("county_boundaries", COUNTY_BOUNDARIES_PATH, required=True):
        print(
            "    Fix: python backend/download_data.py --counties"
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
            print(f"  [STATEWIDE FALLBACK]       {key}")
            print(
                f"    Statewide {key} found — pipeline will clip to {county_name}.\n"
                f"    Faster: python backend/download_data.py "
                f"--county \"{county_name}\" --county-layers --skip-large"
            )
        else:
            _check(key, county_path, required=True)
            print(
                f"    Fix: python backend/download_data.py "
                f"--county \"{county_name}\" --county-layers"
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

    # Check processed outputs
    from backend.src.config import safe_county_folder
    safe = safe_county_folder(county_name)
    out_dir = COUNTIES_PROCESSED_DIR / safe

    print(f"\nProcessed outputs:")
    for fname in ["candidate_grid.geojson", "scored_sites.geojson", "top_sites.csv", "metadata.json", "summary.json"]:
        required = fname in ("scored_sites.geojson", "top_sites.csv")
        path = out_dir / fname
        if not _check(fname, path, required=required) and required:
            print(
                f"    Fix: python backend/run_county_pipeline.py \"{county_name}\""
            )

    return ok


def check_rasters(county_name: str = None, deep: bool = False) -> bool:
    """Check canopy and landcover raster availability.

    For county checks: county-specific raster is valid even if statewide is missing.
    """
    print_section("Raster check")
    ok = True

    print("\nStatewide rasters:")
    canopy_sw_ok   = _check("Statewide canopy",   CANOPY_RASTER_PATH,   required=False)
    landcover_sw_ok = _check("Statewide landcover", LANDCOVER_RASTER_PATH, required=False)

    if canopy_sw_ok and deep:
        _try_open_raster(CANOPY_RASTER_PATH)
    if landcover_sw_ok and deep:
        _try_open_raster(LANDCOVER_RASTER_PATH)

    if county_name:
        print(f"\nCounty-specific rasters ({county_name}):")
        county_canopy    = get_county_canopy_path(county_name)
        county_landcover = get_county_landcover_path(county_name)

        canopy_cty_ok   = _check(f"{county_name} canopy",   county_canopy,   required=False)
        landcover_cty_ok = _check(f"{county_name} landcover", county_landcover, required=False)

        if canopy_cty_ok and deep:
            _try_open_raster(county_canopy)
        if landcover_cty_ok and deep:
            _try_open_raster(county_landcover)

        # For county scoring, at least one canopy and one landcover must exist
        canopy_avail   = canopy_cty_ok or canopy_sw_ok
        landcover_avail = landcover_cty_ok or landcover_sw_ok

        print()
        if not canopy_avail:
            print(
                f"  [MISSING]  No canopy raster available for '{county_name}'.\n"
                f"  Fix A: python backend/download_data.py --county \"{county_name}\" --canopy-raster --pixel-size 30\n"
                f"  Fix B: python backend/preprocess_rasters.py --county \"{county_name}\" --clip-canopy"
            )
            ok = False
        else:
            src = county_canopy if canopy_cty_ok else CANOPY_RASTER_PATH
            print(f"  [OK]  Canopy available for county scoring: {src.name}")

        if not landcover_avail:
            print(
                f"  [MISSING]  No landcover raster available for '{county_name}'.\n"
                f"  Fix: python backend/preprocess_rasters.py --county \"{county_name}\" --clip-landcover"
            )
            ok = False
        else:
            src = county_landcover if landcover_cty_ok else LANDCOVER_RASTER_PATH
            print(f"  [OK]  Landcover available for county scoring: {src.name}")

        # Check county overlap
        if canopy_avail:
            src_path = county_canopy if canopy_cty_ok else CANOPY_RASTER_PATH
            print(f"\n  Tip: run  python backend/inspect_rasters.py --county \"{county_name}\"")
            print( "       to verify overlap and review LULC class codes.")
    else:
        # Statewide check — both required
        if not canopy_sw_ok:
            print(
                "\n  [MISSING] Statewide canopy required for statewide pipeline.\n"
                "  Fix: download manually — see docs/datasets.md"
            )
            ok = False
        if not landcover_sw_ok:
            print(
                "\n  [MISSING] Statewide landcover required for statewide pipeline.\n"
                "  Fix: download manually — see docs/datasets.md"
            )
            ok = False

    print("\nLULC class configuration:")
    from backend.src.config import (
        IMPERVIOUS_LULC_CLASSES, PLANTABLE_LULC_CLASSES,
        TREE_CANOPY_LULC_CLASSES, WATER_LULC_CLASSES,
    )
    lulc_ok = bool(IMPERVIOUS_LULC_CLASSES and PLANTABLE_LULC_CLASSES and TREE_CANOPY_LULC_CLASSES)
    icon = "[OK]" if lulc_ok else "[EMPTY]"
    print(f"  {icon}  LULC class codes configured in config.py")
    if not lulc_ok:
        print(
            "\n  Land cover class codes are not configured.\n"
            "\n  Run:\n"
            "    python backend/inspect_rasters.py --landcover\n"
            "\n  Then update backend/src/config.py:\n"
            "    IMPERVIOUS_LULC_CLASSES = [...]\n"
            "    PLANTABLE_LULC_CLASSES = [...]\n"
            "    NOT_PLANTABLE_LULC_CLASSES = [...]\n"
            "    TREE_CANOPY_LULC_CLASSES = [...]\n"
            "    WATER_LULC_CLASSES = [...]\n"
            "\n  These class codes depend on the exact Chesapeake Bay LULC raster version.\n"
            "  Do not guess. Inspect raster values and use dataset documentation."
        )
        ok = False

    return ok


def check_frontend() -> bool:
    """Check that frontend processed files and package setup are in order."""
    print_section("Frontend check")
    ok = True

    project_root = Path(__file__).resolve().parents[1]
    frontend_dir = project_root / "frontend"

    print("\nFrontend setup:")
    pkg = frontend_dir / "package.json"
    modules = frontend_dir / "node_modules"
    _check("package.json", pkg, required=True)
    if not modules.exists():
        print(f"  [MISSING - REQUIRED]        node_modules/")
        print("    Fix: cd frontend && npm install")
        ok = False
    else:
        print(f"  [OK]                        node_modules/ (installed)")

    print("\nFrontend processed files (statewide):")
    fe_statewide = FRONTEND_PROCESSED_DIR / "statewide"
    for fname in ["county_summary.geojson", "county_summary.csv", "summary.json", "top_counties.csv"]:
        required = fname in ("county_summary.geojson",)
        path = fe_statewide / fname
        if not _check(fname, path, required=required) and required:
            print("    Fix: python backend/run_statewide_pipeline.py")
            ok = False

    fe_counties = FRONTEND_PROCESSED_DIR / "counties"
    if fe_counties.exists():
        county_dirs = [d for d in fe_counties.iterdir() if d.is_dir()]
        if county_dirs:
            print(f"\nFrontend processed files (counties — {len(county_dirs)} found):")
            for cd in sorted(county_dirs):
                scored = cd / "scored_sites.geojson"
                top    = cd / "top_sites.csv"
                all_ok = scored.exists() and top.exists()
                icon   = "[✓]" if all_ok else "[ ]"
                print(f"  {icon}  {cd.name}  (scored_sites + top_sites)")

    return ok


# ─────────────────────────────────────────────────────────── main ─────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate datasets, config, and frontend sync.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--quick",    action="store_true", help="Check folder structure and key config.")
    parser.add_argument("--api-cache", action="store_true", help="Check statewide API-downloaded vector files.")
    parser.add_argument("--scoring",  action="store_true", help="Check all scoring inputs + LULC config.")
    parser.add_argument("--rasters",  action="store_true", help="Check raster availability and LULC config.")
    parser.add_argument("--frontend", action="store_true", help="Check frontend files and npm setup.")
    parser.add_argument("--optional", action="store_true", help="Also check optional datasets.")
    parser.add_argument("--county",   type=str, metavar="NAME", help="Check county-specific data.")
    parser.add_argument("--deep",     action="store_true", help="Try to open files (slower but thorough).")

    args = parser.parse_args()

    if not any([args.quick, args.api_cache, args.scoring, args.rasters, args.frontend, args.optional, args.county]):
        parser.print_help()
        sys.exit(0)

    all_ok = True

    if args.quick:
        if not check_quick():
            all_ok = False

    if args.api_cache:
        if not check_api_cache(deep=args.deep):
            all_ok = False

    if args.scoring:
        if not check_full(deep=args.deep):
            all_ok = False
        if not check_lulc_config():
            all_ok = False

    if args.rasters:
        county_name = args.county if args.county else None
        if not check_rasters(county_name=county_name, deep=args.deep):
            all_ok = False

    if args.optional and not args.county:
        check_optional()

    if args.frontend:
        if not check_frontend():
            all_ok = False

    if args.county:
        if not check_county(args.county, check_optional_layers=args.optional):
            all_ok = False
        if not args.rasters:
            # Always include a brief raster check when validating a specific county
            check_rasters(county_name=args.county, deep=args.deep)

    if not all_ok:
        print(
            "\nSome required files or configurations are missing. See messages above.",
            file=sys.stderr,
        )
        sys.exit(1)
    else:
        print("\nAll checked files and configurations are present.")


if __name__ == "__main__":
    main()
