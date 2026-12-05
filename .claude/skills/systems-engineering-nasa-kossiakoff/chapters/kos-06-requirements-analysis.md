# Kossiakoff Ch 6: Requirements Analysis
*Source: Kossiakoff et al., 3rd ed., Ch 6*

## Core Idea
Concept exploration converts the operationally oriented view of the system into an **engineering-oriented** view. Its outputs are:
- system **performance requirements**;
- a system architecture down to the subsystem level;
- alternative system concepts.

Requirements are developed by elicitation, analysis, validation and documentation. They are organized in a hierarchy (operational → system → performance → component) and measured with **MOEs and MOPs**.

## Frameworks Introduced
- **Concept exploration activities**:
  1. **Operational requirements analysis**: ensure completeness and consistency.
  2. **Implementation concepts exploration**: refine the functional characteristics.
  3. **Performance requirements formulation**: derive functions and parameters.
  4. **Performance requirements validation**: ensure operational validity.
- **Four sources of requirements**:
  - **New system**: a future environment, new technology or concept.
  - **Improvement**: deficiencies or consumer demands on an existing system.
  - **Threat-driven**: new threats force re-examination of existing systems.
  - **Addition**: new allied or complementary systems require new interfaces and operation.
- **Features vs. attributes**:
  - A **feature** is a set of requirements that satisfies an objective, at a higher level of abstraction. It is useful for checking that each stakeholder group's needs are covered.
  - An **attribute** describes a requirement's technical composition: is it measurable and quantifiable, and under what conditions and qualifiers is it satisfied?
- **Requirements development process**:
  1. Elicitation
  2. Analysis
  3. Validation
  4. Documentation
- **Requirements hierarchy**:
  - **Operational**: what must be executed within the scope of operations.
  - **System**: how the system performs in its operational environment.
  - **Performance**: required outcomes of system action, in engineering terms.
  - **Component**: technical detail for lower-level elements.
- **MOE vs. MOP**:
  - **MOE**: a qualitative or quantitative metric of the system's *overall* performance, i.e., the degree to which it achieves its objectives under specified conditions. It always refers to the system as a whole.
  - **MOP**: a quantitative metric of a characteristic or of the performance of a particular attribute or subsystem, below whole-system level.
- **Requirements V&V**:
  - Integrate the requirements derived from alternative concepts.
  - Run effectiveness analyses to show the operational requirements are satisfied.
  - The performance requirements are a *living document*, reviewed throughout the life cycle.
- **TSE vs. Agile**: traditional (waterfall) requirements development is methodical but slow. Agile develops requirements iteratively and faster.

## Key Concepts
- **Concept exploration**: the phase that explores alternative implementations and derives performance requirements.
- **Performance requirement**: a measurable statement of how well a function must be performed.
- **Elicitation**: drawing out requirements from stakeholders, documents and existing systems.
- **Requirement attribute**: properties such as measurability, conditions, priority, source, verification method.
- **Feature**: a stakeholder-facing grouping of requirements.
- **MOE / MOP**: whole-system effectiveness / attribute-level performance.
- **Living requirements**: requirements updated under control as understanding improves.

## Mental Models
- **Translate, don't transcribe**: operational statements ("detect targets at night") become engineering parameters (sensor wavelength, range, probability of detection).
- **Use features to audit stakeholder coverage**: list stakeholders × features; empty rows mean someone was not consulted.
- **MOEs judge the system; MOPs judge the parts**: never accept a design only because all its MOPs pass. Check the MOEs.

## Anti-patterns
- **Requirements without conditions**, e.g., "range 50 km" without altitude, weather and payload.
- **A single concept driving the requirements**: exploring only one implementation bakes its limits into the requirements.
- **Frozen requirements in an evolving project**: they become obsolete; or, the opposite, uncontrolled churn.

## Worked Example
*Applied illustration: the hierarchy for one need:*

| Level | Example |
|---|---|
| Operational | The UAV shall deliver the payload to a designated target during a timed competition round. |
| System | The UAV shall autonomously navigate to, release over and depart from the drop zone in winds up to 8 m/s. |
| Performance | The release point error shall be ≤ 5 m (90th percentile); the cruise speed shall be 14–18 m/s; the release latency ≤ 50 ms. |
| Component | The airspeed sensor accuracy shall be ±1 m/s from 10–25 m/s; the release servo torque ≥ 1.5 kg·cm. |

- **MOE**: delivery success rate per round.
- **MOPs**: release error, latency, navigation error.

## Key Takeaways
1. Concept exploration produces performance requirements, a subsystem-level architecture and alternative concepts.
2. Identify the source type of each requirement (new, improvement, threat, addition).
3. Follow elicitation → analysis → validation → documentation, and keep the set living but controlled.
4. Organize requirements as operational → system → performance → component.
5. Use MOEs for whole-system effectiveness and MOPs for subsystem performance.

## Connects To
- **NASA Ch 4.2**: technical requirements, MOP/TPM and the App C checklist.
- **Kossiakoff Ch 7**: functional analysis allocates the requirements.
- **Kossiakoff Ch 14**: agile vs. traditional in software.
