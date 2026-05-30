"""
Inspect raster files without loading them fully into memory.

Shows CRS, bounds, pixel size, band count, data type, nodata, sampled
value range, and whether the raster overlaps a given county.

For landcover rasters, also shows a sample of unique class values to help
configure LULC class codes in backend/src/config.py.

Usage
-----
python backend/inspect_rasters.py --canopy
python backend/inspect_rasters.py --landcover
python backend/inspect_rasters.py --county Frederick
python backend/inspect_rasters.py --county Frederick --canopy
python backend/inspect_rasters.py --county Frederick --landcover
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import rasterio
import rasterio.windows

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.src.config import (
    CANOPY_RASTER_PATH,
    LANDCOVER_RASTER_PATH,
    get_county_canopy_path,
    get_county_landcover_path,
    COUNTY_BOUNDARIES_PATH,
    IMPERVIOUS_LULC_CLASSES,
    PLANTABLE_LULC_CLASSES,
    NOT_PLANTABLE_LULC_CLASSES,
    TREE_CANOPY_LULC_CLASSES,
    WATER_LULC_CLASSES,
)


# ---------------------------------------------------------------------------
# Raster inspection helpers
# ---------------------------------------------------------------------------

def _sample_values(src: rasterio.DatasetReader, sample_fraction: float = 0.05):
    """Read a windowed sample of band 1 without loading the full raster.

    Uses a centred window covering approximately sample_fraction of the image.
    Returns a 1-D numpy array of non-nodata values.
    """
    band_count  = src.count
    full_width  = src.width
    full_height = src.height

    sample_w = max(1, int(full_width  * sample_fraction))
    sample_h = max(1, int(full_height * sample_fraction))

    col_off = (full_width  - sample_w) // 2
    row_off = (full_height - sample_h) // 2

    window = rasterio.windows.Window(col_off, row_off, sample_w, sample_h)
    data   = src.read(1, window=window)
    flat   = data.flatten().astype("float64")

    nodata = src.nodata
    if nodata is not None:
        flat = flat[flat != nodata]

    return flat


def _county_bounds_wgs84(county_name: str):
    """Return (minx, miny, maxx, maxy) of a county in WGS84."""
    if not COUNTY_BOUNDARIES_PATH.exists():
        return None

    import geopandas as gpd
    from backend.src.county_utils import find_county

    try:
        counties = gpd.read_file(COUNTY_BOUNDARIES_PATH).to_crs("EPSG:4326")
        county   = find_county(counties, county_name)
        b        = county.total_bounds
        return (b[0], b[1], b[2], b[3])
    except Exception:
        return None


def _raster_overlaps_county(raster_path: Path, county_name: str) -> bool:
    """Check if the raster bounding box overlaps the county bounding box (WGS84)."""
    county_bounds = _county_bounds_wgs84(county_name)
    if county_bounds is None:
        return False

    from rasterio.crs import CRS
    from rasterio.warp import transform_bounds

    try:
        with rasterio.open(raster_path) as src:
            rb = transform_bounds(src.crs, "EPSG:4326", *src.bounds)
    except Exception:
        return False

    # Simple bounding box overlap check
    cx1, cy1, cx2, cy2 = county_bounds
    rx1, ry1, rx2, ry2 = rb

    overlap = rx1 < cx2 and rx2 > cx1 and ry1 < cy2 and ry2 > cy1
    return overlap


def inspect_raster(
    raster_path: Path,
    label: str,
    county_name: str = None,
    is_landcover: bool = False,
) -> None:
    """Print a human-readable summary of the raster."""
    if not raster_path.exists():
        print(f"\n[{label}]")
        print(f"  NOT FOUND: {raster_path}")
        return

    print(f"\n[{label}]")
    print(f"  Path         : {raster_path}")

    try:
        with rasterio.open(raster_path) as src:
            b = src.bounds
            px = abs(src.transform.a)
            py = abs(src.transform.e)

            print(f"  CRS          : {src.crs}")
            print(f"  Bounds       : xmin={b.left:.6f}, ymin={b.bottom:.6f}, "
                  f"xmax={b.right:.6f}, ymax={b.top:.6f}")
            print(f"  Size         : {src.width} × {src.height} pixels")
            print(f"  Pixel size   : {px:.6f} × {py:.6f} (native units)")
            print(f"  Bands        : {src.count}")
            print(f"  Data type    : {src.dtypes[0]}")
            nd = src.nodata
            print(f"  NoData       : {nd}")

            print(f"  Sampling 5% of pixels for value statistics …")
            sample = _sample_values(src, sample_fraction=0.05)

            if len(sample) == 0:
                print("  Value sample : (all NoData or empty window)")
            else:
                if is_landcover:
                    unique_vals = sorted(np.unique(sample.astype("int32")).tolist())
                    display     = unique_vals[:30]
                    suffix      = f"  (+{len(unique_vals)-30} more)" if len(unique_vals) > 30 else ""
                    print(f"  Unique values: {display}{suffix}")
                    _print_lulc_comparison(unique_vals)
                else:
                    print(
                        f"  Value range  : min={sample.min():.1f}, "
                        f"max={sample.max():.1f}, "
                        f"mean={sample.mean():.1f}  "
                        f"(from {len(sample):,} sampled pixels)"
                    )

    except Exception as exc:
        print(f"  ERROR: Cannot open raster — {exc}")
        return

    if county_name:
        overlaps = _raster_overlaps_county(raster_path, county_name)
        icon     = "YES" if overlaps else "NO (check CRS or coverage area)"
        print(f"  Overlaps '{county_name}': {icon}")


def _print_lulc_comparison(unique_vals: list) -> None:
    """Compare the found unique values against the configured LULC class lists."""
    print()
    print("  LULC class configuration (backend/src/config.py):")

    configured = {
        "IMPERVIOUS_LULC_CLASSES":    IMPERVIOUS_LULC_CLASSES,
        "PLANTABLE_LULC_CLASSES":     PLANTABLE_LULC_CLASSES,
        "NOT_PLANTABLE_LULC_CLASSES": NOT_PLANTABLE_LULC_CLASSES,
        "TREE_CANOPY_LULC_CLASSES":   TREE_CANOPY_LULC_CLASSES,
        "WATER_LULC_CLASSES":         WATER_LULC_CLASSES,
    }

    unique_set = set(int(v) for v in unique_vals)
    all_configured = set()
    for vals in configured.values():
        all_configured.update(vals)

    uncovered = unique_set - all_configured - {0}  # 0 is often NoData
    for name, vals in configured.items():
        icon = "[OK]" if vals else "[EMPTY]"
        print(f"    {icon} {name} = {vals}")

    if uncovered:
        print(
            f"\n  WARNING: These raster values are not covered by any class list:\n"
            f"    {sorted(uncovered)}\n"
            f"  Check the dataset documentation and update config.py if needed."
        )
    elif all(v for v in configured.values()):
        print("\n  All raster values are accounted for in the class lists.")

    if not all(v for v in configured.values()):
        print(
            "\n  To configure missing class codes:\n"
            "    1. Review the unique values listed above.\n"
            "    2. Consult the dataset documentation (docs/datasets.md).\n"
            "    3. Update backend/src/config.py with the correct codes.\n"
            "    4. Do not guess — use the official dataset class code table."
        )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Inspect raster metadata and value ranges.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python backend/inspect_rasters.py --canopy
  python backend/inspect_rasters.py --landcover
  python backend/inspect_rasters.py --county Frederick
  python backend/inspect_rasters.py --county Frederick --canopy
  python backend/inspect_rasters.py --county Frederick --landcover
""",
    )
    parser.add_argument("--canopy",    action="store_true",
                        help="Inspect canopy raster.")
    parser.add_argument("--landcover", action="store_true",
                        help="Inspect landcover (LULC) raster.")
    parser.add_argument("--county",    type=str, metavar="NAME",
                        help="County name — checks county-specific rasters and overlap.")

    args = parser.parse_args()

    if not any([args.canopy, args.landcover, args.county]):
        parser.print_help()
        sys.exit(0)

    county = args.county

    # Decide which rasters to inspect
    show_canopy    = args.canopy or bool(county)
    show_landcover = args.landcover or bool(county)

    print("=" * 62)
    print("  TreePrioritize Maryland — Raster Inspector")
    print("=" * 62)

    if show_canopy:
        # County-specific first, then statewide
        if county:
            county_path = get_county_canopy_path(county)
            inspect_raster(
                county_path,
                label=f"County canopy ({county})",
                county_name=county,
                is_landcover=False,
            )
        inspect_raster(
            CANOPY_RASTER_PATH,
            label="Statewide canopy",
            county_name=county,
            is_landcover=False,
        )

    if show_landcover:
        if county:
            county_path = get_county_landcover_path(county)
            inspect_raster(
                county_path,
                label=f"County landcover ({county})",
                county_name=county,
                is_landcover=True,
            )
        inspect_raster(
            LANDCOVER_RASTER_PATH,
            label="Statewide landcover",
            county_name=county,
            is_landcover=True,
        )

    print()
    if show_landcover:
        print(
            "Tip: after reviewing the unique landcover values above, update:\n"
            "  backend/src/config.py  ->  IMPERVIOUS_LULC_CLASSES, PLANTABLE_LULC_CLASSES, etc."
        )


if __name__ == "__main__":
    main()
