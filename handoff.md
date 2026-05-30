# TreePrioritize Maryland — Session Handoff

**Written:** end of session 2 (formula overhaul)  
**Branch:** `feature/initial-platform`  
**Frontend:** Vite dev server, run with `cd frontend && npm run dev` → http://localhost:5173  
**Git remote:** https://github.com/achalla18/gis-tree.git (last pushed: Phase 5, commit e7ff9af — not yet pushed this session)

---

## 1. Project Goal

Build a real-data Python + React GIS decision-support tool that helps tree clubs, schools, and local environmental groups identify **where trees should be planted in Maryland**, ranked by canopy need, heat/stormwater benefit, community usefulness, long-term feasibility, and stewardship capacity.

The tool is not a casual map — it is a **research-backed decision-support index** designed to answer:

> "Where are trees needed, feasible, socially realistic, and likely to survive?"

Target users: tree clubs, schools, local environmental organizations looking for actionable public planting sites.

---

## 2. What Was Built This Session

### 2a. Formula Overhaul — Two-Stage Model

The previous formula had a critical flaw: 93% of all cells showed "Canopy gap" as their main benefit because the `assign_main_benefit` function compared raw weighted scores (`canopy_gap * 0.30` vs. `stormwater * 0.15`). Since canopy_gap normalized to a mean of 57.7 and stormwater normalized to a mean of 1.5 (due to 1/(d+1) distribution), canopy always won.

**The new formula** (`backend/src/county_scoring.py`) is a full two-stage model:

#### Stage 1 — Plantability Gate (binary 0/1)
A cell scores 0 if:
- `water_percent >= 20%`
- `impervious_percent >= 70%`
- `canopy_percent >= 75%` (already well-treed)
- `plantable_percent < 10%` AND LULC data exists for the cell

Based on Locke et al. (2010) "Possible UTC" concept.

#### Stage 2 — Priority Score
```
tree_priority_score = plantability_gate × stewardship_gate × weighted_sum
```

**Stewardship Gate** (multiplicative, 0.45–1.0):
```
stewardship_readiness_score:
100 = within 50m of school/park (likely on grounds)
 80 = within 250m of school or park
 65 = within 100m of road AND plantable_percent >= 10%
 45 = private/unknown (default)

stewardship_gate = stewardship_readiness_score / 100
```
This means sites on private land cannot exceed a score of ~45. Only public/near-institutional land can reach "High Priority" (70+).

**Six component weights:**
| Component | Weight | Formula |
|-----------|--------|---------|
| `canopy_opportunity_score` | 27% | `0.60 * canopy_gap + 0.40 * tree_stocking_need` |
| `heat_mitigation_score` | 22% | `0.55 * impervious + 0.35 * canopy_gap + 0.10 * road_adjacency_score` |
| `stormwater_benefit_score` | 18% | `0.45 * impervious + 0.35 * stream_buffer_score + 0.20 * plantable` |
| `community_benefit_score` | 13% | `0.45 * school_score + 0.35 * park_score + 0.20 * access_score` |
| `feasibility_score` | 12% | `0.35 * stewardship + 0.30 * plantable + 0.20 * 50 + 0.15 * constraint_avoidance` |
| `long_term_success_score` | 8% | `0.35 * 50 + 0.25 * stewardship + 0.20 * constraint_avoidance + 0.20 * access_score` |

`50` defaults are for soil suitability (no SSURGO data loaded). `constraint_avoidance = 100 - not_plantable_percent`.

**Tree stocking need** (i-Tree Landscape concept):
```
stocking_need = 100 * (1 - tree_canopy_lulc_percent / (tree_canopy_lulc_percent + plantable_percent))
```
Falls back to 50 when no LULC data.

**Recommendation flag** (`is_recommended = 1` when ALL of):
- `tree_priority_score >= 70`
- `plantability_gate > 0`
- `stewardship_readiness_score >= 50`
- `feasibility_score >= 40`
- `plantable_percent >= 10` (only checked when LULC data exists)

