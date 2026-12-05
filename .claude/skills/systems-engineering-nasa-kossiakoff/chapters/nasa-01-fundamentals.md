# NASA Ch 1–2: Introduction and Fundamentals of Systems Engineering
*Source: NASA SP-2016-6105 Rev2, Sections 1.0–2.7*

## Core Idea
Systems engineering (SE) is a methodical, multidisciplinary approach to the design, realization, technical management, operation and retirement of a system. It balances opposing constraints so that no single discipline dominates the design. NASA organizes SE into **17 common technical processes**, collectively called the **SE Engine** (NPR 7123.1), applied recursively and iteratively at every level of the product hierarchy.

## Frameworks Introduced
- **The SE Engine (17 common technical processes)**:
  - System Design processes (4):
    1. Stakeholder Expectations Definition
    2. Technical Requirements Definition
    3. Logical Decomposition
    4. Design Solution Definition
  - Product Realization processes (5):
    5. Product Implementation
    6. Product Integration
    7. Product Verification
    8. Product Validation
    9. Product Transition
  - Technical Management processes (8):
    10. Technical Planning
    11. Requirements Management
    12. Interface Management
    13. Technical Risk Management
    14. Configuration Management
    15. Technical Data Management
    16. Technical Assessment
    17. Decision Analysis
  - When to use: as a checklist that every product layer (system → subsystem → component) needs all 17 processes, scaled to its size.
  - How:
    - Design processes run **top-down** (left side of the "V").
    - Realization processes run **bottom-up** (right side).
    - Management processes run **continuously** across both.
- **Recursive and iterative application**:
  - **Recursive** = the same processes are applied to each lower level of the system structure.
  - **Iterative** = the same processes are repeated at one level to correct discrepancies or refine the design.
- **The SE Engine cycles through the life cycle**:
  - The engine "turns" in every phase from Pre-Phase A to Phase D. Each pass matures the products further: concept → preliminary → final → as-built.
- **Product vs. operational distinction (2.4)**:
  - SE builds products: end products plus *enabling products* such as test equipment, facilities and training.
  - The system must also be engineered for its operations and sustainment.
- **Cost-effectiveness considerations (2.5)**:
  - The best design is the one that delivers required effectiveness at acceptable cost and risk.
  - Most life-cycle cost is *committed* early (in concept and design) even though it is *spent* later.
- **Human Systems Integration (HSI, 2.6)**:
  - Humans (operators, maintainers) are part of the system and must be designed for, not added later.
- **SE Competency Model (2.7)**: competency areas are:
  - system design
  - product realization
  - technical management
  - project management and control
  - internal and external environments
  - human capital management
  - security, safety and mission assurance
  - professional and leadership development
  - knowledge management

## Key Concepts
- **System**: the combination of elements (hardware, software, equipment, facilities, personnel, processes, procedures) that function together to produce a capability that meets a need.
- **End product**: the product delivered to perform the operational function.
- **Enabling product**: a product that supports the end product across its life (e.g., test rigs, GSE, simulators, training).
- **Product Breakdown Structure (PBS)**: the hierarchy of products (system → segment → element → subsystem → assembly → component → part).
- **Technical team**: everyone performing SE functions, whether called "manager" or "engineer", in-house or contractor.
- **NPR 7123.1**: the NASA requirements document for SE processes. The handbook is its companion guidance.
- **Tailoring**: adapting the formality and depth of the 17 processes to project type, size and risk.

## Mental Models
- **Think of the SE Engine as a gearbox, not a waterfall**: every phase spins all the gears. Only the maturity of the outputs changes.
- **Use "balance" as the job description**: performance vs. cost vs. schedule vs. risk vs. safety. A design optimized by one discipline is almost never system-optimal.
- **Think of the PBS as the skeleton**: requirements, verification, WBS and reviews all hang on it. Get the PBS right early.

## Anti-patterns
- **Discipline-dominated design**: for example, letting structures or propulsion drive every decision. The integrated system then underperforms.
- **Treating SE as paperwork**: the handbook explicitly says "documents" can be models, drawings or digital files. The value is in the decisions, not the format.
- **Ignoring enabling products**: forgetting test equipment, ground support and training until integration, when they become schedule-critical.

## Worked Example
*Reconstructed from the handbook's example of applying the SE Engine:* a top-level system is defined (Design processes 1→4). The design solution identifies subsystems. Each subsystem then runs processes 1→4 again (recursion), with the parent's allocated requirements acting as its "stakeholder expectations". At the bottom, components are bought, made or reused (Implementation). They are then integrated, verified, validated and transitioned back up the hierarchy (Realization). Management processes (planning, risk, CM, etc.) run alongside throughout.

*Applied to a student fixed-wing UAV:*
- The system level is the UAV + GCS + payload drop mechanism.
- The "airframe", "avionics/autopilot", "propulsion & power" and "payload release" subsystems each get their own requirements derived from the system ones.
- They are each verified before the aircraft-level flight test.

## Key Takeaways
1. All 17 processes apply to every project. Only their formality scales.
2. Apply processes recursively down the PBS and iteratively at each level.
3. Early decisions commit most of the life-cycle cost, so invest SE effort in Pre-Phase A, A and B.
4. Engineer the enabling products and the operations, not just the flight hardware.
5. The systems engineer's value is the integrated, balanced, traceable view no single discipline has.

## Connects To
- **NASA Ch 3**: life cycle phases where the engine turns.
- **NASA Ch 4–6**: detail of each of the 17 processes.
- **Kossiakoff Ch 1–3**: same definition of SE, with the "three-dimensional" systems engineer (breadth + depth + management).
