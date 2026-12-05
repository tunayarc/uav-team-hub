# NASA Appendices C–T: Checklists, Templates and Outlines
*Source: NASA SP-2016-6105 Rev2, Appendices C–T*

## Core Idea
The appendices turn the processes into reusable artifacts: checklists, matrices and document outlines. They are the fastest way to apply NASA SE on a small project. Pick the outline, fill it in at the right maturity, and review it with the checklist.

## Frameworks Introduced
- **App C — How to write a good requirement**:
  - Word convention (shall / will / should) and form ("The [product] shall…").
  - Validation checklist: clarity, completeness, compliance, consistency, traceability, correctness, functionality, performance, interfaces, maintainability, reliability, verifiability.
  - Banned vague words.
  - Two worst-case questions: "if not included?" and "if the tolerance were doubled or tripled?"
  - (Detailed in NASA Ch 4.2.)
- **App D — Requirements Verification Matrix (RVM)**: requirement ID, text, verification method, level, facility, success criteria, responsible party, results and closure.
- **App E — Validation Plan with a validation requirements matrix**: maps each stakeholder expectation or ConOps scenario to a validation activity, environment and criteria.
- **App F — Functional, timing and state analysis**: FFBDs, timeline diagrams, state/mode transitions.
- **App G — Technology Assessment/Insertion**:
  - **TRL 1–9** scale.
  - Technology Maturity Assessment over the product hierarchy.
  - **AD² (Advancement Degree of Difficulty)**: what it takes to move a technology to the required TRL.
  - Warning that "heritage" in a new environment is technology development.
- **App H — Integration Plan outline**: integration sequence, environment, verification of interfaces, roles.
- **App I — V&V Plan outline**:
  - Approach.
  - Methods.
  - Verification levels.
  - Test articles and their pedigree.
  - Facilities.
  - Qualification vs. acceptance.
  - V&V matrices.
- **App J — SEMP content outline** (annotated):
  - Purpose and scope.
  - Applicable documents.
  - Technical summary: system description, structure, product integration, planning context, boundary of the technical effort, cross references.
  - Technical effort integration (incl. contractor integration).
  - Common technical processes implementation.
  - Technology insertion.
  - Additional SE functions: system safety, engineering methods and tools, specialty engineering, **TPMs** (e.g., TBR burndown, interface change counts, mass and power margins).
  - Integration with the project plan.
  - **Compliance matrices** (tailoring against NPR 7123.1).
- **App K — Technical plans**: a list of the plans and when each matures.
- **App L — Interface Requirements**: an IRD outline covering general, physical, electrical, data, environmental and other interfaces.
- **App M — CM Plan outline**: organization, identification, change control, status accounting, audits.
- **App N — Technical peer reviews**: planning, conduct, entrance and exit criteria.
- **App P — SOW review checklist**: separates tasks (SOW) from product requirements (spec).
- **App R — HSI plan content**: how human considerations are integrated.
- **App S — ConOps outline**:
  1. Introduction (background, assumptions and constraints, scope).
  2. Documents.
  3. Description of the envisioned system (needs/goals/objectives, overview, interfaces, modes of operation, proposed capabilities).
  4. Physical environment.
  5. Support environment.
  6. Operational scenarios and use cases (nominal and off-nominal conditions).
  7. Impact considerations (environmental, organizational, scientific/technical).
  8. Risks and potential issues.
  9. Appendices and acronyms.
- **App T — SE in Phase E**: SE continues during operations, covering anomaly resolution, upgrades and configuration control of the operating system.

## Key Concepts
- **RVM**: the record that closes each requirement.
- **AD²**: advancement degree of difficulty, a measure of technology development risk.
- **Compliance matrix**: the tailoring record against NPR 7123.1 requirements.
- **Test article pedigree**: how representative a test unit is of the flight unit.
- **SOW vs. specification**: the SOW tells people what work to do; the specification says what the product must be.

## Mental Models
- **Template-first for small teams**: a filled-in 3-page version of the NASA outline beats a blank 50-page ambition.
- **Use the checklists as peer-review scripts**: give reviewers App C and App N instead of "please have a look".
- **Mature documents with the life cycle**: ConOps draft at MCR, baseline at SRR; V&V plan preliminary at PDR, baseline at CDR (see NASA Ch 3 maturity matrix).

## Anti-patterns
- **Copying the outline without content**: headings filled with boilerplate add no information.
- **Mixing SOW tasks into specs**, e.g., "the team shall test the wing". That is work, not a product requirement.
- **Skipping off-nominal scenarios in the ConOps outline section on operational scenarios**.

## Worked Example
*Applied: minimum document set for a student competition UAV, mapped to the appendices:*

| Doc | NASA template | Target length | Maturity |
|---|---|---|---|
| ConOps | App S (sections 1, 3, 4, 6) | 3–5 pages | Baseline before the preliminary report |
| Requirements + RVM | App C + App D | 1 spreadsheet | Baseline at SRR; results filled through tests |
| Mini-SEMP | App J (1, 3, 5, 7.4, 9) | 2–4 pages | At project start; update at PDR and CDR |
| ICDs | App L | 1 page per interface | Preliminary at PDR, baseline at CDR |
| V&V + integration plan | App I + App H | 3–5 pages | Preliminary at PDR, baseline at CDR |
| Risk register + CM rules | NASA Ch 6.4–6.5 / App M | 1 sheet + 1 page | Continuous |
| TRL table | App G | 1 table | At PDR |

## Key Takeaways
1. Use App C to write and review requirements, and App D to close them.
2. Use App S for the ConOps and App J for the SEMP. Fill only what adds information.
3. Assess technology with TRL and AD²; treat heritage in a new environment skeptically.
4. Keep SOW (work) and specification (product) separate.
5. Mature each document according to the life-cycle review schedule.

## Connects To
- **All NASA chapters**: each appendix operationalizes one or more processes.
- **Kossiakoff Ch 4**: SEMP and SEP.
- **Kossiakoff Ch 13**: TRL and risk reduction in advanced development.
