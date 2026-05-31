# Methodology

TreePrioritize Maryland uses a two-stage scoring model to rank every 250m × 250m
grid cell in a county for tree planting priority.

**Stage 1 — Plantability Gate:** Eliminates cells where trees cannot realistically grow.  
**Stage 2 — Priority Score:** Ranks surviving cells on six components weighted by ecological and social benefit.

All scores are derived from real public GIS data only. No values are invented.

---

## Stage 1 — Plantability Gate

Each grid cell is assigned a gate value of 1 (plantable) or 0 (not plantable).
A cell is excluded if ANY of the following are true:

| Condition | Reason |
|---|---|
| Water coverage >= 20% | No room for trees in water bodies |
| Impervious coverage >= 70% | Dominated by buildings and roads — planting not feasible |
| Canopy coverage >= 75% | Already well-treed — additional planting not needed |
| Plantable land < 10% | Insufficient ground for a new tree (only applied where LULC data exists) |

This follows the "Possible UTC" concept from Locke et al. (2010), which excludes roads,
buildings, and water from candidate planting sites.

---

## Stage 2 — Six-Component Priority Score

### Final formula

```
tree_priority_score =
    plantability_gate                       (0 or 1)
  × (stewardship_readiness_score / 100)     (0.45 – 1.0 continuous multiplier)
  × (
      0.27 × canopy_opportunity_score
    + 0.22 × heat_mitigation_score
    + 0.18 × stormwater_benefit_score
    + 0.13 × community_benefit_score
    + 0.12 × feasibility_score
    + 0.08 × long_term_success_score
    )
```

All component scores are 0–100 and are NOT normalized within the county, so scores
are directly comparable across counties.

---

### Component Definitions

#### 1. Canopy Opportunity Score (weight 0.27)

Combines two signals of tree planting need:

```
stocking_need = 100 × (1 - tree_canopy_lulc / (tree_canopy_lulc + plantable))
canopy_opportunity = 0.60 × canopy_gap + 0.40 × stocking_need
```

- **canopy_gap** = 100 - canopy_percent (from 30m canopy raster)
- **stocking_need** = i-Tree stocking need formula: how much of the "possible canopy space"
  (tree cover + plantable land) is currently unfilled? Defaults to 50 when LULC is unavailable.

Source: i-Tree Landscape stocking need formula; Locke et al. (2010).

#### 2. Heat Mitigation Score (weight 0.22)

```
heat_mitigation = 0.55 × impervious + 0.35 × canopy_gap + 0.10 × road_adjacency_score
```

High impervious cover + low canopy + proximity to roads = highest urban heat island
benefit from tree planting.

Source: USDA Forest Service UTC assessment (2021); EPA urban heat island research.

#### 3. Stormwater Benefit Score (weight 0.18)

```
stormwater_benefit = 0.45 × impervious + 0.35 × stream_buffer_score + 0.20 × plantable
```

Trees near impervious surfaces and streams intercept the most stormwater runoff.
Stream buffer score uses a step function based on riparian science thresholds.

Source: USFS riparian buffer guidelines; Chesapeake Bay stormwater research.

#### 4. Community Benefit Score (weight 0.13)

```
community_benefit = 0.45 × school_score + 0.35 × park_score + 0.20 × access_score
```

Prioritizes sites near schools and parks where trees provide the greatest visible
community benefit and educational value.

#### 5. Feasibility Score (weight 0.12)

```
feasibility = 0.35 × stewardship_readiness
            + 0.30 × plantable_percent
            + 0.20 × soil_suitability_score
            + 0.15 × constraint_avoidance
```

Can a tree club realistically plant and maintain a tree here? Soil suitability uses
real SSURGO drainage data (DRAINCLASS) when available, defaults to 50 otherwise.

#### 6. Long-Term Success Score (weight 0.08)

```
long_term_success = 0.35 × soil_suitability_score
                  + 0.25 × stewardship_readiness
                  + 0.20 × constraint_avoidance
                  + 0.20 × access_score
```

Will the tree survive and be maintained long-term? Soil drainage is the strongest
predictor — poorly-drained clay soils kill trees faster than any other site factor.

Source: Philadelphia stewardship study; USDA SSURGO soil drainage classification.

---

