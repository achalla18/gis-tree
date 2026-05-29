"""
Download manifest: tracks what was downloaded, when, and how many features.

Stored at data/raw/download_manifest.json.

Format:
{
  "streams": {
    "url": "...",
    "output_path": "...",
    "downloaded_at": "2025-01-01T12:00:00",
    "feature_count": 12345,
    "scope": "statewide"
  },
  "Frederick/parcels": {
    "url": "...",
    "output_path": "...",
    "downloaded_at": "...",
    "feature_count": 1234,
    "scope": "county",
    "county": "Frederick"
  }
}
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from .config import DOWNLOAD_MANIFEST_PATH


def load_manifest() -> dict:
    """Load the manifest from disk, returning an empty dict if missing."""
    if not DOWNLOAD_MANIFEST_PATH.exists():
        return {}
    try:
        return json.loads(DOWNLOAD_MANIFEST_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def update_manifest_raster(
    key: str,
    output_path: Path,
    source: str,
    scope: str = "statewide",
    county: str = None,
    extra: dict = None,
) -> None:
    """Add or update a raster entry in the manifest.

    Parameters
    ----------
    key         : Manifest key, e.g. "Frederick/canopy_raster".
    output_path : Absolute path where the raster was saved.
    source      : Human-readable source description.
    scope       : "statewide" or "county".
    county      : County name (only for scope="county").
    extra       : Optional dict of additional fields (pixel_size, crs, bounds …).
    """
    DOWNLOAD_MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()

    entry: dict = {
        "source":      source,
        "output_path": str(output_path),
        "created_at":  datetime.now(timezone.utc).isoformat(),
        "scope":       scope,
    }
    if county:
        entry["county"] = county
    if extra:
        entry.update(extra)

    manifest[key] = entry
    DOWNLOAD_MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def update_manifest(
    key: str,
    url: str,
    output_path: Path,
    feature_count: int,
    scope: str = "statewide",
    county: str = None,
) -> None:
    """Add or update one entry in the manifest.

    Parameters
    ----------
    key           : Manifest key, e.g. "streams" or "Frederick/parcels".
    url           : Query URL used for the download.
    output_path   : Absolute path where the file was saved.
    feature_count : Number of features in the saved file.
    scope         : "statewide" or "county".
    county        : County name (only for scope="county").
    """
    DOWNLOAD_MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()

    entry = {
        "url": url,
        "output_path": str(output_path),
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
        "feature_count": feature_count,
        "scope": scope,
    }
    if county:
        entry["county"] = county

    manifest[key] = entry

    DOWNLOAD_MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
