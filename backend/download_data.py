"""
Download and cache Maryland GIS data from ArcGIS REST APIs.

Statewide downloads
-------------------
python backend/download_data.py --vectors
python backend/download_data.py --canopy-catalog
python backend/download_data.py --counties
python backend/download_data.py --all
python backend/download_data.py --all --include-large
python backend/download_data.py --all --force

County-bounded downloads
------------------------
python backend/download_data.py --county Frederick --county-layers --skip-large
python backend/download_data.py --county Frederick --county-layers
python backend/download_data.py --county Frederick --large-county-layers
python backend/download_data.py --county "Prince George's" --large-county-layers

County raster downloads
-----------------------
python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30
python backend/download_data.py --county Frederick --canopy-raster --force
python backend/download_data.py --county Frederick --landcover-raster
"""

import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.src.config import (
    API_ENDPOINTS,
    CANOPY_IMAGESERVER_URL,
    COUNTY_BOUNDARIES_PATH,
    COUNTY_DOWNLOADABLE_LAYERS,
    LARGE_COUNTY_LAYERS,
    get_county_raw_path,
    get_county_canopy_path,
    get_county_landcover_path,
)
from backend.src.api_client import (
    download_arcgis_feature_layer,
    download_arcgis_feature_layer_by_geometry,
    query_imageserver_catalog,
    _count_cached,
)
from backend.src.county_utils import get_county_envelope_for_arcgis, clip_geojson_to_county
from backend.src.manifest import update_manifest, update_manifest_raster
from backend.src.utils import print_section


# ---------------------------------------------------------------------------
# Statewide helpers
# ---------------------------------------------------------------------------

def download_vectors(force: bool = False) -> None:
    print_section("Downloading statewide vector layers")
    for key in ["streams", "roads", "schools", "parks"]:
        ep = API_ENDPOINTS[key]
        print(f"\n[{key}]")
        try:
            count = download_arcgis_feature_layer(
                query_url=ep["query_url"],
                output_path=ep["output_path"],
                force=force,
            )
            update_manifest(key, ep["query_url"], ep["output_path"], count, scope="statewide")
        except RuntimeError as exc:
            print(f"  ERROR downloading {key}: {exc}", file=sys.stderr)
            print(f"  Skipping {key}. Re-run once the service is available.", file=sys.stderr)


def download_canopy_catalog(force: bool = False) -> None:
    print_section("Querying Canopy ImageServer catalog")
    ep = API_ENDPOINTS["canopy_imageserver"]
    try:
        query_imageserver_catalog(
            query_url=ep["query_url"],
            output_path=ep["output_path"],
            force=force,
        )
    except RuntimeError as exc:
        print(f"  ERROR: {exc}", file=sys.stderr)
        sys.exit(1)


def download_counties(force: bool = False) -> None:
    print_section("Downloading Maryland county boundaries")
    ep = API_ENDPOINTS["county_boundaries"]
    try:
        count = download_arcgis_feature_layer(
            query_url=ep["query_url"],
            output_path=ep["output_path"],
            force=force,
        )
        update_manifest("county_boundaries", ep["query_url"], ep["output_path"], count)
    except RuntimeError as exc:
        print(f"  ERROR downloading county boundaries: {exc}", file=sys.stderr)
        print(
            "\n  Manual fix: Download Maryland county boundaries from:\n"
            "    https://mdgeodata.md.gov/imap/rest/services/Boundaries/MD_PhysicalBoundaries/FeatureServer/0\n"
            "  Save to: data/raw/maryland_counties/maryland_counties.geojson",
            file=sys.stderr,
        )
        sys.exit(1)


def download_large_statewide(key: str, force: bool = False) -> None:
    ep = API_ENDPOINTS[key]
    print(f"\n[{key}] (large statewide dataset — this may take a long time)")
    try:
        count = download_arcgis_feature_layer(
            query_url=ep["query_url"],
            output_path=ep["output_path"],
            force=force,
        )
        update_manifest(key, ep["query_url"], ep["output_path"], count, scope="statewide")
    except RuntimeError as exc:
        print(f"  ERROR downloading {key}: {exc}", file=sys.stderr)


