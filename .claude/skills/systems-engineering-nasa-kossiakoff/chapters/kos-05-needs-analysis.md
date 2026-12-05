# Kossiakoff Ch 5: Needs Analysis
*Source: Kossiakoff et al., 3rd ed., Ch 5*

## Core Idea
The needs analysis phase identifies a **valid operational need** for a new system and develops a **feasible approach** to meet it. It has four activities:
1. Operations analysis
2. Functional analysis
3. Feasibility definition
4. Needs validation

Systems thinking frames the whole effort. The outputs include an objectives tree, a CONOPS and the operational requirements.

## Frameworks Introduced
- **Two origins of new systems**:
  - **Needs-driven**: typical of defense and government. It comes from a deficiency in current capability and needs a feasible, affordable technical approach.
  - **Technology-driven**: typical of commercial products. It comes from a technological opportunity and needs a demonstration of practicality and marketability.
- **Needs analysis activities**:
  1. **Operations analysis**: understand the needs; develop the objectives tree, CONOPS, scenarios and mission statements.
  2. **Functional analysis**: derive the functions required to accomplish the operations.
  3. **Feasibility definition**: visualize a feasible implementation approach, articulate it to stakeholders and cost it approximately.
  4. **Needs validation**: demonstrate cost-effectiveness through operational effectiveness analysis using agreed MOEs.
- **Systems thinking**: analyze the system holistically, including the entire operational and physical environment and the other systems and organizations that will influence it.
- **Objectives tree / objectives analysis**:
  - One (or a few) overarching objectives decompose into primary, then secondary objectives.
  - Stop decomposing when an objective becomes verifiable or you start naming functions.
  - Most trees are only 1–2 levels deep.
  - Objectives often start with "provide…".
  - Purpose: focus the effort and ultimately identify the CONOPS, the functions and their performance requirements.
- **Operational concept vs. CONOPS**:
  - **Operational concept**: broad, scenario-independent, often covering a family of systems (e.g., a transportation system).
  - **CONOPS**: for a single system. It shows how the concept will work in the operational environment, typically for specific scenarios.
  - A CONOPS draws on context diagrams, use cases and activity or sequence diagrams.
  - Use the CONOPS to constrain solution types *without* putting "how" into the requirements.
- **Analysis pyramid**: levels of analysis perspective, from bottom to top:
  1. Physics/phenomenology
  2. System/subsystem
  3. Multiple systems / single mission
  4. Multiple missions
  5. Strategy
  - Needs analysis works near the *top*. As the system gets defined, analysis migrates *down*.

## Key Concepts
- **Operational need**: a deficiency or opportunity that justifies a new system.
- **Objectives tree**: a hierarchy of system expectations and outcomes.
- **CONOPS**: a description of how a single system will be employed in specific scenarios.
- **Operational requirements**: what the system must accomplish in operational terms; the main output of needs analysis.
- **MOE (Measure of Effectiveness)**: a metric of how well the system achieves its objectives under specified conditions.
- **Operational effectiveness analysis**: modelling how candidate concepts perform the mission.
- **Feasibility**: a realistic implementation approach exists within technology and budget.

## Mental Models
- **Need first, solution later**: needs analysis deliberately stays above the solution. If you are naming components, you are too low.
- **Climb the analysis pyramid when asking "is it worth it?"; descend it when asking "will it work?"**.
- **Stop the objectives tree at verifiability**: a deeper tree is either a function list or wishful detail.

## Anti-patterns
- **Technology push without validated need**: a solution in search of a problem.
- **CONOPS that prescribes the design**: it bars potentially better solutions.
- **Validating need without MOEs**: there is no objective way to compare concepts or prove cost-effectiveness.

## Worked Example
*The chapter's example is an objectives tree for a "green" automobile:* an overarching objective of environmental friendliness decomposes into primary objectives (e.g., low emissions, efficient energy use, recyclable materials). Each then gets 1–2 levels of secondary objectives until they become verifiable. Later expansions add maintenance, human–system interaction and cargo space.

*Applied illustration: objectives tree for the competition UAV:*
- **Overarching**: provide autonomous, accurate payload delivery within competition rules.
  - **Primary 1**: provide accurate delivery.
    - Secondary 1.1: provide wind-compensated release.
    - Secondary 1.2: provide reliable separation.
  - **Primary 2**: provide safe operation.
    - Secondary 2.1: provide geofence compliance.
    - Secondary 2.2: provide failsafe recovery.
  - **Primary 3**: provide rapid turnaround.
    - Secondary 3.1: provide quick battery and payload exchange.

## Key Takeaways
1. Establish whether the system is needs-driven or technology-driven; the justification differs.
2. Run operations analysis, functional analysis, feasibility definition and needs validation.
3. Build a shallow objectives tree and stop at verifiable objectives.
4. Write a CONOPS for specific scenarios without prescribing the design.
5. Validate the need with MOEs and effectiveness analysis at the right level of the analysis pyramid.

## Connects To
- **NASA Ch 4.1**: NGOs, ConOps and MOEs.
- **Kossiakoff Ch 6**: operational requirements become performance requirements.
- **Capella**: Operational Analysis layer.
