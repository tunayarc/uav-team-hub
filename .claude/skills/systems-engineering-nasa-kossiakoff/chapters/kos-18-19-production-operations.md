# Kossiakoff Ch 18–19: Production; Operation and Support
*Source: Kossiakoff et al., 3rd ed., Ch 18 and 19*

## Core Idea
SE continues after development:
- **Production** (Ch 18): produce identical, reliable, affordable units that meet specifications. This depends on **concurrent engineering**, a carefully managed **transition from development to production**, and an "architected" production system.
- **Operation and support** (Ch 19): installation and test, in-service support and major upgrades, where poorly defined external interfaces and limited system knowledge in the field create problems.

## Frameworks Introduced
- **Concurrent engineering (engineering for production)**:
  - Introduce production considerations during development, with production and other specialty engineers on the design team.
  - SE facilitates the communication between them.
  - Requirements must reflect the status and trends of manufacturing technology.
- **Production risk**:
  - It depends on the maturity of the manufacturing methods and weighs heavily in trades.
  - It is often revealed only when production prototypes are built and tested, and remedies cause costly delays.
  - Success requires: new processes and materials validated, component interfaces compatible with manufacturing, factory test equipment validated (demonstrated with production prototypes).
- **Interface incompatibilities**:
  - They are often first discovered while integrating prototype components.
  - Their corrections can themselves create new incompatibilities.
- **Stresses in the development → production transition**:
  - insufficient funding for production preparation;
  - little or no reserve;
  - too little testing of production prototypes;
  - schedules held firm despite problems.
  - The transition moves responsibility to manufacturing specialists in separate facilities, so communication is hard and SE bridges the gap. A **system production plan** is the blueprint.
  - Documentation cannot lag behind changes: **SE is the keeper of design integrity** (CM).
- **Architecting the production system** (as complex as developing the product):
  - tooling and test equipment;
  - coordination with component suppliers;
  - tight CM;
  - an information system;
  - staff training;
  - support for low and high production rates;
  - flexibility for future product changes.
- **Operation and support phase**: installation and test, in-service support, major system upgrades.
  - **Installation and test**: the installation staff have limited system knowledge, and SEs are often assigned only when trouble appears. Periodic **operational readiness testing** is needed for systems that don't operate continuously. Non-disruptive installation needs careful planning, e.g., a hybrid simulation or a duplicate system in parallel.
  - **Interface integration** in the field is challenging because of mixed organizations, complex external interfaces and incomplete interface definitions.

## Key Concepts
- **Concurrent engineering**: integrated product development that includes production, test and support specialists early.
- **Production prototype**: a unit built with production tooling and processes to validate them.
- **System production plan**: the plan for the transition to and operation of production.
- **Operational readiness testing**: periodic checks that a standby system still works.
- **In-service support / upgrade**: maintenance, modifications and capability insertions during operations.
- **Design integrity**: the consistency between documentation, configuration and product.

## Mental Models
- **Design for the second unit, not just the first**: a prototype that only its designer can build is not a product.
- **The transition to production is a handover between cultures**: plan the communication, not just the documents.
- **Systems that sit idle decay**: schedule readiness tests for standby systems, e.g., spare aircraft and batteries before a competition.

## Anti-patterns
- **Skipping production-prototype testing**: process problems appear in the field.
- **Documentation lagging changes**: nobody knows the true configuration of fielded units.
- **Assigning SE only after field trouble**: installation and interface problems escalate.

## Worked Example
*Applied illustration: "production" for a student team means building a second, identical aircraft and spares:*
- Use jigs and templates (tooling) so the wings are interchangeable. Verify the second wing's incidence and twist against the first (an acceptance check).
- Write build instructions and a wiring diagram good enough for someone else to build from (a production plan).
- Before the competition: an operational readiness test of the spare aircraft (full ground test + short flight), plus battery health checks.
- In service: log every repair and part swap against the airframe ID (CM and design integrity).

## Key Takeaways
1. Bring production considerations into design early (concurrent engineering).
2. Validate the processes, interfaces and factory test equipment with production prototypes.
3. Manage the development-to-production transition with a production plan and strong CM.
4. Plan installation, field interface integration and operational readiness testing.
5. SE remains responsible for design integrity across production and operations.

## Connects To
- **NASA Ch 5.5 and App T**: product transition and SE in Phase E.
- **NASA Ch 5.3**: acceptance testing of each built unit.
- **Kossiakoff Ch 15**: producibility and CM baselines.