# ---------------------------------------------------------------------------
# County-bounded helpers
# ---------------------------------------------------------------------------

def _check_county_boundaries_exist() -> bool:
    """Print a clear error and return False if county boundaries are missing."""
    if not COUNTY_BOUNDARIES_PATH.exists():
        print(
            "\nCannot perform county-bounded download because county boundaries are missing.\n"
            "\nExpected:\n"
            f"  {COUNTY_BOUNDARIES_PATH}\n"
            "\nFix:\n"
            "  Download Maryland county boundaries from Maryland iMAP and place them there:\n"
            "  python backend/download_data.py --counties\n"
            "\n  Or add the ArcGIS REST endpoint to API_ENDPOINTS in backend/src/config.py.",
            file=sys.stderr,
        )
        return False
    return True


def download_layer_for_county(
    county_name: str,
    layer_key: str,
    force: bool = False,
    keep_temp: bool = False,
) -> None:
    """Download one layer clipped to a county and save it.

    Steps:
    1. Build county bounding-box envelope from the county boundaries file.
    2. Download features intersecting the envelope into a temp file.
    3. Clip the temp file precisely to the county polygon.
    4. Save final clipped file to data/raw/counties/{CountyFolder}/{layer}.geojson.
    5. Delete temp file (unless keep_temp=True).
    """
    ep = API_ENDPOINTS[layer_key]
    output_path = get_county_raw_path(county_name, layer_key)

    if output_path.exists() and not force:
        print(f"  Already cached: {output_path}  (use --force to re-download)")
        return

    print(f"\n[{county_name} / {layer_key}]")

    # Get county envelope
    try:
        envelope = get_county_envelope_for_arcgis(county_name, wkid=4326)
    except (ValueError, SystemExit) as exc:
        print(f"  ERROR getting county geometry: {exc}", file=sys.stderr)
        return

    # Download envelope-filtered data to a temp file
    temp_path = output_path.parent / f"_tmp_{layer_key}.geojson"
    try:
        download_arcgis_feature_layer_by_geometry(
            query_url=ep["query_url"],
            output_path=temp_path,
            geometry=envelope,
            geometry_type="esriGeometryEnvelope",
            in_sr=4326,
            force=True,  # always write the temp file fresh
        )
    except RuntimeError as exc:
        print(f"  ERROR downloading {layer_key} for {county_name}: {exc}", file=sys.stderr)
        if temp_path.exists():
            temp_path.unlink()
        return

    # Clip to exact county polygon
    try:
        clip_geojson_to_county(temp_path, county_name, output_path)
    except Exception as exc:
        print(f"  ERROR clipping {layer_key} to {county_name}: {exc}", file=sys.stderr)
        if temp_path.exists() and not keep_temp:
            temp_path.unlink()
        return

    # Clean up temp file
    if temp_path.exists() and not keep_temp:
        temp_path.unlink()
    elif temp_path.exists() and keep_temp:
        print(f"  Kept temp file: {temp_path}")

    # Update manifest
    count = _count_cached(output_path)
    manifest_key = f"{county_name}/{layer_key}"
    update_manifest(
        manifest_key, ep["query_url"], output_path, count,
        scope="county", county=county_name,
    )
    print(f"  Done: {output_path} ({count:,} features)")


def download_county_layers(
    county_name: str,
    layers: list,
    force: bool = False,
    keep_temp: bool = False,
) -> None:
    """Download a list of layers for one county."""
    print_section(f"County-bounded download: {county_name}")
    for layer_key in layers:
        download_layer_for_county(county_name, layer_key, force=force, keep_temp=keep_temp)


# ---------------------------------------------------------------------------
# County raster export / landcover notice
# ---------------------------------------------------------------------------

