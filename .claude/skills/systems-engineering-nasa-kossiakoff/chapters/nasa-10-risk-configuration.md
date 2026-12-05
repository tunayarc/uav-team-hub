# NASA Ch 6.4–6.5: Technical Risk Management and Configuration Management
*Source: NASA SP-2016-6105 Rev2, Sections 6.4–6.5; Appendix M (CM plan outline)*

## Core Idea
- **Risk management** at NASA combines two processes. **Risk-Informed Decision Making (RIDM)** uses risk and uncertainty to *select* alternatives and set performance requirements. **Continuous Risk Management (CRM)** *manages* risks to the chosen baseline through implementation.
- **Configuration management (CM)** maintains the integrity and traceability of baselines throughout the life cycle.

## Frameworks Introduced
- **Risk = scenario × likelihood × consequence**:
  - A risk is a potential future shortfall in performance, safety, cost or schedule. It is written as a clear statement: "Given [condition], there is a possibility that [departure] will occur, leading to [consequence]".
- **RIDM** (NASA/SP-2010-576): for direction-setting decisions such as design choices.
  - Identify alternatives.
  - Perform risk analysis of each, characterizing uncertainty in the performance measures.
  - Make a risk-informed selection, deliberating on uncertainty and preferences.
  - The selected alternative's risks are handed to CRM.
- **CRM cycle**:
  1. **Identify**: sources, risk statements.
  2. **Analyze**: likelihood, consequence, timeframe; prioritize.
  3. **Plan**: decide on mitigate, accept, watch or research; define triggers.
  4. **Track**: monitor indicators and mitigation progress.
  5. **Control**: execute plans, close or re-plan.
  6. **Communicate and document**: throughout every step.
- **Technical risk management activities**:
  1. Prepare a strategy.
  2. Identify technical risks.
  3. Conduct technical risk assessment.
  4. Prepare for risk mitigation.
  5. Monitor risk status.
  6. Implement mitigation.
  7. Capture work products.
- **Risk matrix (5×5 likelihood × consequence)**: used to display and prioritize risks, typically colour-coded green, yellow and red.
- **CM functions**:
  1. **CM planning and management**: the CM plan (App M).
  2. **Configuration identification**: select configuration items (CIs), define baselines, number documents and parts.
  3. **Configuration change management**: change requests → impact assessment → CCB decision → implementation → verification.
  4. **Configuration Status Accounting (CSA)**: record the current configuration and the history of changes.
  5. **Configuration verification and audits**:
     - Functional configuration audit: does the product meet its requirements?
     - Physical configuration audit: does the documentation match the as-built product?
- **Baselines evolve through the life cycle**: functional (requirements), allocated (design-to), product (build-to and as-built).

## Key Concepts
- **RIDM**: risk-informed decision making, applied when choosing among alternatives.
- **CRM**: continuous risk management, applied to the chosen baseline over time.
- **Risk statement**: a condition → departure → consequence formulation.
- **Mitigation / acceptance / watch / research**: the four basic risk handling options.
- **Configuration item (CI)**: a product element designated for configuration control.
- **CCB**: the Configuration Control Board that approves changes to baselines.
- **Class I / Class II change**: Class I affects form, fit, function, cost, schedule or interfaces and needs CCB approval. Class II is minor, such as documentation corrections.
- **CSA**: configuration status accounting, the record of what the configuration is and how it changed.

## Mental Models
- **Use RIDM to pick, CRM to protect**: risk analysis during trade studies prevents choosing an alternative whose uncertainty is unacceptable. CRM then keeps the chosen path healthy.
- **Write risks as conditional statements**: "If the GPS loses fix during the drop run, then the release point error may exceed 5 m, leading to mission failure". This form exposes the trigger, the mechanism and the impact.
- **If it isn't baselined, it isn't controlled; if it isn't controlled, it will drift**: CM is what makes "the design" a single, knowable thing.

## Anti-patterns
- **Risk register as a one-time list**: risks are identified once and never tracked, so mitigation never happens.
- **Vague risks** ("schedule risk", "weight risk"): no trigger, no mechanism, no action.
- **Uncontrolled firmware or CAD versions**: nobody knows which parameter file flew. Flight logs cannot be correlated to a configuration.

## Worked Example
*Applied illustration: a risk register fragment for a student UAV:*

| ID | Risk statement | L (1–5) | C (1–5) | Handling | Trigger / indicator | Owner |
|---|---|---|---|---|---|---|
| R1 | Given a 50% payload mass fraction, the payload release may shift CG outside the stable range, causing loss of control after release | 3 | 5 | Mitigate: place payload CG within ±1 cm of aircraft CG; verify static margin in both states | CG measurement out of window | Structures lead |
| R2 | Given a COTS release servo, vibration may cause premature release | 2 | 4 | Mitigate: mechanical latch + vibration test | Bench vibration test fails | Payload lead |
| R3 | Given limited flight-test time, failsafe logic may be untested in flight | 3 | 4 | Mitigate: SITL fault injection, then a staged flight test | SITL test coverage < 100% of failsafes | Avionics lead |

**CM rules** for the same team:
- Every flight uses a tagged Git commit for firmware, parameters and scripts.
- CAD is versioned.
- Each flight log records the configuration ID.
- Changes after CDR go to a short CCB (leads + SE).

## Key Takeaways
1. Use RIDM to choose among alternatives using uncertainty; use CRM to manage the chosen baseline.
2. Write risks as condition → departure → consequence, with likelihood, consequence, handling, trigger and owner.
3. Track and re-assess risks continuously. Close them with evidence.
4. CM has five functions: plan, identify, change control, status accounting, verify/audit.
5. Tie every test and flight to a configuration ID so evidence stays valid.

## Connects To
- **NASA Ch 6.8**: decision analysis, where RIDM lives.
- **NASA Ch 6.2**: requirements change control uses the same CCB.
- **Kossiakoff Ch 12**: risk likelihood and criticality tables, risk cube; Kossiakoff warns against multiplying them into one score.
- **Kossiakoff Ch 15**: functional, allocated and product baselines.
