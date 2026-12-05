# NASA Ch 4.0–4.1: System Design Overview and Stakeholder Expectations Definition
*Source: NASA SP-2016-6105 Rev2, Sections 4.0–4.1*

## Core Idea
Before any requirement is written, the team must capture *what the stakeholders expect* in an implementation-free form. This takes three forms:
- **Needs, Goals and Objectives (NGOs)**.
- A **Concept of Operations (ConOps)** that walks through nominal and off-nominal scenarios.
- **Measures of Effectiveness (MOEs)** that define mission success from the stakeholder's viewpoint.

## Frameworks Introduced
- **The four System Design processes as a loop**:
  1. Stakeholder Expectations.
  2. Technical Requirements.
  3. Logical Decomposition.
  4. Design Solution.
  - Each process feeds back to earlier ones. Iteration continues until requirements, architecture and design are consistent and satisfy the expectations.
- **Stakeholder Expectations Definition activities**:
  1. Identify stakeholders. Customers are those who fund or receive the product; other interested parties include operators, maintainers, regulators, the public and the safety office.
  2. Understand stakeholder expectations.
  3. Identify **NGOs**.
  4. Establish the **ConOps** and support strategies (fabrication, test, deployment, operations, sustainment, disposal).
  5. Define expectations in acceptable statements (NGOs, MOEs, constraints).
  6. Analyze expectation statements against MOEs.
  7. Validate that the expectations are complete, consistent and agreed.
  8. Obtain stakeholder commitments.
  9. Baseline the expectations.
  10. Capture work products and rationale.
- **NGO hierarchy**:
  - **Need**: the single problem to solve, with its scope.
  - **Goals**: broad, qualitative statements of what is wanted.
  - **Objectives**: specific, measurable targets under each goal.
  - Rules: objectives should be aggressive but attainable and realistic. Every objective must support a goal; otherwise drop it. Objectives must be feasible before requirements are written.
- **ConOps contents**:
  - Major mission phases and timelines.
  - Operational scenarios and Design Reference Missions (DRMs).
  - Fault-management strategy.
  - Human interaction and training.
  - End-to-end communications.
  - Command and data architecture.
  - Facilities and logistics.
  - Staffing.
  - Critical events.
  - Must include **off-nominal and degraded modes**, and all phases from integration and test to disposal.
- **MOE**: stakeholder-view success criteria. Often synonymous with mission success criteria. Later refined into MOPs and TPMs (see NASA Ch 4.2).

## Key Concepts
- **Stakeholder**: any group or individual affected by, or in some way accountable for, the outcome.
- **Customer**: the organization or individual that has requested the product and will receive it.
- **ConOps**: an implementation-free description of how the system will be used, including the human role. It shows *what*, not *how*.
- **Design Reference Mission (DRM)**: a representative mission scenario used to size and assess the design.
- **Constraint**: a stakeholder-imposed limit (budget, schedule, regulation, interface to existing systems) that is not negotiable by the design team.
- **Support strategies**: plans for how the product is built, tested, deployed, sustained and disposed of.
- **Baselined expectations**: the agreed set, placed under configuration control.

## Mental Models
- **Walk the ConOps to find hidden requirements**: stepping through each scenario reveals functions that nobody wrote down. The handbook's example is an extra antenna needed for communications during a particular mission phase.
- **Use the ConOps to allocate between humans and machines**: at each decision point in the timeline, ask whether the operator or the system decides.
- **Think of MOEs as the stakeholder's report card**: if every MOE is met, the stakeholder calls the project a success.

## Anti-patterns
- **Writing requirements before the ConOps**: requirements then reflect designers' assumptions, not users' needs.
- **Nominal-only ConOps**: failures and degraded modes are where most real requirements hide.
- **Objectives that are TBD or unachievable**: they cannot be decomposed into verifiable requirements.
- **Solution language in expectations**: for example, "use a quadcopter" instead of "deliver a 2 kg payload to a marked point".

## Worked Example
*Applied illustration for a competition fixed-wing UAV (structure from the handbook, content invented):*

- **Need**: Deliver a payload accurately to a target inside a defined competition field, autonomously and safely.
- **Goals**:
  - G1: Accurate autonomous delivery.
  - G2: Safe operation within field limits.
  - G3: Repeatable and supportable between rounds.
- **Objectives**:
  - O1.1: Release the payload within ≤5 m of the target centre.
  - O2.1: Never leave the geofenced area.
  - O3.1: Turnaround between flights ≤15 min.
- **ConOps (selected scenarios)**:
  - Nominal: pre-flight checks, takeoff, climb, waypoint navigation, drop approach, release, return, land.
  - Off-nominal scenarios:
    - RC/GCS link loss → RTL.
    - Low battery → land.
    - GPS loss → loiter, then manual.
    - Drop conditions not met → go-around.
- **MOEs**: delivery accuracy, mission completion probability, number of safety violations (target 0).

## Key Takeaways
1. Identify all stakeholders, including operators, maintainers, safety and regulators.
2. Structure expectations as Need → Goals → Objectives, and trace each objective upward.
3. Write a ConOps with off-nominal scenarios before writing requirements.
4. Define MOEs from the stakeholder's viewpoint; they become the root of MOP and TPM trees.
5. Obtain explicit stakeholder agreement and baseline the expectations.

## Connects To
- **NASA Ch 4.2**: expectations are transformed into technical requirements.
- **NASA App S**: ConOps outline.
- **Kossiakoff Ch 5**: needs analysis, objectives tree, CONOPS vs. operational concept.
- **Capella/Arcadia**: Operational Analysis (OA) layer = stakeholders, operational capabilities, operational activities and scenarios.
