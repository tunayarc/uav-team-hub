# Kossiakoff Ch 16: Systems Integration
*Source: Kossiakoff et al., 3rd ed., Ch 16*

## Core Idea
Integration combines the engineered components into an operating whole. It is the **first time** all the elements and their interfaces work together, so it is where unknown interface problems surface. The SE chooses an integration approach (**top-down, bottom-up or big-bang**), plans the integration and its facilities, and builds integration test equipment to demonstrate end-to-end operation.

## Frameworks Introduced
- **Integration objectives and outputs**:
  - Integrate tested components into subsystems, and subsystems into the total system, by sequential aggregation and test.
  - Design and build the integration test equipment and facilities.
  - Outputs: validated production designs and specifications; qualification for production and operational use.
- **System integration hierarchy**: components → subsystems → system. Each level is tested before aggregation, with a dedicated **System Integration Test Facility** where needed.
- **Three integration approaches**:
  - **Top-down**:
    - Start from the system concept and architecture, then integrate progressively lower levels.
    - Pros: the stakeholders see the big picture early.
    - Cons: many **stubs** (placeholders) must be built and later replaced; test cases evolve as levels are added.
  - **Bottom-up**:
    - Integrate and test the lowest-level elements first, then build upward.
    - Pros: well-tested building blocks; faults localized.
    - Cons: the system-level behaviour appears late.
  - **Big-bang**:
    - Integrate everything at once.
    - Pros: potentially fast if everything works.
    - Cons: fault isolation is very hard; high risk.
  - The SE, PM and stakeholders agree on the approach based on objectives, schedule, budget and the desired end state.
- **Integration planning considerations**:
  - the overall technical integration plan (where, who, what, when);
  - QA resources;
  - training;
  - subcontractor dependencies, quality and interfaces;
  - risk assessment during integration;
  - audit trails to requirements and upcoming tests;
  - performance evaluation;
  - facility location, transport, skills and special facility constraints (RF shielding, power).
- **Design Structure Matrix (DSM)**: a square matrix of components showing their dependencies (inputs and outputs). It is used to plan the assembly and integration sequence and to find tightly coupled clusters.
- **Integration facilities**: dedicated, often expensive environments that emulate external interfaces and the operating environment.

## Key Concepts
- **System integration**: assembling verified elements into higher-level assemblies and verifying their interactions.
- **Stub**: a simplified placeholder for an element not yet available.
- **Top-down / bottom-up / big-bang**: the integration strategies.
- **DSM**: a dependency matrix for sequencing and clustering.
- **Integration test equipment**: simulators, emulators and fixtures for testing partial systems.
- **End-to-end test**: exercising the whole operational chain from input to output.

## Mental Models
- **Integration is interface testing in disguise**: plan each integration step around the interfaces it closes.
- **Use stubs and simulators deliberately**: SITL and HIL *are* stubs for the aircraft and the environment.
- **Order integration by dependency (DSM), not by arrival date**.

## Anti-patterns
- **Big-bang integration on complex, new systems**: weeks of debugging with no fault isolation.
- **No integration facility or test equipment**: integration then happens on the flight article in the field.
- **Integration plan that ignores subcontractor/vendor interfaces**: COTS behaviour surprises appear late.

## Worked Example
*Applied illustration: hybrid integration for a UAV:*
- **Bottom-up** for hardware: power chain on the thrust stand → avionics bench → airframe installation.
- **Top-down** for software: mission logic first in SITL against *stubs* (simulated aircraft and sensors). Stubs are replaced with HIL (the real flight controller and servo), then with the real aircraft.
- **DSM** reveals a tight cluster (autopilot ↔ airspeed sensor ↔ release script ↔ servo) that must be integrated and tested together before the flight tests.

## Key Takeaways
1. Integration is where unknown interface problems appear. Plan for it.
2. Choose top-down, bottom-up, big-bang or a hybrid deliberately.
3. Plan the facilities, equipment, people, QA, risks and traceability for integration.
4. Use a DSM to sequence integration and identify coupled clusters.
5. Build the integration test equipment and simulators early.

## Connects To
- **NASA Ch 5.2**: product integration and App H.
- **Kossiakoff Ch 17**: system test and evaluation after integration.
- **Kossiakoff Ch 2**: interfaces and test points.
