"""
Raster preprocessing utilities: clip statewide rasters to county boundaries.

No fake rasters are ever created. If the input raster does not exist, the
function fails with a clear error message explaining what file is needed.
"""

import sys
from pathlib import Path
from typing import Optional

import rasterio
import rasterio.mask
from pyproj import Transformer

from .config import (
    ANALYSIS_CRS,
    WEB_CRS,
    CANOPY_RASTER_PATH,
    LANDCOVER_RASTER_PATH,
    COUNTY_BOUNDARIES_PATH,
    get_county_raw_dir,
)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _load_county_boundary(county_name: str):
    """Load a single county polygon from the county boundaries file.

    Returns a GeoDataFrame (single row) in WGS84.
    Raises SystemExit if the county cannot be found or boundaries are missing.
    """
    import geopandas as gpd
    from .county_utils import find_county

    if not COUNTY_BOUNDARIES_PATH.exists():
        print(
            f"\nMissing county boundaries: {COUNTY_BOUNDARIES_PATH}\n"
            "  Fix: python backend/download_data.py --counties",
            file=sys.stderr,
        )
        sys.exit(1)

    counties = gpd.read_file(COUNTY_BOUNDARIES_PATH).to_crs(WEB_CRS)
    try:
        return find_county(counties, county_name)
    except ValueError as exc:
        print(f"\n{exc}", file=sys.stderr)
        sys.exit(1)


def _reproject_boundary(county_gdf, target_crs: str):
    """Reproject county GeoDataFrame to the target CRS."""
    return county_gdf.to_crs(target_crs)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def clip_raster_to_county(
    raster_path: Path,
    county_name: str,
    output_path: Path,
    force: bool = False,
) -> Path:
    """Clip a statewide raster to a county boundary and save the result.

    Parameters
    ----------
    raster_path  : Path to the statewide input raster (.tif).
    county_name  : Display name of the Maryland county (e.g. "Frederick").
    output_path  : Where to write the clipped raster.
    force        : Overwrite output_path if it already exists.

    Returns
    -------
    Path  The output_path that was written.

    Raises
    ------
    SystemExit  If required inputs are missing (with a clear message).
    RuntimeError  If rasterio cannot open the input or write the output.
    """
    raster_path = Path(raster_path)
    output_path = Path(output_path)

    if output_path.exists() and not force:
        print(f"  Already clipped: {output_path}  (use --force to overwrite)")
        return output_path

    if not raster_path.exists():
        print(
            f"\nInput raster not found: {raster_path}\n"
            "  You must provide this raster manually.\n"
            "  See docs/datasets.md for download instructions.",
            file=sys.stderr,
        )
        sys.exit(1)

    print(f"  Loading county boundary for '{county_name}' …")
    county_gdf = _load_county_boundary(county_name)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"  Opening raster: {raster_path.name}")
    with rasterio.open(raster_path) as src:
        raster_crs = src.crs

        # Reproject county boundary to raster CRS for the mask operation
        print(f"  Reprojecting county boundary to raster CRS ({raster_crs}) …")
        county_in_raster_crs = _reproject_boundary(county_gdf, raster_crs.to_string())
        shapes = [geom.__geo_interface__ for geom in county_in_raster_crs.geometry]

        print(f"  Clipping raster …")
        clipped_data, clipped_transform = rasterio.mask.mask(
            src, shapes, crop=True, nodata=src.nodata
        )

        out_meta = src.meta.copy()
        out_meta.update({
            "driver":    "GTiff",
            "height":    clipped_data.shape[1],
            "width":     clipped_data.shape[2],
            "transform": clipped_transform,
            "compress":  "lzw",
        })

        print(f"  Writing clipped raster -> {output_path}")
        with rasterio.open(output_path, "w", **out_meta) as dst:
            dst.write(clipped_data)

    # Verify the output is readable
    try:
        with rasterio.open(output_path) as check:
            print(
                f"  Clipped raster saved: {check.width}×{check.height}px, "
                f"CRS={check.crs}"
            )
    except Exception as exc:
        output_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"Clipped raster at {output_path} cannot be opened: {exc}"
        ) from exc

    return output_path


def clip_canopy_to_county(
    county_name: str,
    force: bool = False,
    input_path: Optional[Path] = None,
) -> Path:
    """Clip the statewide canopy raster to one county.

    The output is saved to data/raw/counties/{CountyFolder}/canopy.tif.
    """
    src_path = Path(input_path) if input_path else CANOPY_RASTER_PATH
    out_dir  = get_county_raw_dir(county_name)
    out_path = out_dir / "canopy.tif"
    return clip_raster_to_county(src_path, county_name, out_path, force=force)


def clip_landcover_to_county(
    county_name: str,
    force: bool = False,
    input_path: Optional[Path] = None,
) -> Path:
    """Clip the statewide LULC raster to one county.

    The output is saved to data/raw/counties/{CountyFolder}/landcover.tif.
    """
    src_path = Path(input_path) if input_path else LANDCOVER_RASTER_PATH
    out_dir  = get_county_raw_dir(county_name)
    out_path = out_dir / "landcover.tif"
    return clip_raster_to_county(src_path, county_name, out_path, force=force)
