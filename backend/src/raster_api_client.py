"""
ArcGIS ImageServer client for exporting raster tiles.

No fake rasters are ever created. If an export fails, the partial file is
deleted and a clear error is raised explaining what the user must do manually.
"""

import sys
import time
from pathlib import Path
from typing import Optional, Tuple

import requests
import rasterio

_SESSION = requests.Session()
_SESSION.headers.update({"User-Agent": "TreePrioritizeMD/1.0"})

CANOPY_IMAGESERVER_URL = (
    "https://mdgeodata.md.gov/imap/rest/services/Biota/MD_CanopyCover/ImageServer"
)


# ---------------------------------------------------------------------------
# Service metadata
# ---------------------------------------------------------------------------

def get_imageserver_metadata(service_url: str) -> dict:
    """Fetch and return the ImageServer service metadata (f=json).

    Parameters
    ----------
    service_url : Base ImageServer URL (no trailing slash).

    Returns
    -------
    dict  Parsed JSON metadata from the service.
    """
    url = service_url.rstrip("/")
    print(f"  Fetching ImageServer metadata: {url}")
    try:
        resp = _SESSION.get(url, params={"f": "json"}, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        raise RuntimeError(
            f"Could not reach ImageServer at {url}\n"
            f"  Error: {exc}"
        ) from exc
    except ValueError as exc:
        raise RuntimeError(
            f"ImageServer at {url} did not return valid JSON.\n"
            f"  Error: {exc}"
        ) from exc

    if "error" in data:
        code = data["error"].get("code", "?")
        msg  = data["error"].get("message", str(data["error"]))
        raise RuntimeError(f"ImageServer error {code}: {msg}")

    print(f"  Service name      : {data.get('name', '(unknown)')}")
    print(f"  Description       : {data.get('description', '')[:80]}")
    pixsize = data.get("pixelSizeX") or data.get("pixelSize") or "unknown"
    print(f"  Native pixel size : {pixsize}")
    return data


# ---------------------------------------------------------------------------
# raster export helpers
# ---------------------------------------------------------------------------

def _compute_output_size(
    bbox: dict,
    bbox_sr: int,
    image_sr: int,
    pixel_size: float,
    max_width: int = 15000,
    max_height: int = 4100,
) -> Tuple[int, int]:
    """Compute (width, height) in pixels for a desired pixel_size.

    Reprojects the bbox corners into image_sr, measures the extent in
    image_sr units (metres for EPSG:26985), then divides by pixel_size.
    Clamps to the service's max image dimensions with a warning.
    """
    from pyproj import Transformer

    if bbox_sr == image_sr:
        x_min, y_min = bbox["xmin"], bbox["ymin"]
        x_max, y_max = bbox["xmax"], bbox["ymax"]
    else:
        t = Transformer.from_crs(
            f"EPSG:{bbox_sr}", f"EPSG:{image_sr}", always_xy=True
        )
        x_min, y_min = t.transform(bbox["xmin"], bbox["ymin"])
        x_max, y_max = t.transform(bbox["xmax"], bbox["ymax"])

    width  = int(round((x_max - x_min) / pixel_size))
    height = int(round((y_max - y_min) / pixel_size))

    if width > max_width or height > max_height:
        print(
            f"  WARNING: Computed size {width}×{height}px exceeds service max "
            f"({max_width}×{max_height}). Clamping — effective resolution will "
            f"be coarser than {pixel_size}m."
        )
        width  = min(width,  max_width)
        height = min(height, max_height)

    return width, height


def _build_export_params(
    bbox: dict,
    bbox_sr: int,
    image_sr: int,
    size: Tuple[int, int],
    export_format: str,
    no_data: Optional[int],
) -> dict:
    """Build the parameter dict for an exportImage request.

    Always uses the `size` parameter (explicit pixel dimensions) rather
    than `pixelSize`, because many ImageServer deployments ignore pixelSize
    and silently return the default 400×400 image.
    """
    bbox_str = (
        f"{bbox['xmin']},{bbox['ymin']},{bbox['xmax']},{bbox['ymax']}"
    )
    params: dict = {
        "bbox":        bbox_str,
        "bboxSR":      bbox_sr,
        "imageSR":     image_sr,
        "size":        f"{size[0]},{size[1]}",
        "format":      export_format,
        "transparent": "false",
    }
    if no_data is not None:
        params["noData"] = no_data
    return params


def _download_binary(url: str, params: dict, output_path: Path) -> None:
    """Stream a binary response to output_path."""
    resp = _SESSION.get(url, params=params, timeout=180, stream=True)
    resp.raise_for_status()
    ct = resp.headers.get("content-type", "")
    if "html" in ct or ("json" in ct and "image" not in ct):
        # Server returned an error page or JSON error instead of raster
        snippet = resp.text[:400] if hasattr(resp, "text") else ""
        raise RuntimeError(
            f"Expected raster binary but got content-type '{ct}'.\n"
            f"  Response preview: {snippet}"
        )
    written = 0
    with open(output_path, "wb") as fh:
        for chunk in resp.iter_content(chunk_size=65_536):
            if chunk:
                fh.write(chunk)
                written += len(chunk)
    if written == 0:
        raise RuntimeError("exportImage returned an empty response (0 bytes written).")


def _try_json_export(export_url: str, params: dict) -> Optional[str]:
    """Try exportImage with f=json. Returns the href string or None."""
    try:
        resp = _SESSION.get(
            export_url, params={**params, "f": "json"}, timeout=60
        )
        resp.raise_for_status()
        data = resp.json()
        if "error" in data:
            return None
        return data.get("href")
    except Exception:
        return None


def _verify_raster(path: Path) -> None:
    """Open the saved file with rasterio; raise RuntimeError if unreadable."""
    try:
        with rasterio.open(path) as src:
            print(
                f"  Verified raster: {src.width}×{src.height}px, "
                f"CRS={src.crs}, bands={src.count}"
            )
    except Exception as exc:
        raise RuntimeError(
            f"Exported file at {path} cannot be opened by Rasterio.\n"
            f"  Error: {exc}\n"
            "  The file may be corrupt. Delete it and try again."
        ) from exc


# ---------------------------------------------------------------------------
# Public export function
# ---------------------------------------------------------------------------

def export_imageserver_raster(
    service_url: str,
    output_path: Path,
    bbox: dict,
    bbox_sr: int = 4326,
    image_sr: int = 26985,
    size: Optional[Tuple[int, int]] = None,
    pixel_size: Optional[float] = None,
    export_format: str = "tiff",
    no_data: Optional[int] = None,
    force: bool = False,
) -> None:
    """Export a raster tile from an ArcGIS ImageServer.

    Parameters
    ----------
    service_url   : Base ImageServer URL (without /exportImage).
    output_path   : Path where the GeoTIFF will be saved.
    bbox          : {"xmin": ..., "ymin": ..., "xmax": ..., "ymax": ...}
    bbox_sr       : WKID of the bbox coordinates (default: 4326 WGS84).
    image_sr      : WKID of the output raster (default: 26985 MD State Plane).
    size          : (width_px, height_px) — used only if pixel_size is None.
    pixel_size    : Pixel size in image_sr units (metres for EPSG:26985).
    export_format : Rasterio-compatible format string (default: "tiff").
    no_data       : NoData value to request from the service.
    force         : Overwrite if output_path already exists.

    Raises
    ------
    RuntimeError  If the export fails at any step. Partial files are deleted.
    """
    output_path = Path(output_path)

    if output_path.exists() and not force:
        print(f"  Already cached: {output_path}  (use --force to re-export)")
        return

    output_path.parent.mkdir(parents=True, exist_ok=True)
    export_url = service_url.rstrip("/") + "/exportImage"

    print(f"  Requesting raster export from {export_url}")
    bbox_dbg = (
        f"xmin={bbox['xmin']:.4f}, ymin={bbox['ymin']:.4f}, "
        f"xmax={bbox['xmax']:.4f}, ymax={bbox['ymax']:.4f}"
    )
    print(f"  BBox ({bbox_sr}): {bbox_dbg}")

    if size is None:
        if pixel_size is None:
            raise ValueError("Either size or pixel_size must be provided.")
        size = _compute_output_size(bbox, bbox_sr, image_sr, pixel_size)

    print(f"  Export size: {size[0]}×{size[1]}px", end="")
    if pixel_size:
        print(f"  (target {pixel_size}m/px)", end="")
    print()

    params = _build_export_params(bbox, bbox_sr, image_sr, size, export_format, no_data)

    try:
        # Attempt 1: f=json to get href, then download from href
        href = _try_json_export(export_url, params)
        if href:
            print(f"  Got export href — downloading raster …")
            _download_binary(href, {}, output_path)
        else:
            # Attempt 2: f=image direct binary download
            print("  Downloading raster directly (f=image) …")
            _download_binary(export_url, {**params, "f": "image"}, output_path)

        _verify_raster(output_path)

    except Exception as exc:
        if output_path.exists():
            output_path.unlink()
        raise RuntimeError(
            f"ImageServer raster export failed.\n"
            f"  URL: {export_url}\n"
            f"  Error: {exc}"
        ) from exc