def download_canopy_raster_for_county(
    county_name: str,
    pixel_size: float = 30.0,
    force: bool = False,
) -> None:
    """Export a county-level canopy raster from the Maryland ImageServer.

    The output is saved to data/raw/counties/{CountyFolder}/canopy.tif.
    """
    import rasterio
    from backend.src.raster_api_client import (
        export_imageserver_raster,
        CANOPY_IMAGESERVER_URL as _CANOPY_URL,
    )

    print_section(f"County canopy raster export: {county_name}")
    output_path = get_county_canopy_path(county_name)

    if output_path.exists() and not force:
        print(f"  Already cached: {output_path}  (use --force to re-export)")
        return

    if not COUNTY_BOUNDARIES_PATH.exists():
        _check_county_boundaries_exist()
        return

    # Build bbox in WGS84
    try:
        envelope = get_county_envelope_for_arcgis(county_name, wkid=4326)
    except (ValueError, SystemExit) as exc:
        print(f"  ERROR getting county geometry: {exc}", file=sys.stderr)
        return

    bbox = {
        "xmin": envelope["xmin"],
        "ymin": envelope["ymin"],
        "xmax": envelope["xmax"],
        "ymax": envelope["ymax"],
    }

    try:
        export_imageserver_raster(
            service_url=CANOPY_IMAGESERVER_URL,
            output_path=output_path,
            bbox=bbox,
            bbox_sr=4326,
            image_sr=26985,
            pixel_size=pixel_size,
            export_format="tiff",
            force=force,
        )
    except RuntimeError as exc:
        print(
            f"\nCould not export canopy raster from Maryland ImageServer.\n"
            f"  Error: {exc}\n"
            "\nYou can manually download or export canopy data and save it here:\n"
            f"  {output_path}\n"
            "\nOr save the statewide canopy here and use preprocess_rasters.py:\n"
            "  data/raw/canopy/maryland_canopy.tif\n"
            "  python backend/preprocess_rasters.py "
            f"--county \"{county_name}\" --clip-canopy",
            file=sys.stderr,
        )
        return

    # Update manifest with raster metadata
    try:
        with rasterio.open(output_path) as src:
            b    = src.bounds
            meta = {
                "service_url": CANOPY_IMAGESERVER_URL,
                "pixel_size":  pixel_size,
                "crs":         str(src.crs),
                "bounds":      [b.left, b.bottom, b.right, b.top],
                "width":       src.width,
                "height":      src.height,
            }
    except Exception:
        meta = {"service_url": CANOPY_IMAGESERVER_URL, "pixel_size": pixel_size}

    update_manifest_raster(
        key=f"{county_name}/canopy_raster",
        output_path=output_path,
        source=f"Maryland Canopy Cover ImageServer exportImage",
        scope="county",
        county=county_name,
        extra=meta,
    )
    print(f"\n  Manifest updated for {county_name}/canopy_raster")


