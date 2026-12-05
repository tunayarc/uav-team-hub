# NASA Ch 6.6–6.8: Technical Data Management, Technical Assessment and Decision Analysis
*Source: NASA SP-2016-6105 Rev2, Sections 6.6–6.8; Appendix N (peer reviews)*

## Core Idea
- **Technical Data Management** keeps technical data identified, protected, accessible and retained.
- **Technical Assessment** measures progress against the plans and requirements, through status reporting, TPMs and life-cycle and peer reviews.
- **Decision Analysis** is a structured, documented way to choose among alternatives under uncertainty. It typically uses a **decision matrix** with operationally defined criteria, weights and scales, plus a check on how robust the ranking is.

## Frameworks Introduced
- **Technical Data Management**:
  - Activities:
    1. Prepare for data management: plan formats, access rights, storage, export control.
    2. Collect and store technical data.
    3. Provide data to authorized users.
    4. Manage and protect the data.
    5. Capture work products.
  - Includes electronic exchange formats and proprietary or export-controlled data handling.
- **Technical Assessment**:
  - Activities:
    1. Prepare the strategy.
    2. Assess technical work productivity and product quality, using metrics, MOEs, MOPs, KPPs, TPMs and EVM.
    3. Conduct horizontal and vertical progress reviews.
    4. Capture work products.
  - Status reporting: compare actual against planned; trend the data; keep historical data.
  - **Life-cycle reviews**: MCR, SRR, MDR/SDR, PDR, CDR, PRR, SIR, TRR, SAR, ORR, FRR, PLAR, CERR, PFAR, DR, DRR. Each has purpose, timing, entrance criteria and success criteria. They are run as independent assessments with a review board.
  - **Peer reviews (App N)**: focused technical reviews of a work product by qualified peers, using defined entrance and exit criteria.
- **Decision Analysis process**:
  1. Establish guidelines: decide when formal decision analysis is needed (by criticality, cost, schedule or risk impact).
  2. Define the evaluation criteria: musts (constraints, "shall have") vs. wants (enhancing). Define weights and **operational definitions** of the scales.
  3. Identify alternative solutions, including "do nothing" where relevant. Screen out alternatives that fail the musts.
  4. Select evaluation methods and tools: trade studies, cost-benefit analysis, influence diagrams, decision trees, AHP, Borda counting, utility analysis, simulation.
  5. Evaluate the alternatives against the criteria (fill the decision matrix iteratively).
  6. Select a recommended solution and report to the decision-maker. Include assumptions, uncertainty and **robustness of the ranking**: could reducing uncertainty credibly change the winner?
  7. Capture work products: a decision report with rationale.
- **Normalization rule**: criteria with different units must be normalized to a common scale (e.g., low/medium/high, 1–3–9, or utility). The essential requirement is an **operational definition** for each scale point. For example, "high" means a probability of 67% or above.
- **Recommendation rule**:
  - Usually recommend the highest score.
  - If a lower-scoring alternative is recommended, explain why: the risks or disadvantages of the top option were not captured by the scoring, which means the criteria need fixing.
  - If the options are close, or the uncertainty could flip the ranking, present all closely ranked options.

## Key Concepts
- **KPP (Key Performance Parameter)**: a critical, usually stakeholder-level, performance capability. It typically has threshold and objective values.
- **TPM**: a tracked critical technical parameter, with a planned profile and margins (see NASA Ch 4.2).
- **EVM (Earned Value Management)**: cost and schedule performance measurement (planned value, earned value, actual cost).
- **Entrance / success criteria**: the conditions to hold a review / to pass it.
- **Decision matrix**: rows are alternatives, columns are weighted criteria, cells are normalized scores.
- **Operational definition**: a repeatable, measurable meaning for a scale value.
- **Robust decision**: a ranking that does not change under credible variations of weights or uncertain inputs.

## Mental Models
- **Assess trends, not snapshots**: a TPM within its limit but with a burning margin is a problem today.
- **A decision matrix is a thinking aid, not an oracle**: if the "winner" feels wrong, the criteria or weights are missing something. Fix the matrix and document why.
- **Always ask "what would change the answer?"**: the sensitivity and robustness check is part of the decision, not an optional extra.

## Anti-patterns
- **Undefined scales** ("good = 4"): different evaluators score inconsistently, and the result is noise dressed as data.
- **Weights chosen after scoring**: this is reverse-engineering a preferred answer.
- **Reviews without independent members or criteria**: they become status briefings rather than assessments.
- **Data scattered in personal folders**: evidence for verification is lost and decisions cannot be reconstructed.

## Worked Example
*Applied illustration: configuration decision matrix for a 4 kg, 2 kg-payload UAV.*

Criteria and weights (sum = 1), with operational scales 1–5 defined in a separate table:

| Criterion | Weight | Conventional tractor | Twin-boom pusher | Flying wing |
|---|---|---|---|---|
| CG robustness to payload drop | 0.30 | 4 | 4 | 1 |
| Payload bay access and release path | 0.20 | 3 | 5 | 2 |
| Structural mass fraction | 0.15 | 4 | 3 | 5 |
| Build/repair simplicity | 0.15 | 5 | 3 | 4 |
| Prop strike / handling safety | 0.10 | 3 | 4 | 3 |
| Aerodynamic efficiency (L/D) | 0.10 | 4 | 3 | 4 |
| **Weighted total** | | **3.85** | **3.80** | **2.75** |

The two leaders differ by 0.05, which is far less than the scoring uncertainty, so the decision is **not robust**.
- **Action**: refine the two most discriminating criteria. Run a quick CG-shift calculation with the actual payload location, and mock up the payload bay.
- **Report**: present both close options to the decision-maker (the team) with this uncertainty, per the NASA rule.

## Key Takeaways
1. Manage technical data so that evidence and decisions remain retrievable and controlled.
2. Assess progress with MOEs, MOPs, KPPs, TPMs and EVM trends, not opinions.
3. Run reviews against defined entrance and success criteria, with independent reviewers.
4. Decide with a documented decision matrix: musts screen, wants score, scales are operationally defined.
5. Check robustness. Close scores or high uncertainty mean presenting multiple options or reducing uncertainty first.

## Connects To
- **NASA Ch 3**: the review sequence across the life cycle.
- **NASA Ch 6.4**: RIDM is decision analysis that includes risk.
- **Kossiakoff Ch 11**: the 7-step trade-off process, subjective, step-function and utility value methods, MAUT, AHP, QFD, sensitivity by zeroing weights.
