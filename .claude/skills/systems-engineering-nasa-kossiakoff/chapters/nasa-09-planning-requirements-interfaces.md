# NASA Ch 6.0–6.3: Crosscutting Technical Management — Technical Planning, Requirements Management, Interface Management
*Source: NASA SP-2016-6105 Rev2, Sections 6.0–6.3; Appendices J (SEMP), K (technical plans), L (interface requirements)*

## Core Idea
The eight technical management processes run across the whole life cycle and tie the design and realization processes together. This chapter covers three of them:
- **Technical Planning**: how the technical work will be done, documented in the **SEMP**.
- **Requirements Management**: keeps requirements controlled and **bidirectionally traceable**.
- **Interface Management**: defines, controls and verifies the boundaries between elements.

## Frameworks Introduced
- **Technical Planning process**:
  - Activities:
    1. Prepare to conduct technical planning.
    2. Define the technical work.
    3. Schedule, organize and cost the technical work.
    4. Prepare the SEMP and other technical plans.
    5. Obtain stakeholder commitments to the plans.
    6. Issue technical work directives.
    7. Capture work products.
  - Planning outputs: technical WBS (tied to the PBS), schedule with critical path, technical cost estimates (e.g., analogy, parametric, bottom-up methods), and resource and staffing plans.
- **SEMP (Systems Engineering Management Plan, App J)**:
  - A subordinate document to the project plan. It describes how the 17 processes will be applied *on this project*: the tailoring, the technical reviews, the organization and roles, technology development, integration with specialty engineering, and the technical plans list.
  - It is a living document, updated at major milestones.
- **Other technical plans (App K)**, as applicable:
  - V&V plan
  - integration plan
  - risk management plan
  - CM plan
  - data management plan
  - software management plan
  - safety and mission assurance plan
  - HSI plan
  - EVM plan
  - logistics plan
- **Requirements Management process**:
  - Activities:
    1. Prepare to conduct requirements management.
    2. Conduct requirements management: maintain the database and traceability, handle change requests.
    3. Conduct expectations and requirements traceability.
    4. Manage changes to the expectations and requirements.
    5. Capture work products.
  - Key properties:
    - **Bidirectional traceability**: every requirement traces up to its parent (or an NGO) and down to its children and verification.
    - **Changes** go through a control board, with impact analysis on cost, schedule, technical and risk.
    - **TBD/TBR closure** is tracked.
- **Interface Management process**:
  - Activities:
    1. Prepare for interface management (procedures, ownership).
    2. Conduct interface management during system design: identify interfaces, define them in the IRD, control them in ICDs.
    3. Conduct interface management during product integration.
    4. Conduct interface control (interface change requests, configuration control).
    5. Capture work products.
  - **IRD → ICD/IDD**:
    - The Interface Requirements Document states what each side must provide.
    - The Interface Control (or Definition) Document records the agreed design details: connectors, pinouts, protocols, timing, mechanical and thermal interfaces.

## Key Concepts
- **SEMP**: the project's technical management plan. It tells everyone how SE will be done here.
- **WBS (Work Breakdown Structure)**: a hierarchy of *work*. It is derived from the PBS (hierarchy of *products*) plus support work such as management, SE, integration, test and operations.
- **Critical path**: the longest chain of dependent tasks. It sets the earliest completion date.
- **Traceability**: a discernible association between two or more logical entities (requirements, design, verification).
- **Bidirectional traceability**: the ability to trace any requirement to both its parent and its children or verification.
- **Change request / CCB**: a formal proposal to change a baseline / the Configuration Control Board that decides.
- **IRD / ICD**: Interface Requirements Document / Interface Control Document.
- **Interface owner**: the party responsible for maintaining an interface definition.

## Mental Models
- **PBS first, then WBS**: work exists to produce products. A WBS without a PBS misses work, such as integration of a product nobody owns.
- **Every requirement has a parent and a verification, or it is an orphan**: traceability gaps reveal both gold-plating (no parent) and unverified requirements (no child or verification).
- **Interfaces are where teams meet and where systems fail**: give every interface a single owner and a written definition.

## Anti-patterns
- **SEMP written once and shelved**: plans that don't reflect reality are ignored, and the work drifts.
- **Requirements changed by email**: no impact analysis, no baseline, nobody knows the current version.
- **Interfaces "agreed verbally"**: connector pinouts and units diverge between teams and are discovered at integration.

## Worked Example
*Applied illustration for a student UAV team:*

**Mini-SEMP outline (2–4 pages)**:
1. Scope and tailoring: which NASA processes we apply informally.
2. Organization: subteam leads, systems engineer, CCB = team leads + SE.
3. Reviews: SRR (week 4), PDR (competition preliminary report), CDR (critical report), TRR before the first flight.
4. Technical plans: V&V matrix, integration sequence, risk register, CM rules (Git + versioned CAD, change log).
5. TPMs: mass, endurance, static margin, drop accuracy.

**Traceability table fragment**:

| Child req | Parent | Verification |
|---|---|---|
| PROP-03 Motor continuous power ≥ 500 W | SYS-05 Climb ≥ 5 m/s at MTOM | Thrust-stand test |
| AV-07 Airspeed sensor accuracy ±1 m/s | SYS-04 Drop error ≤ 5 m | Wind-tunnel / pitot comparison |

**ICD fragment (autopilot ↔ release mechanism)**:
- Signal: PWM on servo output 9.
- Values: 1000 µs = locked, 2000 µs = release.
- Supply: 5 V BEC, ≤ 1 A peak.
- Connector: JST-GH 3-pin.
- Owner: avionics lead.

## Key Takeaways
1. Write a SEMP (even a short one) that states how SE will be done and tailored.
2. Derive the WBS from the PBS. Schedule, cost and identify the critical path.
3. Keep requirements in one controlled place with bidirectional traceability.
4. Change baselines only through a CCB with impact analysis.
5. Define every interface in writing (IRD → ICD) with a single owner, and control changes.

## Connects To
- **NASA Ch 6.5**: configuration management controls the baselines that these processes produce.
- **NASA Ch 4.3**: interfaces identified in logical decomposition.
- **Kossiakoff Ch 4**: WBS, SEMP, organization of SE.
- **Kossiakoff Ch 2**: interface types (connect, isolate, convert).
