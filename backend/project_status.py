"""
TreePrioritize Maryland — Project Status

Summarizes the current state of raw data, processed outputs, and frontend sync.
Does not modify any files.

Usage
-----
python backend/project_status.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.src.config import (
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
    COUNTIES_PROCESSED_DIR,
    STATEWIDE_PROCESSED_DIR,
    FRONTEND_PROCESSED_DIR,
    COUNTY_BOUNDARIES_PATH,
    CANOPY_RASTER_PATH,
    LANDCOVER_RASTER_PATH,
    REQUIRED_FOR_SCORING,
    OPTIONAL_DATASETS,
    IMPERVIOUS_LULC_CLASSES,
    PLANTABLE_LULC_CLASSES,
    TREE_CANOPY_LULC_CLASSES,
    get_county_canopy_path,
    get_county_landcover_path,
)


def _ok(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 0 if path.exists() else False


def _row(label: str, path: Path, optional: bool = False) -> str:
    check = _ok(path)
    icon  = "[✓]" if check else "[ ]"
    tag   = " (optional)" if optional else ""
    note  = "" if check else "  ← NOT FOUND"
    return f"  {icon} {label}{tag}{note}"


def _section(title: str) -> None:
    print(f"\n{title}")
    print("  " + "-" * (len(title) - 2))


def main() -> None:
    print("=" * 62)
    print("  TreePrioritize Maryland — Project Status")
    print("=" * 62)

    # ------------------------------------------------------------------ #
    # 1. Raw data
    # ------------------------------------------------------------------ #
    _section("Raw data:")
    print(_row("County boundaries",   COUNTY_BOUNDARIES_PATH))
    print(_row("Streams",             REQUIRED_FOR_SCORING["streams"]))
    print(_row("Roads",               REQUIRED_FOR_SCORING["roads"]))
    print(_row("Schools",             REQUIRED_FOR_SCORING["schools"]))
    print(_row("Parks",               REQUIRED_FOR_SCORING["parks"]))
    print(_row("Canopy raster",       CANOPY_RASTER_PATH,        optional=False))
    print(_row("Land cover raster",   LANDCOVER_RASTER_PATH,     optional=False))
    print(_row("Parcels",             OPTIONAL_DATASETS["parcels"], optional=True))
    print(_row("Soils",               OPTIONAL_DATASETS["soils"],   optional=True))

    # ------------------------------------------------------------------ #
    # 2. Rasters
    # ------------------------------------------------------------------ #
    _section("Rasters:")
    print(_row("Statewide canopy raster",    CANOPY_RASTER_PATH))
    print(_row("Statewide landcover raster", LANDCOVER_RASTER_PATH))
    canopy_catalog = OPTIONAL_DATASETS.get("canopy_catalog", RAW_DATA_DIR / "canopy" / "canopy_catalog.json")
    print(_row("Canopy ImageServer catalog", canopy_catalog, optional=True))

    lulc_ok = bool(IMPERVIOUS_LULC_CLASSES and PLANTABLE_LULC_CLASSES and TREE_CANOPY_LULC_CLASSES)
    print(f"  {'[✓]' if lulc_ok else '[ ]'} LULC class codes configured{'  ← NOT CONFIGURED' if not lulc_ok else ''}")

    # ------------------------------------------------------------------ #
    # 3. County-specific raw data (if any downloaded)
    # ------------------------------------------------------------------ #
    county_raw_dir = RAW_DATA_DIR / "counties"
    if county_raw_dir.exists():
        county_folders = [d for d in county_raw_dir.iterdir() if d.is_dir()]
        if county_folders:
            _section("County raw data cache:")
            for cf in sorted(county_folders):
                geojson_files = list(cf.glob("*.geojson"))
                raster_files  = list(cf.glob("*.tif"))
                icon  = "[✓]" if geojson_files or raster_files else "[ ]"
                raster_note = f" + {len(raster_files)} raster(s)" if raster_files else ""
                print(f"  {icon} {cf.name}  ({len(geojson_files)} vector(s){raster_note})")

    # ------------------------------------------------------------------ #
    # 4. Processed outputs
    # ------------------------------------------------------------------ #
    _section("Processed outputs:")
    statewide_geojson = STATEWIDE_PROCESSED_DIR / "county_summary.geojson"
    print(_row("Statewide county summary", statewide_geojson))

    if COUNTIES_PROCESSED_DIR.exists():
        county_dirs = [d for d in COUNTIES_PROCESSED_DIR.iterdir() if d.is_dir()]
        if county_dirs:
            for cd in sorted(county_dirs):
                scored = cd / "scored_sites.geojson"
                top    = cd / "top_sites.csv"
                icon   = "[✓]" if scored.exists() else "[ ]"
                extra  = " + top_sites.csv" if top.exists() else ""
                print(f"  {icon} {cd.name} scored sites{extra}")
        else:
            print("  [ ] No county outputs yet")
    else:
        print("  [ ] No county outputs yet")

    # ------------------------------------------------------------------ #
    # 5. Frontend sync
    # ------------------------------------------------------------------ #
    _section("Frontend sync:")
    fe_statewide = FRONTEND_PROCESSED_DIR / "statewide" / "county_summary.geojson"
    print(_row("Statewide files synced", fe_statewide))

    fe_counties = FRONTEND_PROCESSED_DIR / "counties"
    if fe_counties.exists():
        synced = [d for d in fe_counties.iterdir() if d.is_dir()]
        for sd in sorted(synced):
            fe_scored = sd / "scored_sites.geojson"
            icon = "[✓]" if fe_scored.exists() else "[ ]"
            print(f"  {icon} {sd.name} synced to frontend")
    else:
        print("  [ ] No county data synced to frontend")

    # ------------------------------------------------------------------ #
    # 6. Configuration
    # ------------------------------------------------------------------ #
    _section("Configuration:")
    frontend_pkg = Path(__file__).resolve().parents[1] / "frontend" / "package.json"
    node_modules = Path(__file__).resolve().parents[1] / "frontend" / "node_modules"
    print(f"  {'[✓]' if frontend_pkg.exists() else '[ ]'} frontend/package.json")
    print(f"  {'[✓]' if node_modules.exists() else '[ ]'} frontend/node_modules installed")

    # ------------------------------------------------------------------ #
    # 7. Suggested next steps
    # ------------------------------------------------------------------ #
    print("\nSuggested next steps:")
    steps = []

    missing_vectors = not all(
        _ok(REQUIRED_FOR_SCORING[k]) for k in ("streams", "roads", "schools", "parks")
    )
    if not _ok(COUNTY_BOUNDARIES_PATH):
        steps.append("  python backend/download_data.py --counties")
    if missing_vectors:
        steps.append("  python backend/download_data.py --vectors")
    if not _ok(canopy_catalog):
        steps.append("  python backend/download_data.py --canopy-catalog")

    # Canopy raster: county-specific or statewide
    if not _ok(CANOPY_RASTER_PATH):
        steps.append("  python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30")
        steps.append("  (or manually place statewide GeoTIFF at data/raw/canopy/maryland_canopy.tif)")
    if not _ok(LANDCOVER_RASTER_PATH):
        steps.append("  (manual) Download LULC raster → data/raw/landcover/chesapeake_lulc.tif")
        steps.append("  (see docs/datasets.md for Chesapeake Conservancy download link)")

    if _ok(LANDCOVER_RASTER_PATH) and not lulc_ok:
        steps.append("  python backend/inspect_rasters.py --landcover")
        steps.append("  Edit backend/src/config.py — fill in LULC class code lists")

    if _ok(CANOPY_RASTER_PATH) and _ok(LANDCOVER_RASTER_PATH):
        steps.append("  python backend/validate_data.py --scoring")

    if not _ok(statewide_geojson):
        steps.append("  python backend/run_statewide_pipeline.py")

    if _ok(statewide_geojson) and not list(COUNTIES_PROCESSED_DIR.glob("*/scored_sites.geojson") if COUNTIES_PROCESSED_DIR.exists() else []):
        steps.append("  python backend/run_county_pipeline.py Frederick --grid-size 250")

    if not node_modules.exists():
        steps.append("  cd frontend && npm install")
    steps.append("  cd frontend && npm run dev")

    if steps:
        for s in steps:
            print(s)
    else:
        print("  Everything looks good! Run: cd frontend && npm run dev")

    print()


if __name__ == "__main__":
    main()
