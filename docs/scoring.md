# Scoring Rules

## County Grid Scoring (Two-Stage Model)

### Stage 1 — Plantability Gate

| Condition | Threshold | Action |
|---|---|---|
| Water coverage | >= 20% | Exclude cell (gate = 0) |
| Impervious coverage | >= 70% | Exclude cell (gate = 0) |
| Canopy coverage | >= 75% | Exclude cell (gate = 0) |
| Plantable land | < 10% | Exclude cell (gate = 0) — only when LULC data exists |

### Stage 2 — Component Weights

| Component | Weight | Rationale |
|---|---|---|
| Canopy Opportunity | 27% | Primary indicator: canopy gap + i-Tree stocking need |
| Heat Mitigation | 22% | Urban heat island benefit — impervious + canopy gap + road proximity |
| Stormwater Benefit | 18% | Runoff interception — impervious + stream proximity + plantable area |
| Community Benefit | 13% | Social impact — proximity to schools, parks, accessible corridors |
| Feasibility | 12% | Planting viability — stewardship, soil, plantable land, constraints |
| Long-Term Success | 8% | Survival probability — soil drainage, stewardship, access |

### Stewardship Multiplier

The stewardship readiness score acts as a continuous multiplier (0.45–1.0):

```
tree_priority_score = plantability_gate × (stewardship / 100) × weighted_sum
```

| Tier | Score | Condition |
|---|---|---|
| On public grounds | 100 | Within 50m of school or park |
| Near institution | 80 | Within 250m of school or park |
| Road corridor | 65 | Road within 100m + plantable >= 10% |
| Default | 45 | Private/unknown ownership |

---

## Priority Tiers

| Score Range | Label | Meaning |
|---|---|---|
| >= 85 | Very High Priority | Strong need + high feasibility + excellent stewardship |
| >= 70 | High Priority | Strong case on most dimensions |
| >= 55 | Medium Priority | Worth investigating and planning |
| >= 40 | Low Priority | Limited by feasibility or low need |
| > 0 | Not Recommended | Passes gate but scores too low |
| 0 | Not Plantable | Blocked by plantability gate |

Sites flagged as **Recommended** (is_recommended = 1) must score >= 55, pass the
plantability gate, have stewardship >= 50, feasibility >= 40, and plantable >= 10%.

---

## Statewide County-Level Weights

| Component | Weight | Rationale |
|---|---|---|
| Canopy Gap | 35% | Primary county-level need indicator |
| Impervious Surface | 30% | Heat island and stormwater risk driver |
| Heat Proxy | 20% | Derived from impervious + canopy — cooling need signal |
| Stream Buffer Need | 15% | Riparian planting opportunity |

---

## Step-Function Distance Score Thresholds

| Score | <= 30m | <= 75m | <= 150m | > 150m |
|---|---|---|---|---|
| road_adjacency_score | 100 | 70 | 40 | 10 |

| Score | <= 50m | <= 100m | <= 250m | > 250m |
|---|---|---|---|---|
| access_score | 100 | 70 | 40 | 10 |

| Score | <= 30m | <= 100m | <= 250m | <= 500m | > 500m |
|---|---|---|---|---|---|
| stream_buffer_score | 100 | 85 | 60 | 25 | 10 |

| Score | <= 250m | <= 500m | <= 1000m | > 1000m |
|---|---|---|---|---|
| school_score | 100 | 70 | 40 | 10 |

| Score | <= 100m | <= 250m | <= 500m | > 500m |
|---|---|---|---|---|
| park_score | 100 | 80 | 50 | 10 |

---

## Soil Suitability Scoring (SSURGO DRAINCLASS)

| Drainage Class | Score |
|---|---|
| Well drained | 90 |
| Moderately well drained | 80 |
| Somewhat excessively drained | 60 |
| Somewhat poorly drained | 55 |
| Excessively drained | 40 |
| Poorly drained | 35 |
| Very poorly drained | 20 |
| Unknown / no data | 50 |

Hydrologic group (HYDROLGRP) contributes 30% of soil_suitability_score:
B=85, A=75, C=60, D=40. Default=50 when unavailable.

`soil_suitability = 0.70 × drain_score + 0.30 × hydro_score`

---

## Tree Species Recommendation Rules

Rules applied in priority order — first match wins.

| Priority | Condition | Recommended Species |
|---|---|---|
| 1 | distance_to_stream_m <= 100 | River birch, Sycamore, Swamp white oak |
| 2 | impervious_percent >= 60 AND canopy_percent <= 30 | White oak, Black gum, Red maple |
| 3 | distance_to_road_m <= 30 | Serviceberry, Eastern redbud, Black gum |
| 4 | DRAINCLASS contains "poorly" | River birch, Red maple, Swamp white oak |
| 5 | DRAINCLASS contains "well" | White oak, Black gum, Serviceberry |
| 6 | Default | White oak, Red maple, Serviceberry |

### Species Notes

| Species | Preferred Conditions |
|---|---|
| White oak | Well-drained upland; large-growing, long-lived, high wildlife value |
| Red maple | Highly adaptable; tolerates poor drainage; excellent urban performer |
| Black gum | Adaptable; outstanding fall color; good urban street tree |
| River birch | Riparian; tolerates wet/flooded soils; attractive exfoliating bark |
| Sycamore | Riparian; very large; best for open floodplain areas |
| Swamp white oak | Riparian and seasonally wet soils; excellent wildlife value |
| Serviceberry | Small understory tree; near sidewalks and parks; early spring bloom |
| Eastern redbud | Small understory; urban-tolerant; near sidewalks and pedestrian areas |

All species are native to Maryland or the Mid-Atlantic region.
