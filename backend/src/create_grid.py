"""Create a regular grid of candidate planting sites for a county."""

import numpy as np
import geopandas as gpd
from shapely.geometry import box

from .config import ANALYSIS_CRS, COUNTY_GRID_SIZE_METERS


def create_county_grid(
    county_gdf: gpd.GeoDataFrame,
    cell_size_m: int = COUNTY_GRID_SIZE_METERS,
    county_name: str = "",
) -> gpd.GeoDataFrame:
    """
    Create a grid of square cells clipped to the county boundary.

    Returns a GeoDataFrame in ANALYSIS_CRS (EPSG:26985) with columns:
        cell_id, county_name, cell_area_m2, geometry

    Cells with area < 25% of the full cell area (slivers) are removed.
    """
    county = county_gdf.to_crs(ANALYSIS_CRS).union_all()
    minx, miny, maxx, maxy = county.bounds
    full_area = cell_size_m ** 2

    cols = np.arange(minx, maxx, cell_size_m)
    rows = np.arange(miny, maxy, cell_size_m)

    cells = [
        box(x, y, x + cell_size_m, y + cell_size_m)
        for y in rows
        for x in cols
    ]

    grid = gpd.GeoDataFrame({"geometry": cells}, crs=ANALYSIS_CRS)

    # Intersect with county boundary (creates partial cells at edges)
    grid["geometry"] = grid.geometry.intersection(county)
    grid = grid[~grid.geometry.is_empty].copy()

    # Drop slivers: keep only cells with >= 25% of full cell area
    grid["cell_area_m2"] = grid.geometry.area.round(1)
    grid = grid[grid["cell_area_m2"] >= full_area * 0.25].copy()
    grid = grid.reset_index(drop=True)

    grid.insert(0, "cell_id", grid.index)
    grid["county_name"] = county_name

    grid = grid[["cell_id", "county_name", "cell_area_m2", "geometry"]]

    print(f"  Created {len(grid):,} grid cells ({cell_size_m}m × {cell_size_m}m, slivers removed)")
    return grid
