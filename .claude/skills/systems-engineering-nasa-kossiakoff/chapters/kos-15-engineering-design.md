# Kossiakoff Ch 15: Engineering Design
*Source: Kossiakoff et al., 3rd ed., Ch 15*

## Core Idea
Engineering design materializes the system's **building blocks** (components) to performance, cost and schedule requirements, with consistent internal and external interfaces. It proceeds as **preliminary design → PDR → detailed design → CDR**. Reliability, maintainability, availability and producibility are designed in at component level. **Configuration management** protects the integrity of the design through its functional, allocated and product baselines.

## Frameworks Introduced
- **Engineering design activities**:
  1. **Requirements analysis**: identify all interfaces and interactions, especially external interfaces, user interfaces and environmental interactions.
  2. **Functional analysis and design**: modular configuration (simplified interactions), modular software architecture and effective user interfaces.
  3. **Component design**: design and prototype all components.
  4. **Design validation**: test and evaluate components.
- **Modular partitioning**: group "tightly bound" functions into "loosely bound" modules. This means high cohesion inside and low coupling between modules.
- **Two-step component design**:
  - **Preliminary design → PDR**: show that the chosen designs conform to system requirements and can be produced within cost and schedule. The PDR centres on major interfaces, risk areas, long-lead items and system-level trades.
  - **Detailed design → CDR**: produce a complete description of the end items (CIs). The CDR examines drawings and plans for soundness and adequacy.
- **Reliability**:
  - Definition: the probability the system performs its functions correctly for a specified time under specified conditions. R(t) = 1 − F(t).
  - Exponential (constant failure rate) model: R(t) = e^(−t/M), where M = MTBF and the failure rate λ = 1/M.
  - **Series**: R = ∏ Rᵢ (every component must work).
  - **Parallel (redundant)**: R = 1 − ∏(1 − Rᵢ); for two components, R = R₁ + R₂ − R₁R₂.
  - **Allocation**: for a system MTBF of 1 000 h with 10 equal series components, each component needs an MTBF of about 10 000 h (failure rates add).
  - Allocate the reliability budget unevenly: highly stressed items such as power supplies and high-voltage parts take a larger share.
  - Extreme reliability → redundancy.
- **Maintainability**: rapid fault detection, diagnosis and repair. Measured by **MTTR**. Uses **BITE** (built-in test equipment).
- **Availability**: the probability the system is ready when called upon. Steady state: A = MTBF / (MTBF + MTTR). It increases with MTBF and decreases with MTTR.
- **Producibility**: ease of production. Helped by commercial components, digital circuitry and broad tolerances.
- **Design validation**:
  - Plan tests early (test equipment has long lead times) and allocate test costs early.
  - Development tests accumulate reliability statistics; many failures are due to test equipment or procedures.
  - **Qualification testing** validates the release of components to integration and focuses on interfaces.
- **Configuration management**:
  - **Functional baseline**: the system functional specifications.
  - **Allocated baseline**: the system development specifications.
  - **Product baseline**: product, process and materials specifications.
  - The **CI** is the element under formal control. After CDR, changes are subject to formal CM.

## Key Concepts
- **PDR / CDR**: Preliminary / Critical Design Review.
- **CI (configuration item)**: a component designated for configuration control.
- **MTBF / MTTR**: mean time between failures / mean time to repair.
- **BITE**: built-in test equipment for fault detection and isolation.
- **Availability (Aᵢ)**: inherent availability, MTBF / (MTBF + MTTR).
- **Producibility**: how easily and repeatably a design can be manufactured.
- **Functional / allocated / product baseline**: successive controlled definitions of the system.

## Mental Models
- **Series kills, parallel saves**: every series element multiplies in its unreliability. Use redundancy only where the analysis says it pays.
- **Failure rates add in series**: λ_sys = Σλᵢ. Budget reliability like mass.
- **Design for the repair, not just the function**: MTTR is set by access, connectors and diagnostics designed in.

## Anti-patterns
- **Uniform reliability allocation**: it ignores that some parts are inherently more stressed.
- **Freezing the design without CM**: post-CDR changes leak in untracked and invalidate test evidence.
- **Tight tolerances everywhere**: producibility and cost suffer without a performance need.

## Worked Example
*From the chapter (paraphrased): an airport screening system.*
- Three sensors in **series** with R₁ = 0.9, R₂ = 0.8, R₃ = 0.75 give R = 0.9 × 0.8 × 0.75 = 0.54.
- Two sensors in **parallel** with R₁ = 0.9, R₂ = 0.8 give R = 0.9 + 0.8 − 0.72 = 0.98.

*Applied illustration: UAV avionics reliability for one 30-minute flight (t = 0.5 h), assuming exponential models:*

| Item | MTBF (h, assumed) | R(0.5 h) = e^(−0.5/MTBF) |
|---|---|---|
| Flight controller | 2 000 | 0.99975 |
| GNSS | 1 000 | 0.99950 |
| ESC | 500 | 0.99900 |
| Motor | 1 000 | 0.99950 |
| Release servo | 300 | 0.99834 |

- Series R ≈ 0.9961, so about 0.4% failure per flight from these items alone.
- Adding a second, independent GNSS (in parallel) raises the GNSS block to 1 − (0.0005)² ≈ 0.99999975, but the whole chain barely moves, because the ESC and servo dominate. Redundancy belongs where the unreliability actually is.
- **Availability**: MTBF_sys ≈ 1/Σλ ≈ 127 h. With an MTTR of 0.5 h for field swaps, A ≈ 0.996.

## Key Takeaways
1. Design components to requirements with modular, loosely coupled partitioning.
2. Hold a PDR (interfaces, risks, long-lead items, trades) and a CDR (complete build-to description).
3. Design in reliability (series/parallel, allocation, redundancy), maintainability (MTTR, BITE) and availability.
4. Favour producibility: commercial parts, digital circuits, broad tolerances.
5. Control the design with functional, allocated and product baselines; formal CM after CDR.

## Connects To
- **NASA Ch 3 and Ch 6.7**: PDR and CDR in the NASA life cycle.
- **NASA Ch 6.5**: configuration management functions.
- **Kossiakoff Ch 12**: risk, and the interface-chain probability.
