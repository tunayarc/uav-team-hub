# NASA Ch 3: NASA Program/Project Life Cycle
*Source: NASA SP-2016-6105 Rev2, Sections 3.0–3.11*

## Core Idea
NASA projects move through **Formulation** (Pre-Phase A, A, B) and **Implementation** (C, D, E, F). The phases are separated by **Key Decision Points (KDPs)** and gated by **life-cycle reviews** that check whether the technical products have reached the maturity required for that point.

## Frameworks Introduced
- **Project life-cycle phases**:

  | Phase | Name | Purpose (paraphrased) | Typical exit review |
  |---|---|---|---|
  | Pre-A | Concept Studies | Generate a broad set of mission ideas and alternatives; assess feasibility; draft system-level requirements; identify technology needs | MCR (Mission Concept Review) |
  | A | Concept & Technology Development | Determine feasibility and desirability; set an initial baseline; final mission concept; system requirements; technology development and management plans | SRR (System Requirements Review), MDR/SDR (Mission/System Definition Review) |
  | B | Preliminary Design & Technology Completion | Define the project in enough detail to set an initial baseline; preliminary design of each end product | PDR (Preliminary Design Review) |
  | C | Final Design & Fabrication | Complete detailed design; fabricate hardware; code software | CDR (Critical Design Review), PRR (Production Readiness Review), SIR (System Integration Review) |
  | D | System Assembly, Integration & Test, Launch | Assemble and integrate hardware, software and humans; build confidence that requirements are met; launch and prepare for operations | TRR (Test Readiness Review), SAR (System Acceptance Review), ORR (Operational Readiness Review), FRR (Flight Readiness Review) |
  | E | Operations & Sustainment | Conduct the mission; maintain support | PLAR (Post-Launch Assessment Review), CERR (Critical Events Readiness Review) |
  | F | Closeout | Implement the decommissioning/disposal plan; analyze returned data | DR (Decommissioning Review), DRR (Disposal Readiness Review) |

  - When to use: to decide *what maturity* each artifact must have at a given time.
  - How: each review has entrance and exit criteria (listed in NPR 7123.1 appendices). Pass the review, then the KDP authorizes the next phase.
- **Product maturity matrix (Table 3.0-1)**: each major SE product (ConOps, requirements, SEMP, design, verification plans, etc.) has a target state per review: *initial*, *preliminary*, *baseline* or *update*.
- **Program vs. project**:
  - Programs (tightly coupled, loosely coupled, uncoupled, single-project) set direction and funding.
  - Projects deliver products.
- **Budget cycle (3.10)**: annual funding (PPBE) runs on its own clock. Technical plans must survive budget changes.
- **Tailoring (3.11)**:
  - Use a **compliance matrix** against NPR 7123.1 requirements: fully compliant, tailored or waived, each with rationale.
  - Criteria: project size, risk class, complexity, cost, criticality.
  - Ways to tailor: combine reviews, reduce document formality, merge products, use models instead of documents.

## Key Concepts
- **KDP (Key Decision Point)**: the management gate where the decision authority approves continuation to the next phase.
- **Formulation / Implementation**: the two halves of the life cycle. Approval for Implementation follows KDP C.
- **Baseline**: an approved version of a product placed under configuration control; changes require formal approval.
- **Entrance/success criteria**: the conditions a review checks before and after it is held.
- **Risk classification (A–D)**: drives tailoring and the rigor of mission assurance.
- **Technology development**: technologies needed for the mission must reach adequate maturity (typically TRL 6) by PDR.

## Mental Models
- **Think of reviews as maturity checkpoints, not presentations**: the question at PDR is "is the preliminary design mature enough that detailed design will not reveal show-stoppers?"
- **Use the product maturity matrix as a project calendar**: for each upcoming review, list which products must reach which state.
- **Tailor explicitly, never silently**: document every deviation with rationale; silent skipping creates hidden risk.

## Anti-patterns
- **Entering PDR with immature technology**: technology risk then leaks into Phases C/D, where changes are most expensive.
- **Reviews as box-checking**: holding reviews without meaningful entrance criteria produces false confidence.
- **Unplanned overlap of phases**: starting fabrication before the design is stable leads to rework and scrap.

## Worked Example
*Mapping the review sequence onto a one-year student competition UAV (applied illustration, not from the handbook):*

| Student project milestone | NASA equivalent | Evidence expected |
|---|---|---|
| Concept selection after rulebook study | MCR | ConOps, 2–3 candidate configurations, rough sizing |
| Requirements freeze | SRR | Measurable "shall" list traced to the rulebook |
| Preliminary design report | PDR | Sizing, configuration, CG/stability, power budget, component selection, risk list |
| Detailed design report | CDR | CAD, wiring diagram, FMEA, verification plan |
| First flight readiness | TRR/FRR | Ground tests passed, checklists, failsafes verified in SITL |
| Competition readiness | ORR | Mission rehearsals, spares, team roles |

The competition's own report stages (preliminary and critical design reports) map almost one-to-one onto PDR and CDR.

## Key Takeaways
1. Phases are separated by KDPs; reviews provide the technical evidence for each KDP.
2. Each SE product has a required maturity per review. Plan backward from that.
3. Technology should reach TRL 6 by PDR.
4. Tailor using a documented compliance matrix with rationale.
5. The SE Engine runs in every phase. Phases differ in output maturity, not in process.

## Connects To
- **NASA Ch 6.7 (Technical Assessment)**: how reviews are run.
- **NASA App G**: TRL scale and technology assessment.
- **Kossiakoff Ch 3**: an alternative three-stage life cycle model (concept development, engineering development, post-development).
