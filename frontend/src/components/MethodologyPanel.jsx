import React from "react";

export default function MethodologyPanel() {
  return (
    <div className="methodology-panel">
      <h2>Methodology</h2>
      <p>
        TreeGIS Maryland uses only real public datasets.
      </p>

      <section>
        <h3>Statewide County Scoring</h3>
        <p>Each county receives a Tree Need Score (0–100):</p>
        <pre>{`Tree Need Score =
  0.35 × Canopy Gap Score
+ 0.30 × Impervious Surface Score
+ 0.20 × Heat Proxy Score
+ 0.15 × Stream Buffer Need Score

Heat Proxy Score =
  0.6 × Impervious Surface Score
+ 0.4 × Canopy Gap Score`}</pre>
        <p>
          All component scores are min-max normalized across all 24 Maryland
          counties before weighting.
        </p>
      </section>

      <section>
        <h3>County Grid Scoring</h3>
        <p>
          Each 250m × 250m grid cell receives a Tree Priority Score (0–100):
        </p>
        <pre>{`Tree Priority Score =
  0.30 × Canopy Gap Score
+ 0.25 × Impervious Surface Score
+ 0.15 × Heat Proxy Score
+ 0.15 × Stormwater / Stream Score
+ 0.10 × Community Benefit Score
+ 0.05 × Feasibility Score`}</pre>
        <ul>
          <li>
            <strong>Community Benefit:</strong> weighted proximity to schools
            (60%) and parks (40%)
          </li>
          <li>
            <strong>Feasibility:</strong> whether the cell is near a sidewalk /
            road edge (suitable for street trees)
          </li>
          <li>
            <strong>Stormwater:</strong> inverse distance to nearest stream
          </li>
        </ul>
      </section>

      <section>
        <h3>Tree Species Recommendations</h3>
        <p>Rules applied in priority order:</p>
        <ol>
          <li>
            Distance to stream ≤ 100m → River birch, Sycamore, Swamp white oak
          </li>
          <li>
            Impervious score ≥ 75 AND canopy gap ≥ 70 → White oak, Black gum,
            Red maple
          </li>
          <li>
            Near sidewalk → Serviceberry, Eastern redbud, Black gum
          </li>
          <li>
            Poorly drained soils → River birch, Red maple, Swamp white oak
          </li>
          <li>Well drained soils → White oak, Black gum, Serviceberry</li>
          <li>Default → White oak, Red maple, Serviceberry</li>
        </ol>
      </section>
    </div>
  );
}
