# NASA Ch 5.3–5.5: Product Verification, Product Validation and Product Transition
*Source: NASA SP-2016-6105 Rev2, Sections 5.3–5.5; Appendices D, E, I*

## Core Idea
- **Verification** proves the product *was done right*: objective evidence that every "shall" is met.
- **Validation** proves *the right product was done*: it meets stakeholder expectations in its intended environment, per the ConOps.
- **Transition** delivers the verified and validated product to the next level or to the user, with its documentation and enabling products.

## Frameworks Introduced
- **Four verification/validation methods**:
  - **Test**: use of the end product to obtain detailed data (instrumented measurements) to verify performance.
  - **Analysis**: mathematical modelling and analytical techniques to predict compliance from design data or lower-level results.
  - **Inspection**: visual examination of the realized product. Used for physical design features, labels, workmanship, dimensions.
  - **Demonstration**: showing that use of the end product achieves the requirement. Observation only, little instrumentation.
- **Verification vs. qualification vs. acceptance vs. certification**:

  | Activity | Purpose | How often |
  |---|---|---|
  | Verification | Confirm all specified requirements are met (test, analysis, inspection, demonstration) | Once per design |
  | Qualification | Show the *design* works at the extremes of the environmental envelope, with margin | Once per design (qualification unit) |
  | Acceptance | Show each *built unit* conforms to the verified design (workmanship) | Every unit |
  | Certification | Audit the body of evidence; the authority certifies for flight or use | Once per design |

- **Verification process activities**:
  1. Prepare: the verification plan and procedures, the article, the environment and the success criteria.
  2. Perform verification.
  3. Analyze the results, including discrepancies and nonconformances.
  4. Prepare a verification report.
  5. Capture work products.
- **Requirements Verification Matrix (App D)**: for each requirement, list the ID, text, method (T/A/I/D), level, facility, success criteria and result. This is the master record that every "shall" was closed.
- **"Test as you fly, and fly as you test"**:
  - Test in the flight configuration and environment.
  - Any deviation from flight configuration is documented and justified.
  - Operate in flight as the system was tested.
- **Validation**: same methods, but against stakeholder expectations, MOEs and the ConOps. It is ideally done with real users in the operational environment or a high-fidelity simulation of it.
- **Validation plan (App E)**: uses a matrix that maps each stakeholder expectation or ConOps scenario to a validation activity.
- **Product Transition**: prepare the product, the documentation and the enabling products (packaging, handling, storage, training, spares). Deliver to the next level or to the end user, and confirm readiness at the receiving site.

## Key Concepts
- **Verification testing**: the formal "for the record" tests against the approved requirements, using instrumentation.
- **Validation testing**: tests in operational or realistic conditions, with representative users, against expectations.
- **Discrepancy / nonconformance**: a result that departs from the expected; it is recorded, dispositioned and closed.
- **Qualification unit / protoflight**: a dedicated unit tested to qualification levels, or a flight unit tested at reduced qualification levels with shorter durations.
- **Acceptance Data Package**: the evidence that ships with each built unit.
- **V&V plan (App I)**: describes how and when each requirement and expectation will be verified and validated.
- **Success criteria**: pass/fail thresholds defined *before* the test.

## Mental Models
- **Verification asks "did we build it right?"; validation asks "did we build the right thing?"**: a product can pass every "shall" and still fail the user if the requirements were wrong.
- **Choose the cheapest method that gives adequate confidence**: analysis or inspection where adequate; test for critical, uncertain or safety-related items.
- **Decide success criteria before testing**: otherwise results get rationalized after the fact.

## Anti-patterns
- **Testing in a non-flight configuration without documenting it**: different firmware, ballast or harness invalidates the evidence.
- **Validation skipped because verification passed**: it misses wrong or missing requirements.
- **Undisposed anomalies**: "it only happened once" is a classic precursor to failure.
- **Verification by "it flew fine once"**: a single demonstration is not statistical evidence for a percentile-type requirement.

## Worked Example
*Applied illustration: a fragment of a Requirements Verification Matrix for a student UAV:*

| ID | Requirement (short) | Method | Level | Success criteria | Evidence |
|---|---|---|---|---|---|
| SYS-01 | MTOM ≤ 4.0 kg | Inspection (weigh) | System | Scale reading ≤ 4.00 kg in flight config | Photo + log |
| SYS-02 | Endurance ≥ 20 min with 25% reserve | Analysis + Test | System | Power model; flight log energy ≤ 75% after 20 min | Analysis report + 2 flight logs |
| SYS-03 | RTL within 1 s after 2 s link loss | Test (SITL + flight) | Software/System | Mode change logged ≤ 1 s, 10/10 trials | SITL report + flight log |
| PAY-01 | Release latency ≤ 50 ms | Test (bench, oscilloscope) | Subsystem | Max of 20 trials ≤ 50 ms | Bench report |
| SYS-04 | Drop error ≤ 5 m (90%) | Analysis (Monte Carlo) + Test | System | ≥ 9/10 drops within 5 m; MC 90th percentile ≤ 5 m | MC report + field log |
| STR-01 | Wing survives 1.5 × limit load | Test (sandbag) | Subsystem | No failure or permanent deformation | Test video + report |

Validation (against expectations): a full competition-style mission rehearsal with the team's real operators, timings and checklists. Note any gap between "requirements passed" and "mission actually works".

## Key Takeaways
1. Verify every "shall" with a method (T/A/I/D) and recorded evidence in a verification matrix.
2. Validate against expectations and the ConOps with realistic users and environments.
3. Distinguish qualification (design, once, at the extremes) from acceptance (each unit, workmanship).
4. Test as you fly. Document every configuration deviation.
5. Record, disposition and close every anomaly.

## Connects To
- **NASA Ch 4.2**: verifiable requirements make verification possible.
- **NASA Ch 6.7**: TRR, SAR, ORR and FRR review the V&V evidence.
- **Kossiakoff Ch 17**: developmental vs. operational test and evaluation.
