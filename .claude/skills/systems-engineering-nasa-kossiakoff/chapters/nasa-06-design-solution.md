# NASA Ch 4.4: Design Solution Definition
*Source: NASA SP-2016-6105 Rev2, Section 4.4; Appendix G (technology assessment)*

## Core Idea
Design Solution Definition turns the logical architecture and derived requirements into a **specific design**. The team defines alternatives, analyzes each, selects the best through trade studies and fully describes the chosen design (specs, drawings, models). It also identifies the enabling products and assesses technology maturity, then baselines the design.

## Frameworks Introduced
- **Process activities**:
  1. Define alternative design solutions. This is an iterative "doctrine of successive refinement" spiral: identify and quantify goals → create concepts → do trade studies → select a concept → increase resolution → repeat.
  2. Create alternative design concepts: as wide a range as the charter allows.
  3. Analyze each alternative: performance, cost, schedule, risk and technology maturity.
  4. Select the best design solution (via Decision Analysis, NASA Ch 6.8).
  5. Generate the full design description (specifications, ICDs, drawings, models, software design).
  6. Verify the design solution: does the *design* satisfy the requirements on paper?
  7. Validate the design solution: will the design meet stakeholder expectations in the ConOps?
  8. Identify the enabling products needed, such as test, manufacturing and ground support equipment.
  9. Baseline the design solution.
  10. Capture work products.
- **Doctrine of successive refinement**: each loop increases resolution. Keep multiple concepts while the information to choose is lacking; narrow down as analysis matures.
- **Technology Maturity Assessment and TRL (App G)**:
  - **TRL 1**: basic principles observed.
  - **TRL 2**: concept or application formulated.
  - **TRL 3**: analytical and experimental proof of the critical function.
  - **TRL 4**: component or breadboard validated in the lab.
  - **TRL 5**: component or breadboard validated in a relevant environment.
  - **TRL 6**: system or subsystem model or prototype demonstrated in a relevant environment.
  - **TRL 7**: system prototype demonstrated in the operational environment.
  - **TRL 8**: actual system completed and "flight qualified" through test and demonstration.
  - **TRL 9**: actual system "flight proven" through successful mission operations.
- **The heritage trap**: modified heritage hardware, or heritage hardware used in a new environment or architecture, must be treated as *technology development*. Its maturity is routinely overestimated.
- **The systems engineer as "outsider"**: designers become attached to their designs. The SE stays objective, especially about technology maturity.

## Key Concepts
- **Design solution**: the selected concept plus its complete description (specs, drawings, ICDs, models).
- **Trade study**: a structured comparison of alternatives against weighted criteria.
- **Technology Readiness Level (TRL)**: a 1–9 scale of technology maturity.
- **Advancement Degree of Difficulty (AD²)**: an estimate of the effort and risk to advance a technology to the needed TRL (App G).
- **Design verification vs. design validation**: verification checks that the design meets the requirements; validation checks that it meets the expectations.
- **Enabling products**: test equipment, tooling, simulators, GSE and training that the end product needs.
- **Specification tree**: the hierarchy of specs that describe the design down to buildable items.

## Mental Models
- **Treat "it worked on the last project" as TRL ≤ 5 until proven in this environment**: the change of environment or architecture resets maturity.
- **Use successive refinement to avoid premature commitment**: keep 2–3 concepts alive until analysis discriminates between them.
- **Think of the design description as the contract with the builders**: if it is not written down, it is not designed.

## Anti-patterns
- **Falling in love with a concept**: the selection then rationalizes the favourite instead of comparing honestly.
- **Ignoring technology development cost and schedule**: requirements set without understanding needed technology put the project at risk.
- **Forgetting enabling products**: for example, there is no jig to measure CG, no test stand for the motor, no simulator for the autopilot.

## Worked Example
*Applied illustration of successive refinement and TRL for a student UAV:*

- **Loop 1** (concept): conventional tail vs. twin-boom vs. flying wing. Rough sizing (W/S, AR, P/W) for each. The flying wing is dropped because the 50% payload mass fraction and the CG shift on payload drop exceed its narrow CG range.
- **Loop 2** (preliminary): conventional vs. twin-boom with pusher. A trade on payload access, CG stability, propeller safety, structural mass and build complexity selects one.
- **Loop 3** (detailed): component selection, CAD and stability derivatives.

TRL check on critical items:

| Item | Claimed | Honest TRL for our mission | Action |
|---|---|---|---|
| Off-the-shelf autopilot (ArduPlane) | 9 | 9 for flying; 5 for our custom drop logic | SITL + ground test + incremental flight tests |
| Payload release servo latch | "simple" | 4 (bench only) | Vibration + release test at flight speed |
| Custom carbon wing spar | — | 3–4 | Static load test to 1.5 × limit load |

## Key Takeaways
1. Generate multiple alternatives, analyze them on performance, cost, schedule and risk, then select with a documented trade.
2. Refine iteratively; increase resolution only as decisions require.
3. Assess TRL honestly, especially for heritage or COTS items used in a new environment.
4. Verify the design against requirements *and* validate it against the ConOps before baselining.
5. Identify enabling products early. They are often the schedule's critical path.

## Connects To
- **NASA Ch 6.8**: decision analysis method for the selection.
- **NASA Ch 5.1**: the design is then implemented (make, buy or reuse).
- **Kossiakoff Ch 8, 11, 13**: evaluation and selection, trade-off analysis, advanced development and risk reduction.