def print_landcover_raster_notice(county_name: str) -> None:
    """Print a clear message explaining that LULC auto-download is not implemented."""
    county_path = get_county_landcover_path(county_name)
    print(
        f"\nAutomatic Chesapeake Bay LULC raster download is not implemented yet.\n"
        "\nManually download or clip the land cover raster and save it here:\n"
        f"  {county_path}\n"
        "\nOr save the statewide raster here:\n"
        "  data/raw/landcover/chesapeake_lulc.tif\n"
        "\nThen clip it to the county:\n"
        f"  python backend/preprocess_rasters.py --county \"{county_name}\" --clip-landcover\n"
        "\nSee docs/datasets.md for the Chesapeake Conservancy download link."
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Download Maryland GIS data from ArcGIS REST APIs.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Statewide examples:
  python backend/download_data.py --all
  python backend/download_data.py --vectors
  python backend/download_data.py --canopy-catalog
  python backend/download_data.py --counties

County-bounded examples:
  python backend/download_data.py --county Frederick --county-layers --skip-large
  python backend/download_data.py --county Frederick --county-layers
  python backend/download_data.py --county Frederick --large-county-layers
  python backend/download_data.py --county "Prince George's" --large-county-layers

County raster examples:
  python backend/download_data.py --county Frederick --canopy-raster --pixel-size 30
  python backend/download_data.py --county Frederick --canopy-raster --force
  python backend/download_data.py --county Frederick --landcover-raster
""",
    )

    # Statewide flags
    parser.add_argument("--vectors", action="store_true",
                        help="Download statewide streams, roads, schools, parks.")
    parser.add_argument("--canopy-catalog", action="store_true",
                        help="Query canopy ImageServer catalog metadata (not the raster).")
    parser.add_argument("--counties", action="store_true",
                        help="Download Maryland county boundaries.")
    parser.add_argument("--all", action="store_true",
                        help="Download statewide vectors, canopy catalog, and county boundaries.")
    parser.add_argument("--include-large", action="store_true",
                        help="Also download large statewide datasets (parcels, soils).")

    # County-bounded vector flags
    parser.add_argument("--county", type=str, metavar="NAME",
                        help="County name for county-bounded downloads.")
    parser.add_argument("--county-layers", action="store_true",
                        help="Download all vector layers for the selected county.")
    parser.add_argument("--large-county-layers", action="store_true",
                        help="Download only large layers (parcels, soils) for the selected county.")
    parser.add_argument("--skip-large", action="store_true",
                        help="With --county-layers, skip parcels and soils.")

    # County raster flags
    parser.add_argument("--canopy-raster", action="store_true",
                        help="Export county canopy raster from Maryland ImageServer.")
    parser.add_argument("--landcover-raster", action="store_true",
                        help="Show instructions for obtaining the county landcover raster.")
    parser.add_argument("--pixel-size", type=float, default=30.0, metavar="METRES",
                        help="Pixel size in metres for raster export (default: 30).")

    # Shared flags
    parser.add_argument("--force", action="store_true",
                        help="Re-download even if cached files already exist.")
    parser.add_argument("--keep-temp", action="store_true",
                        help="Keep temporary envelope-filtered files after clipping.")

    args = parser.parse_args()

    # --- Determine if anything was requested ---
    statewide_requested  = any([args.vectors, args.canopy_catalog, args.counties, args.all])
    county_vec_requested = bool(args.county) and any([args.county_layers, args.large_county_layers])
    county_raster_requested = bool(args.county) and any([args.canopy_raster, args.landcover_raster])

    if not statewide_requested and not county_vec_requested and not county_raster_requested:
        parser.print_help()
        sys.exit(0)

    # ----------------------------------------------------------------
    # Statewide downloads
    # ----------------------------------------------------------------
    if args.vectors or args.all:
        download_vectors(force=args.force)

    if args.canopy_catalog or args.all:
        download_canopy_catalog(force=args.force)

    if args.counties or args.all:
        download_counties(force=args.force)

    if args.include_large:
        print_section("Downloading large statewide datasets")
        for key in ["parcels", "soils"]:
            download_large_statewide(key, force=args.force)
    elif statewide_requested:
        print(
            "\nSkipping statewide parcels and soils (large optional datasets).\n"
            "Re-run with --include-large to download them."
        )

    # ----------------------------------------------------------------
    # County-bounded vector downloads
    # ----------------------------------------------------------------
    if county_vec_requested:
        if not _check_county_boundaries_exist():
            sys.exit(1)

        county = args.county

        if args.large_county_layers:
            download_county_layers(
                county, LARGE_COUNTY_LAYERS,
                force=args.force, keep_temp=args.keep_temp,
            )

        elif args.county_layers:
            if args.skip_large:
                layers = [k for k in COUNTY_DOWNLOADABLE_LAYERS if k not in LARGE_COUNTY_LAYERS]
                print(f"\n--skip-large: skipping {LARGE_COUNTY_LAYERS}")
            else:
                layers = COUNTY_DOWNLOADABLE_LAYERS
            download_county_layers(
                county, layers,
                force=args.force, keep_temp=args.keep_temp,
            )

    # ----------------------------------------------------------------
    # County raster downloads
    # ----------------------------------------------------------------
    if county_raster_requested:
        county = args.county

        if args.canopy_raster:
            if not _check_county_boundaries_exist():
                sys.exit(1)
            download_canopy_raster_for_county(
                county,
                pixel_size=args.pixel_size,
                force=args.force,
            )

        if args.landcover_raster:
            print_landcover_raster_notice(county)

    print("\nDone. Run  python backend/project_status.py  to check overall status.")


if __name__ == "__main__":
    main()
