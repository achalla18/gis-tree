# Methodology

TreePrioritize Maryland uses a two-tier scoring system:

1. **Statewide:** Rank all 24 Maryland counties by Tree Need Score.
2. **County:** Rank 200m × 200m grid cells within a county by Tree Priority Score.

All scores are computed from real GIS data only. No values are invented.

---

## Statewide Scoring

### Inputs (per county)

| Input | Source | Unit |
|---|---|---|
| Mean canopy cover (%) | Maryland 30m canopy raster | 0–100 |
| Mean impervious surface (%) | Chesapeake LULC raster | 0–100 |
| Stream buffer need (%) | Streams vector + county polygon | 0–100 |

### Formula

All component scores are min-max normalized across all Maryland counties before
weighting, so the final score is always 0–100.

```
Canopy Gap Score = normalize(100 - canopy_pct)
Impervious Score = normalize(impervious_pct)

Heat Proxy Score =
  0.6 × Impervious Score
+ 0.4 × Canopy Gap Score

Stream Buffer Need Score = normalize(stream_buffer_need_pct)

Tree Need Score =
  0.35 × Canopy Gap Score
+ 0.30 × Impervious Score
+ 0.20 × Heat Proxy Score
+ 0.15 × Stream Buffer Need Score
```

### Stream Buffer Need

Computed as the fraction of each county's area that is **not** covered by a
30-metre buffer around stream centerlines. Counties with more unbuffered stream
banks rank higher on this metric, indicating more opportunity to plant
riparian trees.

---

## County Grid Scoring

### Grid

Each county is divided into a 200m × 200m grid. Cells are clipped to the
county boundary. Only cells that intersect the county are kept.

### Inputs (per cell)

| Input | Source | Unit |
|---|---|---|
| Mean canopy cover (%) | Maryland 30m canopy raster | 0–100 |
| Mean impervious surface (%) | Chesapeake LULC raster | 0–100 |
| Distance to nearest stream (m) | Streams vector | metres |
| Distance to nearest school (m) | Schools vector | metres |
| Distance to nearest park (m) | Parks vector | metres |
| Near sidewalk flag | Roads vector (15m buffer) | 0 or 1 |
| Soil drainage (optional) | SSURGO Soils | category |

### Formula

```
Canopy Gap Score = normalize(100 - canopy_pct)
Impervious Score = normalize(impervious_pct)

Heat Proxy Score =
  0.6 × Impervious Score
+ 0.4 × Canopy Gap Score

Stormwater Score = normalize(1 / (distance_to_stream_m + 1)) × 100

School Score = normalize(1 / (distance_to_school_m + 1)) × 100
Park Score   = normalize(1 / (distance_to_park_m + 1)) × 100
Community Benefit Score = 0.6 × School Score + 0.4 × Park Score

Feasibility Score = is_near_sidewalk × 100

Tree Priority Score =
  0.30 × Canopy Gap Score
+ 0.25 × Impervious Score
+ 0.15 × Heat Proxy Score
+ 0.15 × Stormwater Score
+ 0.10 × Community Benefit Score
+ 0.05 × Feasibility Score
```

All component scores are min-max normalized within the county before weighting.

---

## Score Interpretation

| Score | Interpretation |
|---|---|
| 80–100 | Highest priority — strong need, near community assets, feasible |
| 60–80 | High priority |
| 40–60 | Moderate priority |
| 20–40 | Lower priority |
| 0–20 | Lowest priority |

Scores reflect **relative** priority within the county or state. A score of 90
does not mean 90% canopy gap — it means this site ranks in the top tier
relative to all other sites in the analysis.

---

## Data Loading Strategy

### Statewide vector cache

For statewide scoring, each layer (streams, roads, schools, parks) is downloaded
once and saved to `data/raw/{layer}/{layer}.geojson`. These files cover all
24 Maryland counties.

### County-specific cache

For county pipeline runs, the pipeline checks for county-specific files first:

```
data/raw/counties/{CountyFolder}/{layer}.geojson
```

If a county-specific file exists, it is used directly. This is faster because
it is smaller and already clipped to the county boundary.

If the county-specific file is missing, the pipeline falls back to the
statewide file and clips it to the county boundary on the fly.

### Envelope API filtering

When downloading county-specific data, the ArcGIS REST API is asked to return
only features that intersect the county **bounding box** (envelope):

```
geometry={"xmin":...,"ymin":...,"xmax":...,"ymax":...,"spatialReference":{"wkid":4326}}
geometryType=esriGeometryEnvelope
inSR=4326
spatialRel=esriSpatialRelIntersects
```

This dramatically reduces the number of features returned compared to a
full statewide download. For example, parcel data may have millions of
features statewide but only tens of thousands in one county.

### Exact GeoPandas clipping

Because the envelope is a bounding box, the downloaded features may extend
slightly outside the county. After the API download, GeoPandas clips the
result to the precise county polygon:

```python
clip_geojson_to_county(temp_path, county_name, output_path)
```

This ensures that `data/raw/counties/Frederick/parcels.geojson` contains
only parcels within Frederick County, not the surrounding bounding-box region.

### Why this matters for large layers

| Layer | Statewide size (est.) | County size (est.) |
|---|---|---|
| Parcels | 2M+ features | 20–80k features |
| Soils | 200k+ features | 5–20k features |
| Roads | 500k+ features | 10–30k features |

Downloading the full statewide parcels layer statewide takes 20–60 minutes
and produces a very large file. A county-bounded download for Frederick takes
a few minutes and produces a much smaller, more usable file.

---

## Limitations

- The 30m canopy raster may undercount fine-grained urban tree gaps.
- Heat proxy is approximated from impervious and canopy only; actual land
  surface temperature data would improve accuracy.
- Parcel ownership is not included in the MVP scoring; some high-scoring cells
  may be on private land.
- Soil drainage improves tree recommendations but is optional.
- County envelope filtering may include a narrow strip of features from
  neighboring counties; these are removed by the GeoPandas clip step.
