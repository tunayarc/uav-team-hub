# NASA Ch 4.3: Logical Decomposition
*Source: NASA SP-2016-6105 Rev2, Section 4.3; Appendix F (functional, timing and state analysis)*

## Core Idea
Logical decomposition creates the detailed functional requirements. Starting from the baselined technical requirements, it uses **functional analysis** to build a **system architecture model**. Requirements are decomposed and allocated down to the levels where design can start. The result is the *what* at each level, still before the *how*.

## Frameworks Introduced
- **Process activities**:
  1. Define one or more logical decomposition models (architecture models).
  2. Allocate technical requirements to those models to form derived requirements.
  3. Resolve conflicts among derived requirements.
  4. Validate the derived set.
  5. Establish the derived technical requirements baseline.
  6. Capture work products, such as PBS, architecture models, interface lists and rationale.
- **Three key steps of functional analysis**:
  1. Translate top-level requirements into functions that must be performed.
  2. Decompose and allocate those functions to lower levels of the product breakdown structure.
  3. Identify and describe functional and subsystem interfaces.
- **Architecture as strategic organization**:
  - The architecture defines functional elements (what each piece does), their relationships (interfaces) and the ConOps of how the pieces operate together over the mission.
  - It lets elements be developed separately while still working together.
  - Develop at least one, preferably **several**, concept architectures.
  - For NASA projects, a single architecture is normally baselined in Phase A.
- **Functional analysis techniques (App F)**:
  - **FFBD (Functional Flow Block Diagram)**: sequence and logic (AND/OR gates) of functions.
  - **N² diagram**: an interface matrix. Functions or subsystems sit on the diagonal; off-diagonal cells show the outputs from one element to another.
  - **Timeline analysis**: time-critical functions and their durations.
  - **State/mode diagrams**: behaviour across modes and the transitions between them.
  - (These are the classic forms. In MBSE they become SysML activity, sequence, state and internal block diagrams.)

## Key Concepts
- **Logical decomposition model**: a representation of the system as functions and their relationships (behaviour, data, timing, states). It is independent of physical implementation.
- **Derived technical requirement**: a requirement produced by decomposition and allocation, not stated directly by stakeholders.
- **Allocation**: assigning a parent function or requirement (or a budget share of it) to a lower-level element.
- **System architecture**: the arrangement of elements, interfaces and their behaviour that satisfies the parent requirements.
- **Functional interface**: an exchange of data, energy, material or force between functions.
- **Requirements conflict**: two derived requirements that cannot both be satisfied. Resolve by trade or by renegotiating the parent.

## Mental Models
- **Decompose until a designer can act**: stop decomposing a function when a single team or component can own it.
- **Think in budgets for performance requirements**: an end-to-end requirement (e.g., delivery error ≤5 m) is allocated as a sum of contributions, e.g., navigation error + release latency × speed + ballistic dispersion + wind. Each contribution becomes a derived requirement.
- **Use the N² matrix to find interfaces nobody owns**: every non-empty off-diagonal cell needs an interface requirement and an owner.

## Anti-patterns
- **Jumping from requirements straight to hardware**: skipping functional analysis hides missing functions such as health monitoring, failsafe and arming logic.
- **Only one architecture considered**: there is no basis for a trade, and the first idea wins by default.
- **Allocating without margins**: sub-budgets that add up exactly to the parent leave no room for growth.

## Worked Example
*Applied illustration: decomposing an end-to-end delivery-accuracy requirement.*

Parent requirement: "Payload shall land within 5 m (90%) of the target."

Allocated error budget (root-sum-square for independent errors):

| Contribution | Allocation (1σ-equivalent, m) |
|---|---|
| Navigation (GNSS + EKF) position error | 1.5 |
| Release timing latency, 50 ms × 15 m/s | 0.75 |
| Wind estimation error effect on ballistic drop | 2.0 |
| Payload aerodynamic dispersion | 1.5 |
| **RSS total** | ≈ 3.0 (leaves margin to 5 m) |

Each row becomes a derived requirement on a subsystem:
- Navigation → autopilot/EKF.
- Latency → release servo + flight software.
- Wind estimation → the airspeed sensor.
- Payload dispersion → payload design.

N² sketch (rows give outputs to columns):

| | Autopilot | Release mech. | Payload | GCS |
|---|---|---|---|---|
| **Autopilot** | — | release cmd | — | telemetry |
| **Release mech.** | status | — | mechanical release | — |
| **GCS** | mission, commands | — | — | — |

## Key Takeaways
1. Translate requirements into functions, decompose and allocate them, then define interfaces.
2. Build several architecture concepts and keep them alive until a trade selects one.
3. Use FFBDs, N² diagrams, timelines and state diagrams. In MBSE, use their SysML equivalents.
4. Allocate performance with explicit budgets and margins.
5. Resolve conflicts among derived requirements before baselining.

## Connects To
- **NASA Ch 4.4**: design solutions realize the logical architecture.
- **NASA Ch 6.3**: interfaces found here are managed there.
- **Kossiakoff Ch 7 and Ch 9**: functional analysis, FFBD/IDEF0 and the functional, physical and allocated architectures.
- **Capella/Arcadia**: System Analysis (SA: system functions, functional chains) and Logical Architecture (LA: logical components and allocation).
