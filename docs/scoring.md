# Scoring Rules

## Statewide Weight Rationale

| Component | Weight | Rationale |
|---|---|---|
| Canopy Gap | 35% | Primary indicator of tree planting need |
| Impervious Surface | 30% | Drives heat island effect and stormwater runoff |
| Heat Proxy | 20% | Derived from impervious + canopy; represents cooling need |
| Stream Buffer Need | 15% | Riparian tree planting provides disproportionate ecological benefit |

## County Grid Weight Rationale

| Component | Weight | Rationale |
|---|---|---|
| Canopy Gap | 30% | Primary site-level need indicator |
| Impervious Surface | 25% | Local heat island and runoff driver |
| Heat Proxy | 15% | Derived score — keeps weights summing to 1 |
| Stormwater/Stream | 15% | Stream-adjacent cells deliver the most stormwater benefit |
| Community Benefit | 10% | Prioritize sites near schools and parks for equity and visibility |
| Feasibility | 5% | Near-sidewalk cells are more practical to plant and maintain |

## Tree Species Recommendation Rules

Rules are applied in priority order. The first matching rule wins.

| Priority | Condition | Recommended Species |
|---|---|---|
| 1 | `distance_to_stream_m <= 100` | River birch, Sycamore, Swamp white oak |
| 2 | `impervious_score >= 75` AND `canopy_gap_score >= 70` | White oak, Black gum, Red maple |
| 3 | `is_near_sidewalk == 1` | Serviceberry, Eastern redbud, Black gum |
| 4 | `soil_drainage == "poorly drained"` | River birch, Red maple, Swamp white oak |
| 5 | `soil_drainage == "well drained"` | White oak, Black gum, Serviceberry |
| 6 | Default (no other condition matched) | White oak, Red maple, Serviceberry |

### Species Notes

| Species | Preferred Conditions |
|---|---|
| White oak | Well-drained, upland; large-growing, long-lived |
| Red maple | Adaptable; tolerates poor drainage; good urban performer |
| Black gum | Adaptable; fall color; good urban street tree |
| River birch | Riparian; tolerates wet soils; attractive bark |
| Sycamore | Riparian; very large; good for open floodplain areas |
| Swamp white oak | Riparian and wet soils; excellent wildlife value |
| Serviceberry | Small understory; near sidewalks and parks; early spring bloom |
| Eastern redbud | Small understory; urban tolerant; near sidewalks |

All species are native to Maryland or the Mid-Atlantic region.

## Normalization

All component scores are min-max normalized:

```
normalized = (value - min) / (max - min) × 100
```

If all values in a column are equal (max == min), the score defaults to 50.

Normalization is applied:
- **Statewide:** across all 24 Maryland counties
- **County grid:** across all grid cells within the county

This means scores are **relative rankings**, not absolute environmental
measurements.
