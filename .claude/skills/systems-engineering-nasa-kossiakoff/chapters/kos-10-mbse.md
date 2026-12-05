# Kossiakoff Ch 10: Model-Based Systems Engineering (MBSE)
*Source: Kossiakoff et al., 3rd ed., Ch 10*

## Core Idea
Growing system complexity is moving SE from a **document-intensive** practice to a **model-based** one. Engineering information lives in a **single, authoritative descriptive system model**, so stakeholders see an integrated, synchronized description instead of disconnected documents that drift apart. **SysML** is the prevailing language. MBSE delivers the most value when applied **from project inception**.

## Frameworks Introduced
- **DoD Digital Engineering Strategy (2018): five goals**:
  1. Formalize the development, integration and use of models for decision making.
  2. Provide an enduring, **authoritative source of truth**.
  3. Incorporate technological innovation into engineering practice.
  4. Establish supporting infrastructure and environments for collaboration.
  5. Transform the culture and workforce to adopt digital engineering across the life cycle.
- **SysML**: derived from UML, with system-specific additions such as the requirements diagram, block definition diagram and parametric diagram. The diagram family:
  - **Requirements diagram**: requirements and their relationships (satisfy, verify, derive, trace).
  - **Block definition diagram (BDD)**: system structure as blocks and their composition/generalization.
  - **Internal block diagram (IBD)**: parts, ports and connectors inside a block. The chapter shows a satellite command and data-handling subsystem with CAN bus and power ports.
  - **Parametric diagram**: constraints and equations binding block properties, for engineering analysis.
  - **Activity, sequence, state machine and use case diagrams**: behaviour. The chapter shows state machines for the flight computer: dual-computer operation → single-computer operation → fault diagnosing.
  - **Package diagram**: model organization.
- **MBSE tool advantages**:
  - Inherent configuration control via multi-user servers.
  - Automatic propagation of changes across diagrams, tables and matrices.
  - Exchange and aggregation of models between organizations, which helps interface consistency.
  - Validation rules and built-in error checking (e.g., no connecting incompatible ports).
  - Document generation; requirements text embedding live element names.
  - Can replace separate requirements-management tools.
- **MBSE adoption challenges**:
  - Infrastructure and personnel costs.
  - Past failed attempts.
  - Convincing stakeholders.
  - Partner and subcontractor buy-in.
  - Ongoing licence costs and tool-proficiency upkeep.
- **Modelling discipline**:
  - Each element, attribute and relationship must be created deliberately according to sound SE practice, so that queries on the model can be trusted.
  - Subject-matter experts should own their model content.
  - The most important modeller skill is the ability to abstract.

## Key Concepts
- **MBSE**: the formalized application of modelling to support requirements, design, analysis, verification and validation across the life cycle.
- **Descriptive system model**: the central SysML-style model of structure, behaviour, requirements and parametrics.
- **Authoritative source of truth (ASoT)**: the single place where the current system definition lives.
- **Digital engineering**: the broader integration of models and data across the life cycle (digital thread).
- **SysML**: the Systems Modeling Language (an OMG standard).
- **Block / port / connector**: the structural element / an interaction point / a link between ports.
- **Model validation rules**: automated checks for modelling-rule compliance and consistency.

## Mental Models
- **Model once, view many**: a document is a *view* generated from the model, not the master.
- **Start modelling at inception**: retrofitting a model to finished documents gives little value and lots of rework.
- **Trust comes from discipline**: a sloppy model is worse than a document because it looks authoritative.

## Anti-patterns
- **Drawing pictures instead of modelling**: diagrams with no underlying semantic elements and relationships cannot be queried or checked.
- **Tool first, method second**: buying a tool without a method (e.g., Arcadia, OOSEM) leads to inconsistent models.
- **Model and documents maintained in parallel**: the drift MBSE was meant to remove comes back.

## Worked Example
*The chapter's example is a satellite command and data-handling subsystem:*
- **IBD**: two space flight computers, two solid-state recorders, flight software, telecommunication security, fault protection and command processors. They are connected by CAN bus ports and ~32 VDC power ports.
- **State machine**: dual flight computers operational → (single computer failure) → single computer operation → (fault) → diagnosing / repair → fatal fault → inoperable. Ground commands are handled in each state.

*Applied illustration: minimal MBSE model for the UAV in Capella (Arcadia method):*
- **OA**: actors (pilot, GCS operator, judges), operational activities (plan mission, monitor, deliver payload).
- **SA**: system functions and functional chains; requirements linked to functions.
- **LA**: logical components (navigation, control, mission management, payload management) with allocated functions and exchanges. This is the N² made explicit.
- **PA**: physical nodes (flight controller, companion computer, servo, sensors) and physical links (UART, PWM, power).
- **State machine** for the flight modes and failsafes; a parametric-style mass/power budget kept in a linked spreadsheet or Python.

## Key Takeaways
1. MBSE replaces disconnected documents with one authoritative, synchronized system model.
2. SysML (BDD, IBD, parametric, requirements, activity, sequence, state, use case, package) is the standard language.
3. Tools give configuration control, change propagation, consistency checks and document generation, at a cost.
4. Apply MBSE from inception with disciplined modelling and SME ownership.
5. Pair a tool with a method (Arcadia for Capella).

## Connects To
- **Kossiakoff Ch 9**: architecture views implemented in models.
- **Kossiakoff Ch 11**: models for decisions and simulation.
- **NASA Ch 1**: "documents" include models.
- **Capella/Arcadia**: OA → SA → LA → PA layers.