**Priority labels** (updated thresholds):
```
>= 85 → Very High Priority
>= 70 → High Priority
>= 55 → Medium Priority
>= 40 → Low Priority
>  0  → Not Recommended
== 0  → Not Plantable
```

### 2b. Distance Scores — Step Functions

`backend/src/vector_metrics.py` was completely rewritten to use step functions instead of exponential decay or 1/(d+1). New public API:

```python
add_stream_data(grid, streams)       # → distance_to_stream_m, stream_buffer_score
add_community_data(grid, schools, parks)  # → distance_to_{school,park}_m, school_score, park_score
add_road_data(grid, roads)           # → distance_to_road_m, road_adjacency_score, access_score
```

Step function thresholds:
```
stream_buffer_score:   <=30m=100, <=100m=85, <=250m=60, <=500m=25, else=10
road_adjacency_score:  <=30m=100, <=75m=70,  <=150m=40,            else=10
access_score:          <=50m=100, <=100m=70, <=250m=40,            else=10
school_score:          <=250m=100, <=500m=70, <=1000m=40,          else=10
park_score:            <=100m=100, <=250m=80, <=500m=50,           else=10
```

Old functions (`add_stormwater_score`, `add_community_score`, `add_feasibility_score`) are gone. Any code referencing those names will break.

### 2c. Main Benefit — Percentile Rank

`assign_main_benefit()` now uses percentile rank within the county for each component score. A cell ranks highest for the component where it is most exceptional relative to other cells in the county. Previously, every cell showed "Canopy gap" because of weight × absolute score comparison.

### 2d. `recommend_trees.py` Column Updates

Changed references from old column names:
- `impervious_score >= 75` → `impervious_percent >= 60`
- `canopy_gap_score >= 70` → `canopy_percent <= 30`
- `is_near_sidewalk == 1` → `distance_to_road_m <= 30`

### 2e. Frontend Updates

**`CountyDetailMap.jsx`:**
- Priority color scale updated to new thresholds (85/70/55/40)
- Score = 0 → light gray `#e0e0e0` (Not Plantable, distinct from gray null)
- Stats bar: now shows "High priority (≥70)" and "Very High (≥85)"
- Tooltip rows: replaced old 6 component names with new 6 component names
- Tooltip now shows stewardship score, plantable %, `✓ Recommended` badge
- Legend updated to new 6-tier labels
- Research disclaimer added below map title (amber-bordered note)

**`TopSitesTable.jsx`:**
- `DISPLAY_COLS` updated to new column names + added `is_recommended`, `stewardship_readiness_score`, `plantable_percent`, `canopy_percent`
- `BENEFIT_OPTIONS` updated to new benefit label strings
- Score color thresholds updated to 85/70/55

**`styles.css`:**
- Added `.map-disclaimer` class (amber left-border note box)

**`quality_checks.py`:**
- Score column list updated to new names
- Replaced feasibility=0 check with stewardship minimum check
- Added plantability gate pass-rate check
- Replaced `≥` with `>=` in print statements (Windows CP1252 encoding bug)

**`config.py`:**
- `COUNTY_GRID_WEIGHTS` updated to 6 new components with new keys
- `HEAT_PROXY_WEIGHTS` removed (was used only in old county_scoring.py)

---

## 3. Current Pipeline State (as of handoff)

**All three county pipelines are running** with the new formula:

| County | Cells | Status | Background task ID |
|--------|-------|--------|-------------------|
| Howard | 10,579 | Running (Step 3, ~2 min) | `bk3fbwghx` |
| Frederick | 27,723 | Running (Step 3, ~5 min) | `b68q8x1gf` |
| Montgomery | 20,830 | Running (Step 3, ~20 min) | `brm49sjbu` |

Howard's previous run (old formula) completed successfully before the formula change. Frederick and Montgomery pipelines were stopped partway through and restarted with the new formula.

**To check if they completed, read these log files:**
```
logs/rerun2_howard.log
logs/rerun2_frederick.log
logs/rerun2_montgomery.log
```

