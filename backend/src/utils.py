"""Shared utility functions used across backend modules."""

import sys
from pathlib import Path
from typing import Dict


def check_required_files(required: Dict[str, Path], context: str = "") -> None:
    """
    Exit with a clear error message if any required file is missing.

    Parameters
    ----------
    required : dict mapping label → Path
    context  : short description of which pipeline is checking
    """
    missing = {label: path for label, path in required.items() if not path.exists()}
    if not missing:
        return

    header = f"Missing required datasets"
    if context:
        header += f" for {context}"

    lines = [header + ":", ""]
    for label, path in missing.items():
        lines.append(f"  [{label}]")
        lines.append(f"    Expected: {path}")
        lines.append("")

    lines.append("How to fix:")
    lines.append("  - Run API downloads:  python backend/download_data.py --all")
    lines.append("  - See manual download instructions in docs/datasets.md")
    lines.append("  - Validate status:    python backend/validate_data.py --full")

    print("\n".join(lines), file=sys.stderr)
    sys.exit(1)


def print_section(title: str) -> None:
    """Print a clearly visible section header."""
    bar = "=" * 60
    print(f"\n{bar}")
    print(f"  {title}")
    print(f"{bar}")


def normalize_county_name(name: str) -> str:
    """Return a filesystem-safe county name (e.g. 'Prince George's' → 'Prince_Georges').

    Kept for backward compatibility. Prefer config.safe_county_folder() for new code.
    """
    return (
        name.strip()
        .replace("'", "")
        .replace(".", "")
        .replace(" ", "_")
        .replace("-", "_")
        .replace("/", "_")
    )
