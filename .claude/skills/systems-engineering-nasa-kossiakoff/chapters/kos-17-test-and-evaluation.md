# Kossiakoff Ch 17: Test and Evaluation
*Source: Kossiakoff et al., 3rd ed., Ch 17*

## Core Idea
The integration and evaluation phase demonstrates that the system meets **all its operational requirements**. It has three parts:
- **Test planning**: issues, scenarios, equipment.
- **Developmental system testing**: *verify* that the system meets its specifications.
- **Operational test and evaluation (OT&E)**: *validate* that the system meets its operational requirements in realistic conditions, with real users.

Human factors testing and test traceability are integral. A **predictive system performance model** is needed to interpret the results.

## Frameworks Introduced
- **Developmental system testing**:
  - Objective: verify all specifications and gather evidence of operational capability.
  - Make the test environment as realistic as practicable, with all external inputs real or simulated. Exercise the effects that are impractical to reproduce with special tests. Consider the whole life cycle.
  - Plan test events carefully: combine related objectives; prepare detailed scenarios with flexibility for unexpected results.
  - Build a **predictive system performance model** (an SE-led effort) to compare against the results.
  - Team:
    - systems engineers define the test requirements and evaluation criteria;
    - test engineers conduct the tests and analyze the data;
    - design engineers design the test equipment and correct discrepancies.
  - Account for discrepancies in the schedule and respond quickly with remedial plans.
- **Operational test and evaluation**:
  - Objective: validate that the design satisfies its operational requirement; qualify it for production and use.
  - High-priority test issues:
    - new features that fix predecessor deficiencies;
    - susceptibility to severe environments;
    - interoperability with external equipment;
    - user control interfaces.
  - Essentials of effective OT&E:
    - the customer's test personnel are familiar with the system;
    - they prepare thoroughly and observe the developmental tests;
    - the scenarios make good use of the facilities;
    - procedures and analysis plans are clear;
    - operators and analysts are trained;
    - facilities are fully instrumented and representative;
    - consumables and spares are complete;
    - data acquisition is accurate;
    - human–machine interfaces get special attention;
    - safety provisions are in place;
    - development staff provide technical support;
    - reports are timely and accurate.
- **Human factors testing**:
  - Covers ergonomics (physical interface) and human factors (capabilities and limits).
  - Methods: user evaluation of prototypes, the **Bedford Workload Scale**, operator interviews, eye tracking, cognitive walk-throughs, and fault-tree-based human error analysis.
  - Good human–system interface traits: balanced workload, simple, error-tolerant, provides guidance, standardized and consistent displays.
- **Test planning and preparation**: test issues → test plan → scenarios → equipment and facility readiness → procedures. A TEMP is used at program level.
- **Test traceability**: every test traces to the requirements it verifies; every requirement traces to a test or other verification.
- **SoS testing**: harder because of unclear ownership, resources and data across the constituent systems.

## Key Concepts
- **Developmental test (DT)**: verification against specifications, by the developer.
- **Operational test and evaluation (OT&E)**: validation against operational needs, by or for the user, in realistic conditions.
- **Predictive performance model**: a model used to predict test outcomes and interpret deviations.
- **Test scenario**: a structured sequence of conditions and events for a test.
- **Bedford Workload Scale**: a subjective rating of spare mental capacity.
- **Test traceability**: the requirement ↔ test link.
- **Verification vs. validation**: built right vs. right thing built.

## Mental Models
- **Predict, then test**: a test without a predicted outcome cannot tell you whether a deviation is a failure or a model error.
- **DT asks "does it meet spec?"; OT&E asks "does it do the job for its users?"**: both are needed.
- **Human interfaces are tested, not assumed**: the operator is part of the system's performance.

## Anti-patterns
- **Tests designed to pass**: benign conditions only, no off-nominal events.
- **No pre-test prediction**: the results become unfalsifiable.
- **Ignoring the operator**: GCS screens, checklists and alerts never evaluated with real users under time pressure.

## Worked Example
*Applied illustration: UAV test campaign:*

| Stage | Type | Prediction | Success criteria |
|---|---|---|---|
| SITL Monte Carlo drop (200 runs, Dryden wind 0–8 m/s) | DT (analysis/simulation) | 90th percentile error ≈ 3.5 m | ≤ 5 m |
| Flight: 10 drops of a dummy payload | DT (test) | Same as above, ± uncertainty | ≥ 9/10 within 5 m |
| Endurance flight | DT | 75% energy used at 20 min | ≤ 75% |
| Full mission rehearsal with the competition crew, timed, with checklists | OT&E | Mission complete in time | Completed; workload rated acceptable (Bedford ≤ 3) by the GCS operator |
| Off-nominal: link loss during the mission | DT + OT&E | RTL within 1 s | Correct mode, crew response per procedure |

## Key Takeaways
1. Plan the tests: issues, scenarios, equipment, facilities, procedures (TEMP).
2. Developmental testing verifies specifications in realistic, instrumented conditions.
3. OT&E validates operational suitability with real users and realistic environments.
4. Include human factors testing and maintain test traceability.
5. Use a predictive performance model to interpret the results and manage discrepancies quickly.

## Connects To
- **NASA Ch 5.3–5.4**: verification and validation methods, test as you fly.
- **Kossiakoff Ch 16**: integration precedes T&E.
- **Kossiakoff Ch 13**: development testing and the TEMP.
