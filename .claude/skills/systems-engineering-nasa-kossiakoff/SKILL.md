---
name: systems-engineering-nasa-kossiakoff
description: "Knowledge base from the NASA Systems Engineering Handbook (SP-2016-6105 Rev2) and Kossiakoff et al., Systems Engineering Principles and Practice (3rd ed., 2020). Use for SE life cycle, requirements, ConOps, functional analysis, architecture, MBSE, trade studies, risk, V&V, integration and CM, or applying them to a project such as a UAV."
---

<!-- argument-hint: [topic, framework name, or chapter id like nasa-04 / kos-11] -->

# Systems Engineering — NASA SE Handbook (Rev2, 2016) + Kossiakoff, *Systems Engineering Principles and Practice* (3rd ed., 2020)
**Authors**: NASA (Hirshorn, ed.) | Kossiakoff, Seymour, Flanigan, Biemer | **Pages**: ~297 + ~661 | **Chapter files**: 32 | **Generated**: 2026-11-30

## How to Use This Skill
- **Without arguments**: use the core frameworks below.
- **With a topic** (e.g., `requirements`, `trade study`, `TRL`, `integration`): find it in the Topic Index and read that chapter file before answering.
- **With a chapter id** (`nasa-04`, `kos-12`): load that file from `chapters/`.
- **Applying to a project**: walk through the cheatsheet's process selector, then apply the matching patterns (`patterns.md`).
- Answer in the user's language, keeping English technical terms. Paraphrase; never reproduce book text at length.

---

## Core Frameworks & Mental Models

**1. NASA SE Engine — 17 common technical processes** (nasa-01). Apply them *recursively* down the product hierarchy and *iteratively* at each level.
- **System Design** (top-down): (1) Stakeholder Expectations → (2) Technical Requirements → (3) Logical Decomposition → (4) Design Solution.
- **Product Realization** (bottom-up): (5) Implementation → (6) Integration → (7) Verification → (8) Validation → (9) Transition.
- **Technical Management** (continuous): (10) Planning, (11) Requirements Mgmt, (12) Interface Mgmt, (13) Risk, (14) CM, (15) Data Mgmt, (16) Technical Assessment, (17) Decision Analysis.

**2. Two life-cycle models** (nasa-02, kos-03):
- NASA: Pre-A (concept) → A (concept and technology) → B (preliminary design) → C (final design and fabrication) → D (assembly, integration, test, launch) → E (operations) → F (closeout). KDPs separate the phases.
- Review sequence: MCR → SRR → MDR/SDR → PDR → CDR → SIR → TRR → SAR/ORR/FRR. Critical technology should reach **TRL 6 by PDR**.
- Kossiakoff: Concept Development (needs analysis → concept exploration → concept definition: **A-Spec**) → Engineering Development (advanced development: **B-Spec** → engineering design → integration and evaluation) → Post-Development (production → operation and support).

**3. Kossiakoff SE Method** (kos-03). Repeat these four steps in every phase, at the level that phase works at:
1. Requirements analysis.
2. Functional definition.
3. Physical definition (consider all viable alternatives, define criteria, define interfaces).
4. Design validation.

**4. Expectations before requirements** (nasa-03, kos-05):
- NGOs (Need → Goals → Objectives).
- A shallow **objectives tree** (stop at verifiable objectives).
- A **ConOps** with nominal *and off-nominal* scenarios, timelines, the human role and fault management. It defines *what*, never *how*.
- **MOEs** = the stakeholder's success criteria.

**5. Good requirements** (nasa-04, App C):
- Form: "The [product] shall [verb] [value ± tolerance] [conditions]". One thought each.
- Each has a rationale, a unique ID, a parent trace and a verification method (Test / Analysis / Inspection / Demonstration).
- No vague words (fast, light, robust, adequate, user-friendly…).
- **shall** = requirement, **will** = fact, **should** = goal.
- TBR (with an owner and a date) beats TBD.
- "Operator shall…" belongs in the ConOps; tasks for people belong in the SOW.
- **MOE → MOP → TPM**: stakeholder view → quantitative supplier measures → the few critical measures trended against margins.
- Requirement hierarchy (kos-06): operational → system → performance → component.

