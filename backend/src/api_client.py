"""
ArcGIS REST API client for downloading Maryland GIS data.

All functions cache results to disk and skip re-download unless force=True.
No fake data is ever created — if a download fails the function raises a
clear RuntimeError explaining what happened.

Pagination uses resultOffset / resultRecordCount with exceededTransferLimit
as the continuation signal, matching ArcGIS REST API behaviour.
"""

import json
import sys
import time
from pathlib import Path
from typing import Optional

import requests

# ---------------------------------------------------------------------------
# Internal HTTP helper
# ---------------------------------------------------------------------------

_SESSION = requests.Session()
_SESSION.headers.update({"User-Agent": "TreePrioritizeMD/1.0"})

_RETRY_DELAYS = [2, 5, 10]


def _get(url: str, params: dict, timeout: int = 30) -> dict:
    """GET with simple retry logic and clear error messages."""
    last_exc = None
    for attempt, delay in enumerate([0] + _RETRY_DELAYS, start=1):
        if delay:
            print(f"  Retry {attempt} in {delay}s …")
            time.sleep(delay)
        try:
            resp = _SESSION.get(url, params=params, timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
            if "error" in data:
                code = data["error"].get("code", "?")
                msg = data["error"].get("message", str(data["error"]))
                raise RuntimeError(
                    f"ArcGIS API error {code} from {url}\n"
                    f"  Message: {msg}\n"
                    f"  Params:  {params}"
                )
            return data
        except requests.RequestException as exc:
            last_exc = exc
    raise RuntimeError(
        f"Failed to reach {url} after {len(_RETRY_DELAYS) + 1} attempts.\n"
        f"  Last error: {last_exc}"
    )


# ---------------------------------------------------------------------------
# Esri → GeoJSON geometry conversion
# ---------------------------------------------------------------------------

def _esri_geom_to_geojson(esri_geom: dict, geom_type: str) -> Optional[dict]:
    """Convert an Esri geometry dict to a GeoJSON geometry dict.

    Handles:
    - esriGeometryPoint       → {"type": "Point", "coordinates": [x, y]}
    - esriGeometryMultipoint  → {"type": "MultiPoint", ...}
    - esriGeometryPolyline    → {"type": "LineString" or "MultiLineString", ...}
    - esriGeometryPolygon     → {"type": "Polygon" or "MultiPolygon", ...}
    """
    if not esri_geom:
        return None
    try:
        if geom_type == "esriGeometryPoint":
            x = esri_geom.get("x")
            y = esri_geom.get("y")
            if x is None or y is None:
                return None
            return {"type": "Point", "coordinates": [x, y]}

        if geom_type == "esriGeometryMultipoint":
            return {"type": "MultiPoint", "coordinates": esri_geom.get("points", [])}

        if geom_type == "esriGeometryPolyline":
            paths = esri_geom.get("paths", [])
            if not paths:
                return None
            if len(paths) == 1:
                return {"type": "LineString", "coordinates": paths[0]}
            return {"type": "MultiLineString", "coordinates": paths}

        if geom_type in ("esriGeometryPolygon", "esriGeometryEnvelope"):
            rings = esri_geom.get("rings", [])
            if not rings:
                return None
            if len(rings) == 1:
                return {"type": "Polygon", "coordinates": rings}
            return {"type": "MultiPolygon", "coordinates": [[r] for r in rings]}

    except (KeyError, TypeError) as exc:
        print(f"  Warning: could not convert geometry ({geom_type}): {exc}")
    return None


def _esri_features_to_geojson(esri_features: list, geom_type: str) -> list:
    """Convert a list of Esri feature dicts to GeoJSON Feature dicts."""
    return [
        {
            "type": "Feature",
            "geometry": _esri_geom_to_geojson(f.get("geometry"), geom_type),
            "properties": f.get("attributes", {}),
        }
        for f in esri_features
    ]


# ---------------------------------------------------------------------------
# Shared pagination engine
# ---------------------------------------------------------------------------

def _paginate_features(
    query_url: str,
    base_params: dict,
    page_size: int,
    total: Optional[int],
) -> list:
    """Page through all features using resultOffset / resultRecordCount.

    Tries f=geojson first; falls back to f=json + manual Esri conversion
    if the server rejects geojson.

    Parameters
    ----------
    query_url   : ArcGIS query endpoint URL.
    base_params : Parameters shared across every page request (not including
                  resultOffset, resultRecordCount, or f).
    page_size   : Number of records to request per page.
    total       : Pre-fetched total count (may be None if count query failed).

    Returns
    -------
    List of GeoJSON Feature dicts.
    """
    all_features: list = []
    offset = 0
    use_geojson = True

    while True:
        page_params = {
            **base_params,
            "resultOffset": str(offset),
            "resultRecordCount": str(page_size),
        }

        page_features: list = []
        exceeded = False

        if use_geojson:
            try:
                data = _get(query_url, {**page_params, "f": "geojson"})
                page_features = data.get("features", [])
                exceeded = bool(data.get("exceededTransferLimit", False))
            except RuntimeError as exc:
                print(f"  f=geojson failed ({exc}). Falling back to f=json …")
                use_geojson = False

        if not use_geojson:
            data = _get(query_url, {**page_params, "f": "json"})
            geom_type = data.get("geometryType", "")
            page_features = _esri_features_to_geojson(
                data.get("features", []), geom_type
            )
            exceeded = bool(data.get("exceededTransferLimit", False))

        if not page_features:
            break

        all_features.extend(page_features)
        offset += len(page_features)

        total_str = f"/{total:,}" if total is not None else ""
        print(f"  Fetched {offset:,}{total_str} features …")

        if not exceeded and (total is None or offset >= total):
            break

    return all_features


def _try_count(query_url: str, extra_params: dict = None) -> Optional[int]:
    """Try to get a feature count; return None if it fails."""
    params = {
        "f": "json",
        "where": "1=1",
        "returnCountOnly": "true",
        **(extra_params or {}),
    }
    try:
        data = _get(query_url, params)
        count = data.get("count")
        if count is not None:
            print(f"  Total features: {int(count):,}")
            return int(count)
    except RuntimeError as exc:
        print(f"  Warning: could not get feature count ({exc}). Will page until empty.")
    return None


def _save_collection(features: list, output_path: Path) -> int:
    """Write a GeoJSON FeatureCollection and return the feature count."""
    collection = {"type": "FeatureCollection", "features": features}
    output_path.write_text(
        json.dumps(collection, ensure_ascii=False), encoding="utf-8"
    )
    print(f"  Saved {len(features):,} features -> {output_path}")
    return len(features)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_layer_metadata(layer_url: str) -> dict:
    """Fetch and return the ArcGIS layer metadata (f=json)."""
    print(f"Fetching layer metadata: {layer_url}")
    data = _get(layer_url, {"f": "json"})
    print(f"  Layer name : {data.get('name', '(unknown)')}")
    print(f"  Geometry   : {data.get('geometryType', '(none)')}")
    print(f"  Max record : {data.get('maxRecordCount', '(unknown)')}")
    return data


def get_feature_count(query_url: str, where: str = "1=1") -> int:
    """Return the total feature count or raise RuntimeError."""
    data = _get(query_url, {"f": "json", "where": where, "returnCountOnly": "true"})
    count = data.get("count")
    if count is None:
        raise RuntimeError(
            f"Could not get feature count from {query_url}. "
            f"Response keys: {list(data.keys())}"
        )
    return int(count)


def download_arcgis_feature_layer(
    query_url: str,
    output_path: Path,
    where: str = "1=1",
    out_fields: str = "*",
    out_sr: int = 4326,
    page_size: int = 1000,
    force: bool = False,
) -> int:
    """
    Download all features from an ArcGIS feature layer and save as GeoJSON.

    Returns the number of features saved.
    """
    output_path = Path(output_path)

    if output_path.exists() and not force:
        print(f"  Already cached: {output_path}  (use --force to re-download)")
        return _count_cached(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {query_url} …")

    total = _try_count(query_url)

    base_params = {
        "where": where,
        "outFields": out_fields,
        "returnGeometry": "true",
        "outSR": str(out_sr),
    }

    features = _paginate_features(query_url, base_params, page_size, total)

    if not features:
        raise RuntimeError(
            f"No features returned from {query_url}.\n"
            "  Check the endpoint, where clause, or whether the service is online."
        )

    return _save_collection(features, output_path)


def download_arcgis_feature_layer_by_geometry(
    query_url: str,
    output_path: Path,
    geometry: dict,
    geometry_type: str = "esriGeometryEnvelope",
    in_sr: int = 4326,
    where: str = "1=1",
    out_fields: str = "*",
    out_sr: int = 4326,
    page_size: int = 1000,
    force: bool = False,
) -> int:
    """
    Download features from an ArcGIS layer intersecting a given geometry.

    Uses the same pagination logic as download_arcgis_feature_layer, but
    adds geometry / geometryType / inSR / spatialRel to every request.

    Typically called with an envelope (bounding box):
        geometry = {
            "xmin": -77.5, "ymin": 39.2, "xmax": -77.1, "ymax": 39.7,
            "spatialReference": {"wkid": 4326}
        }
        geometry_type = "esriGeometryEnvelope"

    Returns the number of features saved.
    An empty result saves an empty FeatureCollection with a warning (not an error),
    since a county may genuinely have no features of that type.
    """
    output_path = Path(output_path)

    if output_path.exists() and not force:
        print(f"  Already cached: {output_path}  (use --force to re-download)")
        return _count_cached(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    geom_json = json.dumps(geometry)
    print(f"Downloading {query_url} (geometry-bounded) …")

    # Try to get count with the geometry filter too
    count_extra = {
        "geometry": geom_json,
        "geometryType": geometry_type,
        "inSR": str(in_sr),
        "spatialRel": "esriSpatialRelIntersects",
    }
    total = _try_count(query_url, {**count_extra, "where": where})

    base_params = {
        "where": where,
        "outFields": out_fields,
        "returnGeometry": "true",
        "outSR": str(out_sr),
        "geometry": geom_json,
        "geometryType": geometry_type,
        "inSR": str(in_sr),
        "spatialRel": "esriSpatialRelIntersects",
    }

    features = _paginate_features(query_url, base_params, page_size, total)

    if not features:
        print(
            f"  Warning: no features returned for this geometry region.\n"
            f"  Saving empty FeatureCollection to {output_path}."
        )

    return _save_collection(features, output_path)


def fallback_download_arcgis_json(
    query_url: str,
    output_path: Path,
    where: str = "1=1",
    out_fields: str = "*",
    out_sr: int = 4326,
    page_size: int = 1000,
    force: bool = False,
) -> int:
    """Download using f=json only (skip the geojson attempt entirely).

    Use when a server is known to reject f=geojson requests.
    """
    output_path = Path(output_path)

    if output_path.exists() and not force:
        print(f"  Already cached: {output_path}  (use --force to re-download)")
        return _count_cached(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading via f=json fallback: {query_url} …")

    total = _try_count(query_url)

    all_features: list = []
    offset = 0

    while True:
        params = {
            "f": "json",
            "where": where,
            "outFields": out_fields,
            "returnGeometry": "true",
            "outSR": str(out_sr),
            "resultOffset": str(offset),
            "resultRecordCount": str(page_size),
        }
        data = _get(query_url, params)
        geom_type = data.get("geometryType", "")
        esri_features = data.get("features", [])
        exceeded = bool(data.get("exceededTransferLimit", False))

        if not esri_features:
            break

        all_features.extend(_esri_features_to_geojson(esri_features, geom_type))
        offset += len(esri_features)

        total_str = f"/{total:,}" if total is not None else ""
        print(f"  Fetched {offset:,}{total_str} features …")

        if not exceeded and (total is None or offset >= total):
            break

    if not all_features:
        raise RuntimeError(
            f"No features returned from {query_url} (f=json fallback).\n"
            "  The endpoint may be unavailable or the layer may be empty."
        )

    return _save_collection(all_features, output_path)


def query_imageserver_catalog(
    query_url: str,
    output_path: Path,
    where: str = "1=1",
    force: bool = False,
) -> None:
    """Query an ArcGIS ImageServer catalog and save the result JSON.

    This saves CATALOG RECORDS (names, spatial ref) — NOT raster pixels.
    The actual GeoTIFF requires ImageServer exportImage or manual download.
    """
    output_path = Path(output_path)

    if output_path.exists() and not force:
        print(f"  Already cached: {output_path}  (use --force to re-download)")
        return

    output_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Querying ImageServer catalog: {query_url}")

    params = {
        "f": "json",
        "where": where,
        "outFields": "*",
        "returnGeometry": "false",
    }
    data = _get(query_url, params)

    records = data.get("features", [])
    if not records:
        raise RuntimeError(
            f"ImageServer catalog query returned no records from {query_url}.\n"
            "  The service may be unavailable."
        )

    print(f"  Found {len(records)} catalog record(s):")
    for rec in records:
        attrs = rec.get("attributes", {})
        name = attrs.get("Name") or attrs.get("name") or "(unnamed)"
        print(f"    - {name}")

    output_path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"  Saved catalog JSON -> {output_path}")
    print()
    print("  NOTE: canopy_catalog.json contains catalog metadata only.")
    print("  To get the actual canopy raster (maryland_canopy.tif), you must either:")
    print("    1. Use the ImageServer exportImage endpoint to download tiles.")
    print("    2. Manually download the GeoTIFF from the Maryland iMAP portal.")
    print("  See docs/datasets.md for instructions.")


# ---------------------------------------------------------------------------
# Internal helper
# ---------------------------------------------------------------------------

def _count_cached(path: Path) -> int:
    """Return feature count from an already-saved GeoJSON (for manifest updates)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return len(data.get("features", []))
    except Exception:
        return 0
