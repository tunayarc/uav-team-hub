# Kossiakoff Ch 11: Decision Analysis and Support
*Source: Kossiakoff et al., 3rd ed., Ch 11*

## Core Idea
SE decisions range from **structured** to **semi-structured** to **unstructured**. The decision process (stable since the 1970s) has four phases:
1. Preparation and research (intelligence)
2. Model design and evaluation
3. Choosing among alternatives
4. Implementation

Models (schematic, mathematical, physical), **simulation** and **trade-off analysis** support the decisions. A formal trade-off follows **seven steps** and ends with a sensitivity check of the result.

## Frameworks Introduced
- **Decision framework**: structured (routine, understood) ↔ semi-structured ↔ unstructured (atypical, intuitive, subjective). Formality scales with type and complexity.
- **Three model categories**:
  - **Schematic models**: block diagrams, FFBDs, IDEF0, functional flow process diagrams, UML/SysML diagrams.
  - **Mathematical models**: equations; they also serve as "sanity checks" on complex simulations.
  - **Physical models**: test models, mock-ups, prototypes.
- **Simulation types**:
  - Operational simulations (war games).
  - **System effectiveness simulations**: compare architectures in concept development; balance fidelity against cost.
  - Physics-based simulations: vehicle dynamics; they save enormous development time.
  - **HWIL (hardware-in-the-loop)**: real hardware coupled to a simulated dynamic environment.
  - **Environmental simulations**: stress conditions.
  - Computer-aided engineering tools.
  - Managing the simulation effort is an SE responsibility; simulations can be systems in their own right.
- **The 7-step trade-off**:
  1. Define the objective.
  2. Identify qualified alternative candidates.
  3. Define selection criteria in the form of MOEs.
  4. Assign weights to the criteria, e.g., by **pair-wise comparison** or AHP.
  5. Identify or develop a value rating for each criterion. Three methods:
     - **Subjective value**: a 1–5 grading scale. A failing candidate may get 0 or a negative score.
     - **Step function**: measured value → discrete score bands.
     - **Utility function**: a continuous mapping from the measured value to 0–1.
  6. Calculate comparative scores and combine them, e.g., as a weighted sum.
  7. Analyze the basis and robustness of the results, e.g., with **sensitivity analysis**.
  - Also: reject alternatives that fail an essential requirement; delete MOEs that do not discriminate; limit the precision of the values to the least accurate quantity; look at the whole score *profile*. If the winner is not decisively superior, more analysis is needed. Numerical results exaggerate the impression of accuracy.
- **Four evaluation methods**:
  - **MAUT (multi-attribute utility theory)**: utility functions per criterion → unitless values → combined total.
  - **AHP (analytical hierarchy process)**: pair-wise comparisons of criteria and alternatives produce weights and scores.
  - **Cost–benefit analysis**: effectiveness per unit cost, often with modelling and simulation.
  - **QFD (Quality Function Deployment)**: the "House of Quality" matrix relating customer needs → specifications → components → importance.

## Key Concepts
- **Structured / unstructured decision**: routine with known methods / novel with subjective judgment.
- **Trade-off (trade study)**: a formal selection of the best of two or more alternatives against weighted criteria.
- **Weight**: the relative importance of a criterion; weights sum to 1.
- **Value rating / utility**: the criterion performance mapped to a common unitless scale.
- **Utility function**: a curve mapping a measured value to utility in [0, 1]. It can be linear, concave, convex or S-shaped.
- **Sensitivity analysis**: tests whether the ranking is invariant to small changes in weights or scores. For example, zero out one weight at a time.
- **HWIL**: hardware-in-the-loop simulation.

## Mental Models
- **Never add apples and kilograms**: normalize every criterion to utility before weighting.
- **Weights come from stakeholders, rationale comes in writing**: record why A is more important than B.
- **The answer is only as good as its sensitivity**: if zeroing one weight flips the winner, the decision rests on that one criterion. Know it and say it.

## Anti-patterns
- **Weighted sums of raw units**, e.g., adding metres and dollars.
- **Hidden bias in weights**: assigning weights after seeing the scores.
- **False precision**: reporting 3.847 vs. 3.812 as a meaningful difference.
- **Trade studies without discriminating criteria**: if all alternatives score the same on a criterion, drop it.

## Worked Example
*From the chapter (paraphrased): choosing a patient processing station layout (Alternatives A, B, C).*

- **Criteria (MOEs)**: patient waiting time (min), patient throughput (patients/h), staff workload (number of staff), footprint (sq ft).
- **Step 4 – pair-wise weights** (row value = how much more important the row criterion is than the column; reciprocal below the diagonal). Row sums are normalized:

  | | Wait | Throughput | Workload | Footprint | Row sum | Weight |
  |---|---|---|---|---|---|---|
  | Wait | 1 | 3 | 3 | 5 | 12.00 | 0.46 |
  | Throughput | 1/3 | 1 | 1/3 | 3 | 4.67 | 0.18 |
  | Workload | 1/3 | 3 | 1 | 3 | 7.33 | 0.28 |
  | Footprint | 1/5 | 1/3 | 1/3 | 1 | 1.87 | 0.07 |
  | | | | | | **25.87** | |

  Each weight = row sum / 25.87. (This is a simple approximation of AHP's eigenvector method.)
- **Steps 5–6**: utility functions convert each alternative's measured values to 0–1, multiply them by the weights and sum.
- **Step 7 – sensitivity**: zeroing the "waiting time" weight changes the winner to Alternative A. The decision therefore hinges on waiting time, which is the most important criterion to measure accurately.

*Applied:* the same procedure for choosing an autopilot stack (ArduPilot vs. PX4 vs. custom). Use criteria such as fixed-wing maturity, team familiarity, drop-logic scripting and SITL support. Then check that the result survives zeroing each weight in turn.

## Key Takeaways
1. Match the decision's formality to its structure and impact.
2. Use schematic, mathematical and physical models, and simulations (including HWIL), deliberately.
3. Follow the 7-step trade: objective, alternatives, MOE criteria, weights, value ratings, scores, robustness.
4. Normalize with subjective, step or utility functions. Weight via pair-wise comparison or AHP.
5. Always perform sensitivity analysis. A non-decisive winner needs more analysis.

## Connects To
- **NASA Ch 6.8**: decision matrix, operational definitions, robustness of the ranking.
- **Kossiakoff Ch 8**: concept selection uses this method.
- **Kossiakoff Ch 12**: risk is a criterion and a decision input.
