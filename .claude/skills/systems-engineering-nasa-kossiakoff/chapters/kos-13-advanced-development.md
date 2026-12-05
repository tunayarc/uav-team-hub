# Kossiakoff Ch 13: Advanced Development
*Source: Kossiakoff et al., 3rd ed., Ch 13*

## Core Idea
The advanced development phase resolves **most remaining uncertainties (risks)** through analysis, development and test, and validates the system design approach as a basis for full-scale engineering. Its outputs are the **system design (B) specification** and a **validated development model**. It is critical when a system contains unproven concepts.

## Frameworks Introduced
- **Advanced development activities**:
  1. **Requirements analysis**: relate the functional specifications to their operational origin, especially those not readily met. Note the differences from the predecessor system.
  2. **Functional analysis and design**: identify the performance issues and the components needing development.
  3. **Prototype development**: build and test prototypes of critical components.
  4. **Test and evaluation**: validate the maturity of critical components.
- **Components likely to need further development**:
  - those that implement a **new function**;
  - a **new implementation** of an existing function;
  - a **new production method** for an existing component type;
  - those that **extend the function** of a proven component;
  - those with **complex functions, interfaces or interactions**.
- **Program risk drivers that require development**:
  - unusually high performance requirements
  - new materials and processes
  - extreme environmental conditions
  - complex component interfaces
  - new software elements
- **Prototyping as risk mitigation**: reduce program risk, explore technology limits and inform the customer about cost and technical maturity.
- **Development testing**:
  - Validation tests require a formal test plan (TEMP, Test and Evaluation Master Plan), test equipment, execution and analysis.
  - The results correct design deficiencies.
  - Special test equipment and facilities are major investments, so explore interface design experimentally early.
- **Models and simulations**: used extensively; essential for dynamic systems and software.
- **Development facilities**: installations that simulate environmental conditions (wind tunnels, environmental chambers, ranges). They are major investments with permanent staff.
- **Risk reduction**: risk assessment (sources, likelihood, criticality) is used throughout, but especially in this phase.

## Key Concepts
- **Advanced development**: the phase between concept definition and engineering design, focused on risk reduction.
- **B-Specification**: the system design/development specification (allocated baseline).
- **Development model / prototype**: a functional model of critical components or the system, used to validate the design approach.
- **TEMP**: Test and Evaluation Master Plan.
- **Development facility**: special test infrastructure simulating the environment.
- **Unproven concept**: a function or implementation with no prior validated use.

## Mental Models
- **Find the "new" and test it first**: list every component that is new in function, implementation, production or extension. Those are the risk-reduction backlog.
- **Prototype the interfaces, not just the components**: complex interfaces are a top risk driver, and early experiments are cheap compared to integration failures.
- **Exit criterion: no major unknowns left for engineering design**: if a critical component still lacks validation, you are not ready for detailed design.

## Anti-patterns
- **Skipping advanced development on schedule pressure**: uncertainty then explodes during engineering design and integration.
- **Prototypes that don't represent the environment**: bench success, field failure.
- **Late test-equipment planning**: test rigs become the critical path.

## Worked Example
*Applied illustration: an advanced development (risk-reduction) plan for a student UAV, before the critical design report:*

| New element | Why "new" | Prototype / test | Exit criterion |
|---|---|---|---|
| Payload release latch | New function | 3D-printed latch, 50 bench releases + vibration | 0 premature releases, latency ≤ 50 ms |
| Wind-compensated release script | New implementation (Lua on ArduPilot) | SITL with Dryden wind, 200 Monte Carlo drops | 90th percentile error ≤ 5 m |
| Carbon/foam wing spar | New production method for us | Coupon + full-wing sandbag test | 1.5 × limit load, no failure |
| 6S Li-ion pack at a 500 W climb | Extends a proven component | Discharge test at 22 A with temperature log | Voltage sag ≤ 15%, cell temperature ≤ 60 °C |
| Autopilot ↔ release interface | Complex interface | HIL with the real servo | Commanded release observed 100% |

## Key Takeaways
1. Advanced development retires most uncertainties and produces the B-Spec and a validated development model.
2. Target components that are new in function, implementation, production method or extension, or that are complex.
3. Use prototypes, development tests (under a TEMP), models, simulations and facilities.
4. Plan test equipment and facilities early; they are major investments.
5. Continue structured risk assessment, especially in this phase.

## Connects To
- **Kossiakoff Ch 12**: risk mitigation methods.
- **NASA Ch 4.4 and App G**: TRL and technology maturity (the NASA equivalent of "proving" new technology).
- **Kossiakoff Ch 15**: engineering design follows.