**6. Functional analysis and architecture** (nasa-05, kos-07, kos-09):
- Use verb-noun functions; model them with FFBD (flow), IDEF0 (ICOM: inputs left, controls top, outputs right, mechanisms bottom) or an N² matrix (interfaces).
- Allocate performance with **budgets and margins**.
- Build **functional → physical → allocated** architectures. In the allocation matrix, no function may be unallocated and no component purposeless.
- Start from a **context diagram**. Generate alternatives with a **morphological box**.
- Architecture's first purpose is to communicate. Use operational, logical and physical views for the matching audiences.

**7. Design and decisions** (nasa-06, nasa-11, kos-08, kos-11):
- Successive refinement: keep 2–3 concepts alive until the analysis discriminates. The SE stays an "outsider" to designer attachment.
- **7-step trade study**:
  1. Objective.
  2. Alternatives (screen with the musts).
  3. Criteria as MOEs.
  4. Weights set *before* scoring (pair-wise comparison or AHP).
  5. Value ratings (subjective, step or **utility function**) with operational definitions.
  6. Weighted scores.
  7. **Sensitivity analysis**.
- A non-decisive winner → refine the analysis or present the close options.
- Evaluate concepts on performance, cost/schedule (life-cycle cost) **and** risk.
- Assess technology maturity honestly. Heritage hardware in a new environment counts as technology development.

**8. Risk** (nasa-10, kos-12):
- NASA: **RIDM** to choose among alternatives; **CRM** (identify → analyze → plan → track → control, with communicate/document throughout) to protect the baseline.
- Write risks as "Given [condition], [departure] may occur, leading to [consequence]".
- Kossiakoff: rate **likelihood** and **criticality** separately with defined tables. Don't multiply them into one number.
- Mitigations: reviews, special oversight, special analyses and tests, rapid prototyping, **relief of excessive requirements**, **fallback alternatives**.
- A chain of N independent steps succeeds with probability (1 − Pᵢ)ᴺ.
- Buy down risk early, in advanced development (kos-13): prototype what is new in function, implementation, production method or extension, and complex interfaces.

**9. Realization and proof** (nasa-07, nasa-08, kos-15, kos-16, kos-17):
- **Make, buy or reuse**: reused items must be re-verified for the new environment.
- **Integration**: bottom-up, top-down with stubs (SITL/HIL are stubs), or big-bang. Sequence by DSM dependencies and test at every step.
- **Verification** ("built right", against the spec, DT) vs. **validation** ("right thing", against the ConOps with users, OT&E).
- **Qualification** = the design at the environmental extremes, once. **Acceptance** = each unit's workmanship.
- **Test as you fly.** Predict before testing. Keep an RVM.
- Engineering design: PDR (interfaces, risks, long-lead items, trades) → CDR (build-to).
- Reliability: series R = ∏Rᵢ; parallel R = 1 − ∏(1 − Rᵢ); R = e^(−t/MTBF); A = MTBF/(MTBF + MTTR).

**10. Control** (nasa-09, nasa-10, kos-04, kos-15):
- WBS derived from the PBS (include SE, integration and test elements). Manage the critical path.
- SEMP states how SE is done here, including tailoring via a compliance matrix.
- Bidirectional traceability.
- Interfaces defined in IRD/ICDs with a single owner.
- **CM**: identify CIs; baselines functional → allocated → product; CCB change control; status accounting; audits.
- Log the configuration ID with every test and flight.

**11. MBSE** (kos-10):
- One authoritative descriptive model replaces drifting documents.
- SysML diagrams: requirements, BDD, IBD, parametric, activity, sequence, state machine, use case, package.
- Start modelling at inception and pair the tool with a method (e.g., Capella with Arcadia: OA → SA → LA → PA).
- The DoD Digital Engineering Strategy calls for an "authoritative source of truth".