Or run a quick Python check after they finish:
```python
import geopandas as gpd
gdf = gpd.read_file('frontend/public/processed/counties/Frederick/scored_sites.geojson')
print(gdf[['tree_priority_score','canopy_opportunity_score','stewardship_readiness_score','main_benefit','is_recommended']].describe())
print(gdf['main_benefit'].value_counts())
print(f"Recommended sites: {(gdf['is_recommended']==1).sum()}")
```

**Expected results with new formula:**
- `main_benefit` should show diverse values (Canopy opportunity, Heat mitigation, Stormwater benefit, Community benefit, etc.)
- `tree_priority_score` range: 0 (failed gate) to ~85 max (public land near institutions)
- Most Frederick rural cells: scores 15–35 (private agricultural land, stewardship gate = 0.45)
- Cells near schools/parks in all counties: scores 55–80
- `is_recommended` will be a small count (~50–200 sites per county) reflecting only genuinely actionable public-land sites

---

## 4. Everything That Was Tried and Failed

### 4a. CRS Mismatch (Previous Session) — ROOT CAUSE of all null scores
**Problem:** `rasterstats.zonal_stats()` does not reproject zones to match the raster CRS. The old code projected zones to EPSG:26985 (Maryland State Plane), but the Chesapeake Conservancy LULC raster is in ESRI:102039 (US National Atlas Equal Area). Zero spatial overlap → all null impervious/heat/priority scores.

**Fix (raster_metrics.py):** Read the raster's actual CRS with `rasterio.open()` and project zones to match before calling `zonal_stats()`.

### 4b. `gdf[[]]` returns plain DataFrame, not GeoDataFrame
**Problem:** First version of `_nearest_distance()` used `centroids = grid_proj[[]].copy()` to create a centroid-only GeoDataFrame. In GeoPandas 1.1.2, `gdf[[]]` (empty column list selection) returns a plain `pandas.DataFrame`, not a `GeoDataFrame`. `sjoin_nearest()` requires a GeoDataFrame → AttributeError.

**Fix (vector_metrics.py):** Explicitly construct the GeoDataFrame:
```python
centroids = gpd.GeoDataFrame(
    index=grid_proj.index,
    geometry=grid_proj.geometry.centroid,
    crs=grid_proj.crs,
)
```

### 4c. `impervious_score = 50` for all Howard/Montgomery cells
**Problem:** Howard's LULC overlap is only ~12% of cells (rural northern area, all forest/agriculture with 0% impervious). `_normalize_0_100([0, 0, 0, ...])` hits the `mx == mn` branch and returns 50.0 for all cells. This added a uniform constant (~16.5 pts) to all Howard/Montgomery scores.

**Status:** Resolved by removing min-max normalization entirely in the new formula. Component scores are now computed in absolute terms (0–100 range) without county-specific normalization, so uniform-zero distributions correctly produce zero scores rather than 50.

### 4d. Unicode encoding crash on Windows
**Problem:** `quality_checks.py` used `≥` (U+2265) in a print statement. Windows console uses CP1252 encoding by default, which cannot encode that character → `UnicodeEncodeError` during quality checks after scoring completes.