## Stewardship Readiness Score (Multiplier)

The stewardship score acts as a continuous multiplier (0.45–1.0) on the final score.
It reflects community capacity and public land access — two factors the Philadelphia
stewardship study found to matter as much as environmental need.

| Tier | Score | Condition |
|---|---|---|
| On public grounds | 100 | Cell centroid within 50m of a school or park |
| Near institution | 80 | Within 250m of a school or park |
| Road corridor | 65 | Road within 100m AND plantable >= 10% |
| Default | 45 | Private/unknown ownership (no parcel data available) |

---

## Step-Function Distance Scores

All distance-based scores use ecologically motivated step functions instead of
continuous 1/(d+1) formulas. Step functions produce stable, interpretable thresholds
and avoid the right-skew that causes 1/(d+1) scores to cluster near zero for most cells.

| Score | Thresholds |
|---|---|
| stream_buffer_score | <=30m=100, <=100m=85, <=250m=60, <=500m=25, else=10 |
| road_adjacency_score | <=30m=100, <=75m=70, <=150m=40, else=10 |
| access_score | <=50m=100, <=100m=70, <=250m=40, else=10 |
| school_score | <=250m=100, <=500m=70, <=1000m=40, else=10 |
| park_score | <=100m=100, <=250m=80, <=500m=50, else=10 |

---

## Soil Suitability Score

SSURGO DRAINCLASS is mapped to a planting suitability score (0–100):

| Drainage Class | Score |
|---|---|
| Well drained | 90 |
| Moderately well drained | 80 |
| Somewhat excessively drained | 60 |
| Somewhat poorly drained | 55 |
| Excessively drained | 40 |
| Poorly drained | 35 |
| Very poorly drained | 20 |

HYDROLGRP (hydrologic group) provides a secondary signal (30% weight vs. 70% for drainage class):

| Group | Score | Characteristics |
|---|---|---|
| B | 85 | Moderate infiltration — best for most trees |
| A | 75 | High infiltration — can be drought-prone |
| C | 60 | Slow infiltration — loamy |
| D | 40 | Very slow — clay-dominated, compaction risk |

Final: `soil_suitability = 0.70 × drain_score + 0.30 × hydro_score`

---

## Priority Tiers

| Score Range | Label |
|---|---|
| >= 85 | Very High Priority |
| >= 70 | High Priority |
| >= 55 | Medium Priority |
| >= 40 | Low Priority |
| > 0 | Not Recommended |
| 0 | Not Plantable |

**Recommended sites** (is_recommended = 1) must meet all of:
- tree_priority_score >= 55
- plantability_gate = 1
- stewardship_readiness_score >= 50
- feasibility_score >= 40
- plantable_percent >= 10% (when LULC data exists)

---

## Statewide Scoring (County Ranking)

County-level scoring ranks all 24 Maryland counties on four components:

```
tree_need_score =
  0.35 × canopy_gap_score
+ 0.30 × impervious_surface_score
+ 0.20 × heat_proxy_score
+ 0.15 × stream_buffer_need_score
```

All component scores are min-max normalized across all 24 counties before weighting.

---

## Research Basis

- **Locke et al. (2010)** — USDA/NRS: separates need from suitability; Possible UTC concept
- **i-Tree Landscape** — tree stocking need formula
- **USDA Forest Service UTC Assessment (2021)** — combining canopy, impervious, socioeconomic, and heat data
- **Nyelele & King (2022)** — comparison of i-Tree vs. spatial decision-support tools
- **Philadelphia stewardship study** — community capacity and public land access matter as much as environmental need
- **USFS spatial decision-support (Baltimore)** — heat, stormwater, and pollution-removal tradeoffs

---

## Coordinate Reference Systems

| CRS | EPSG | Used for |
|---|---|---|
| NAD83 / Maryland State Plane | EPSG:26985 | All distance and area calculations |
| WGS84 | EPSG:4326 | All exports and frontend files |

---

## Limitations

- 30m canopy raster may miss fine-grained urban gaps (e.g. single backyard)
- No parcel ownership data — stewardship uses proximity proxy instead of actual land access
- Climate projections not used — scores reflect current conditions only
- Equity/environmental justice layer not yet integrated
- Results identify candidate zones for review, not final planting approvals