---

## Chapter Index

| # | Title | Key Frameworks |
|---|---|---|
| [nasa-01](chapters/nasa-01-fundamentals.md) | NASA 1–2 Fundamentals of SE | SE Engine (17 processes), recursion/iteration, PBS, enabling products, competency model |
| [nasa-02](chapters/nasa-02-life-cycle.md) | NASA 3 Program/Project Life Cycle | Phases Pre-A–F, KDPs, review sequence, product maturity, tailoring/compliance matrix |
| [nasa-03](chapters/nasa-03-stakeholder-expectations.md) | NASA 4.0–4.1 Stakeholder Expectations | NGOs, ConOps (off-nominal), DRMs, MOEs |
| [nasa-04](chapters/nasa-04-technical-requirements.md) | NASA 4.2 Technical Requirements | shall/will/should, App C checklist, MOP/TPM, rationale, TBR |
| [nasa-05](chapters/nasa-05-logical-decomposition.md) | NASA 4.3 Logical Decomposition | Functional analysis, architecture models, FFBD, N², budgets |
| [nasa-06](chapters/nasa-06-design-solution.md) | NASA 4.4 Design Solution | Successive refinement, trades, TRL 1–9, heritage trap |
| [nasa-07](chapters/nasa-07-implementation-integration.md) | NASA 5.0–5.2 Implementation & Integration | Make/buy/reuse, integration strategy |
| [nasa-08](chapters/nasa-08-verification-validation-transition.md) | NASA 5.3–5.5 V&V & Transition | T/A/I/D, qualification vs. acceptance, RVM, test as you fly |
| [nasa-09](chapters/nasa-09-planning-requirements-interfaces.md) | NASA 6.1–6.3 Planning, Req. Mgmt, Interfaces | SEMP, WBS from PBS, traceability, IRD/ICD |
| [nasa-10](chapters/nasa-10-risk-configuration.md) | NASA 6.4–6.5 Risk & CM | RIDM + CRM, risk statements, CM functions, baselines |
| [nasa-11](chapters/nasa-11-data-assessment-decision.md) | NASA 6.6–6.8 Data, Assessment, Decision | TPM/KPP/EVM, reviews, decision matrix, operational definitions, robustness |
| [nasa-12](chapters/nasa-12-appendices-templates.md) | NASA Appendices C–T | RVM, V&V plan, SEMP outline, ConOps outline, ICD, CM plan, AD² |
| [kos-01](chapters/kos-01-se-and-modern-systems.md) | K1 SE and Modern Systems | 3-D systems engineer, perspectives, T-model career |
| [kos-02](chapters/kos-02-structure-of-complex-systems.md) | K2 Structure of Complex Systems | Hierarchy, 4 functional elements, 6 component types, connect/isolate/convert interfaces |
| [kos-03](chapters/kos-03-system-development-process.md) | K3 System Development Process | 3 stages/8 phases, A/B-Spec, 4-step SE method, unk-unks |
| [kos-04](chapters/kos-04-se-management.md) | K4 SE Management | WBS (5 levels), CPM, SEP vs. SEMP, IPTs |
| [kos-05](chapters/kos-05-needs-analysis.md) | K5 Needs Analysis | Needs- vs. technology-driven, objectives tree, CONOPS, analysis pyramid |
| [kos-06](chapters/kos-06-requirements-analysis.md) | K6 Requirements Analysis | Requirement sources, features/attributes, hierarchy, MOE vs. MOP |
| [kos-07](chapters/kos-07-functional-analysis.md) | K7 Functional Analysis | FFBD, IDEF0, FBD, allocation, context diagram, morphological box |
| [kos-08](chapters/kos-08-evaluation-and-selection.md) | K8 Evaluation and Selection | Alternative space, LP, LCCE, program risk, trade properties, justification |
| [kos-09](chapters/kos-09-systems-architecting.md) | K9 Systems Architecting | Functional/physical/allocated, frameworks, views, as-is/to-be |
| [kos-10](chapters/kos-10-mbse.md) | K10 MBSE | SysML diagrams, tools, digital engineering goals, adoption |
| [kos-11](chapters/kos-11-decision-analysis.md) | K11 Decision Analysis & Support | Decision types, model types, simulation, 7-step trade, utility, AHP, QFD, sensitivity |
| [kos-12](chapters/kos-12-risk-management.md) | K12 Risk Management | Likelihood/criticality tables, risk cube, mitigation toolbox, (1−Pᵢ)ᴺ |
| [kos-13](chapters/kos-13-advanced-development.md) | K13 Advanced Development | Risk reduction, prototyping, TEMP, development facilities |
| [kos-14](chapters/kos-14-software-systems-engineering.md) | K14 Software SE | SW vs. HW differences, life-cycle models, OOAD vs. structured, CMMI |
| [kos-15](chapters/kos-15-engineering-design.md) | K15 Engineering Design | PDR/CDR, modularity, reliability/MTBF/MTTR/availability, baselines |
| [kos-16](chapters/kos-16-systems-integration.md) | K16 Systems Integration | Top-down/bottom-up/big-bang, stubs, DSM, facilities |
| [kos-17](chapters/kos-17-test-and-evaluation.md) | K17 Test and Evaluation | DT vs. OT&E, predictive model, human factors testing |
| [kos-18-19](chapters/kos-18-19-production-operations.md) | K18–19 Production; Operation & Support | Concurrent engineering, production transition, readiness testing |
| [kos-20-22](chapters/kos-20-22-sos-enterprise-security.md) | K20–22 SoS, Enterprise SE, Security SE | SoS types and attributes, ESE processes, SSE analyses |
| [kos-23](chapters/kos-23-future-of-se.md) | K23 Future of SE | Change/disruption, new domains, SE education |