**Fix:** Replaced `≥` with `>=` in all print statements in `quality_checks.py`. (The same character appears in docstrings/comments in other files but those are never printed to the console, so they're safe.)

### 4e. Stopped pipelines — intermediate formula
**Problem:** Frederick and Montgomery pipelines were started with the exponential-decay intermediate formula, then stopped when the user requested the full two-stage model. Their partial outputs (in `data/processed/counties/` and `frontend/public/processed/counties/`) reflect neither the old nor the new formula — they were mid-scoring when killed.

**Status:** Both were restarted with `--force` using the new formula. Howard's intermediate-formula result was also overwritten.

### 4f. `add_stormwater_score` / `add_community_score` / `add_feasibility_score` removed
**Problem:** These were the old public API in `vector_metrics.py`. Any other file that imports them by name (e.g., `statewide_scoring.py`) will get an `ImportError` if it tries to use the county-scoring vector functions.

**Status:** `county_scoring.py` now imports `add_stream_data`, `add_community_data`, `add_road_data`. Check `statewide_scoring.py` — it may still import the old names (see Next Steps).

---

## 5. Known Data Limitations

### 5a. LULC Raster Coverage Gap
The Chesapeake Conservancy LULC raster (`data/raw/landcover/chesapeake_lulc.tif`) only covers **northern Maryland** (approximately 39.26°N – 39.69°N):
- **Frederick:** ~100% coverage (full county within raster extent) ✓
- **Montgomery:** ~17% of cells have LULC data (northern portion only)
- **Howard:** ~12% of cells have LULC data (northern portion only)

**Impact on new formula:** Cells without LULC data:
- `impervious_percent = NaN → fillna(0)` → underestimates heat/stormwater for suburban areas
- `plantable_percent = NaN → fillna(0)` → stocking_need defaults to 50, feasibility is lower
- `water_percent = NaN → fillna(0)` → water gate not applied
- Plantable < 10% gate is NOT applied (correctly, since we can't penalize for missing data)

**Fix:** Download a wider-coverage Chesapeake Conservancy LULC tile or use NLCD as an alternative. Command once you have it:
```
python backend/preprocess_rasters.py --county Howard --clip-landcover
python backend/preprocess_rasters.py --county Montgomery --clip-landcover
```

### 5b. Parcels Missing
No parcel ownership data is loaded for any county. The stewardship readiness score uses school/park/road proximity as a proxy. Cells on clearly private land (no nearby institutions) get stewardship = 45 even if they're actually in a public park or utility corridor.

### 5c. Soils Missing
No SSURGO soils data. Soil suitability defaults to 50 for all cells in both `feasibility_score` and `long_term_success_score`. This means those two components underperform their true potential.

---

## 6. File Map — Everything Changed This Session

```
backend/src/
  config.py              COUNTY_GRID_WEIGHTS updated (6 components, new keys)
                         HEAT_PROXY_WEIGHTS removed
  vector_metrics.py      COMPLETE REWRITE — step functions, new API:
                           add_stream_data(), add_community_data(), add_road_data()
                           OLD add_stormwater_score/add_community_score/add_feasibility_score GONE
  county_scoring.py      COMPLETE REWRITE — two-stage model, all 6 components,
                           plantability gate, stewardship gate, is_recommended flag
  recommend_trees.py     Column references updated (impervious_percent, canopy_percent,
                           distance_to_road_m instead of old score columns)
  quality_checks.py      Score column list updated, new checks, Unicode fix

frontend/src/
  components/CountyDetailMap.jsx   Color scale, tooltip rows, stats bar, legend,
                                   disclaimer, is_recommended badge — all updated
  components/TopSitesTable.jsx     DISPLAY_COLS + BENEFIT_OPTIONS updated to new names
  styles.css                       .map-disclaimer class added
```

---

## 7. Next Steps (Prioritized)

### HIGH PRIORITY — must happen before this is useful for new counties

**7.1 Verify new formula output quality**
Run the verification script after pipelines complete:
```python
import geopandas as gpd
for county in ["Frederick", "Howard", "Montgomery"]:
    gdf = gpd.read_file(f"frontend/public/processed/counties/{county}/scored_sites.geojson")
    print(f"\n--- {county} ---")
    print(gdf['main_benefit'].value_counts())
    print(f"Recommended: {(gdf['is_recommended']==1).sum()}")
    print(f"Not plantable (score=0): {(gdf['tree_priority_score']==0).sum()}")
    print(gdf[['canopy_opportunity_score','heat_mitigation_score','stormwater_benefit_score',
               'community_benefit_score','feasibility_score','long_term_success_score',
               'tree_priority_score']].describe().round(1).to_string())
```
Specifically check that `main_benefit` is now diverse (not all one category).

**7.2 Check `statewide_scoring.py` for broken imports**
`statewide_scoring.py` likely imports from `vector_metrics.py` using old function names. Check:
```
grep -n "add_stormwater\|add_community_score\|add_feasibility_score\|HEAT_PROXY" backend/src/statewide_scoring.py
```
Update any broken imports to the new API (`add_stream_data`, etc.) or to not use vector metrics at all (statewide scoring uses fewer layers).

**7.3 Fix LULC coverage for Howard and Montgomery**
Download the full Chesapeake Conservancy LULC tile and clip:
```
python backend/preprocess_rasters.py --county Howard --clip-landcover --force
python backend/preprocess_rasters.py --county Montgomery --clip-landcover --force
```
Then rerun both county pipelines. This will correctly populate impervious/plantable/water for all cells, fixing the heat and stormwater scores for suburban/urban areas.

**7.4 Push to GitHub**
The current branch has never been pushed since e7ff9af. All formula changes live only locally:
```
git add backend/src/config.py backend/src/vector_metrics.py backend/src/county_scoring.py
git add backend/src/recommend_trees.py backend/src/quality_checks.py
git add frontend/src/components/CountyDetailMap.jsx
git add frontend/src/components/TopSitesTable.jsx frontend/src/styles.css
git commit -m "Implement two-stage tree planting prioritization model (Locke/i-Tree/USFS research)"
git push origin feature/initial-platform
```

---

### MEDIUM PRIORITY — meaningful improvements with current dataset

**7.5 Run additional Maryland counties**
The pipeline is ready for any Maryland county that has:
- A canopy raster (download via `python backend/download_data.py --county "Anne Arundel" --canopy-raster --pixel-size 30`)
- Vector data (already downloaded statewide, auto-clipped on first run)

Good candidates to run next:
- **Anne Arundel** (suburban, near Baltimore, good LULC coverage likely)
- **Baltimore City** (urban, high impervious, highest tree equity need)
- **Prince George's** (suburban/urban, DC metro)

**7.6 Download parcels for ownership scoring**
When parcels are available, replace the stewardship proxy with actual ownership data. The parcel layer is already in the config (`API_ENDPOINTS["parcels"]`). Once downloaded, update `_stewardship_readiness_score()` in `county_scoring.py`:
```python
# With parcels: sjoin grid centroids to parcel polygons, check ownership field
# Public/government parcels → stewardship = 100
# Institutional (school, church, HOA) → stewardship = 75
# Private residential → stewardship = 40
# Unknown/vacant → stewardship = 50
```

**7.7 Add soil drainage to tree recommendations**
Download SSURGO soils:
```
python backend/download_data.py --county Frederick --large-county-layers
```
The `add_tree_recommendations()` function in `recommend_trees.py` already handles soil drainage — it just defaults to empty string when soils are missing.

**7.8 Top Sites filter — show only `is_recommended = 1` by default**
In `TopSitesTable.jsx`, add a toggle to filter to recommended sites only. Currently the table shows all 50 top sites regardless of `is_recommended`. A simple checkbox at the top of the filters:
```jsx
const [recOnly, setRecOnly] = useState(false);
// in filter logic:
if (recOnly) filtered = filtered.filter(r => r.is_recommended === "1");
```

---

### LOWER PRIORITY — future research-grade enhancements

**7.9 Equity layer**
Add Census ACS data (income, minority population, age) or EPA EJScreen as an equity overlay. This would identify where tree planting is both environmentally needed AND socially underserved. Current formula has no equity weighting.

Suggested approach: download EJScreen at census-tract level, spatial-join to grid cells, add `equity_score` as a 7th component (weight ~8%, reduce community_benefit from 13% to 10%).

**7.10 Land Surface Temperature (LST)**
Currently `heat_mitigation_score` uses impervious + canopy_gap + road_adjacency as a proxy. Landsat-derived LST would make this much more accurate. USGS Landsat Collection 2 Level-2 products have band ST_B10 (surface temperature). Adding a `lst_raster_path` argument to `score_county_grid()` and computing `zonal_stats` mean LST per cell would replace or augment the current heat proxy.

**7.11 Flood complaints / drainage issues**
311 call data or Maryland stormwater complaint records could weight the `stormwater_benefit_score` for cells in known flooding hotspots. This moves the formula from "proximity to streams" to "proximity to known flooding problems."

**7.12 Smaller grid cells for urban counties**
The 250m grid is coarse for dense urban areas (Baltimore City, parts of Montgomery). Consider `--grid-size 100` for urban counties to get street-level resolution. Test with Howard first to validate performance.

**7.13 `docs/methodology.md` — update with new formula**
The current methodology doc describes the old 6-component formula with different weights and different normalization. It needs a complete rewrite to describe the two-stage model, the step functions, the stewardship gate, and the research citations.

**7.14 Fix `_normalize_0_100` fallback for uniform distributions**
The `_normalize_0_100` helper in `county_scoring.py` (old code) returned 50 when `mx == mn`. The new formula doesn't use `_normalize_0_100` at all, but the function still exists in the old code path. If anything calls it with a uniform array, it still returns 50. Could change the fallback from `pd.Series(50.0, ...)` to `pd.Series(mn, ...)` to be technically correct, but this is now a dead code path.

**7.15 Test suite**
No unit tests exist. The most valuable tests to add:
- `test_plantability_gate`: verify cells with >70% impervious score 0, cells with <10% impervious and 30% plantable get gate=1
- `test_stewardship_tiers`: verify distance thresholds produce correct score tiers
- `test_main_benefit_diverse`: run on Frederick data, assert >3 unique benefit labels
- `test_score_range`: assert all `tree_priority_score` values are in [0, 100]

---

## 8. Current File State Reference

### Backend key functions
| File | Function | What it does |
|------|----------|--------------|
| `county_scoring.py` | `score_county_grid()` | Master scoring pipeline, calls all sub-functions |
| `county_scoring.py` | `_plantability_gate()` | Returns 0/1 series |
| `county_scoring.py` | `_stewardship_readiness_score()` | Returns 45/65/80/100 series |
| `county_scoring.py` | `assign_main_benefit()` | Percentile rank across 6 components |
| `vector_metrics.py` | `add_stream_data()` | `stream_buffer_score` step function |
| `vector_metrics.py` | `add_road_data()` | `road_adjacency_score` + `access_score` |
| `vector_metrics.py` | `add_community_data()` | `school_score` + `park_score` |
| `raster_metrics.py` | `add_landcover_percentages()` | Already computes all needed LULC columns |
| `raster_metrics.py` | `add_canopy_gap_score()` | `canopy_percent` + `canopy_gap_score` |

### GeoJSON output columns (after new formula)
Each `scored_sites.geojson` cell has these key columns:
```
canopy_percent, canopy_gap_score          ← from canopy raster
impervious_percent, plantable_percent,
tree_canopy_lulc_percent, water_percent,
not_plantable_percent                     ← from LULC raster (may be NaN outside extent)
distance_to_{stream,road,school,park}_m  ← raw distances, kept for tooltips
stream_buffer_score, road_adjacency_score,
access_score, school_score, park_score   ← step-function scores
stewardship_readiness_score              ← 45/65/80/100
plantability_gate                         ← 0 or 1
canopy_opportunity_score                  ← 0-100
heat_mitigation_score                     ← 0-100
stormwater_benefit_score                  ← 0-100
community_benefit_score                   ← 0-100
feasibility_score                         ← 0-100
long_term_success_score                   ← 0-100
tree_priority_score                       ← 0-100 (final)
priority_rank, priority_label
main_benefit, is_recommended
recommended_trees
```

---

## 9. Quick Start for Next Session

```bash
# 1. Check if pipelines finished (they were running at handoff)
cat logs/rerun2_frederick.log | tail -30
cat logs/rerun2_howard.log | tail -30
cat logs/rerun2_montgomery.log | tail -30

# 2. If they finished, verify formula output
python -c "
import geopandas as gpd
gdf = gpd.read_file('frontend/public/processed/counties/Frederick/scored_sites.geojson')
print(gdf['main_benefit'].value_counts())
print('Recommended:', (gdf['is_recommended']=='1').sum() if gdf['is_recommended'].dtype==object else (gdf['is_recommended']==1).sum())
"

# 3. Start frontend
cd frontend && npm run dev

# 4. If pipelines haven't finished (or failed), re-run with:
python backend/run_county_pipeline.py Frederick --force
python backend/run_county_pipeline.py Howard --force
python backend/run_county_pipeline.py Montgomery --force

# 5. Check project status
python backend/project_status.py
```