## Topic Index
- **Acceptance / qualification** → nasa-08
- **AHP / pair-wise weights** → kos-11, nasa-11
- **Architecture (functional/physical/allocated)** → kos-09, nasa-05
- **Availability / reliability / MTBF** → kos-15
- **Budgets / margins / allocation** → nasa-05, nasa-04
- **Configuration management / baselines** → nasa-10, kos-15
- **ConOps / CONOPS** → nasa-03, kos-05, nasa-12
- **Context diagram / morphological box** → kos-07
- **Decision matrix / trade study** → nasa-11, kos-11, kos-08
- **FFBD / IDEF0 / N²** → nasa-05, kos-07
- **Integration strategies / DSM** → kos-16, nasa-07
- **Interfaces (IRD/ICD)** → nasa-09, kos-02
- **Life cycle / reviews (PDR, CDR…)** → nasa-02, kos-03, kos-15
- **MBSE / SysML / Capella** → kos-10, kos-09
- **MOE / MOP / TPM / KPP** → nasa-03, nasa-04, nasa-11, kos-06
- **Needs analysis / objectives tree** → kos-05, nasa-03
- **Production / operations** → kos-18-19
- **Requirements writing** → nasa-04, nasa-12, kos-06
- **Risk** → nasa-10, kos-12, kos-13
- **SEMP / WBS / CPM** → nasa-09, kos-04, nasa-12
- **Software SE** → kos-14
- **SoS / enterprise / security** → kos-20-22
- **Tailoring** → nasa-02
- **TRL / technology maturity** → nasa-06, nasa-12, kos-13
- **Verification vs. validation / RVM** → nasa-08, kos-17

## Supporting Files
- [glossary.md](glossary.md): key terms with chapter tags.
- [patterns.md](patterns.md): techniques and how to apply them.
- [cheatsheet.md](cheatsheet.md): process selector, decision rules, thresholds, selectors, smells.

## Scope & Limits
Covers the two books' SE content (paraphrased study notes, not the book text). Worked examples marked "applied illustration" adapt the methods to a small fixed-wing UAV project and are not from the books. For NASA-specific requirements, consult NPR 7123.1 and the NASA Expanded Guidance for SE. Figures and images in the PDFs were not read (text extraction only).
