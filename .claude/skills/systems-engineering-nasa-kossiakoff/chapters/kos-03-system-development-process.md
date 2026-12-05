# Kossiakoff Ch 3: The System Development Process
*Source: Kossiakoff et al., 3rd ed., Ch 3*

## Core Idea
A system life cycle has three stages: **Concept Development**, **Engineering Development** and **Post-Development**, each split into phases. In every phase, the same **four-step SE method** is applied repetitively:
1. Requirements analysis
2. Functional definition
3. Physical definition
4. Design validation

As the system "materializes", the focus moves from system level down to component level. Testing throughout development exists to resolve the known unknowns and to expose the unknown unknowns.

## Frameworks Introduced
- **Kossiakoff life-cycle model** (stages → phases → main output):

  | Stage | Phase | What SE does | Output |
  |---|---|---|---|
  | Concept Development | Needs analysis | Define and validate the need, show feasibility | Operational requirements |
  | | Concept exploration | Explore feasible concepts | Performance requirements |
  | | Concept definition | Select the preferred concept on performance, cost, schedule and risk | System functional specification (**A-Spec**) |
  | Engineering Development | Advanced development | Identify and reduce risk by analysis, development and test | System development specification (**B-Spec**) |
  | | Engineering design | Preliminary and final design; build and test components (CIs) | Component (build-to) specifications |
  | | Integration and evaluation | Integrate the production prototype, evaluate it, fix deviations | Validated production design / system production specifications |
  | Post-Development | Production | Tooling, manufacture, deliver, support initial operations | Produced system |
  | | Operation and support | Operate, maintain, in-service upgrades | Upgrades |

- **The SE Method (4 steps)**, repeated in each phase:
  1. **Requirements analysis (problem definition)**: why the requirements are needed. Ensure completeness and consistency.
  2. **Functional definition (functional analysis and allocation)**: translate requirements into functions and allocate them.
  3. **Physical definition (synthesis, physical analysis and allocation)**: synthesize alternative physical implementations. Consider all viable alternatives, establish evaluation criteria, prioritize and quantify them. This step also defines the interfaces.
  4. **Design validation (verification, evaluation)**: model the system environment and check the design against the requirements.
- **Evolutionary character of development**:
  - Most systems evolve from predecessors.
  - The system progressively "materializes": documents, diagrams, models and products all change as it matures.
  - Participants change; SE is the constant.
- **Testing throughout development**:
  - Tests verify the resolution of "known unknowns" and uncover "**unknown unknowns (unk-unks)**".
  - Late resolution is extremely costly, so test planning is a prime SE responsibility.
- **Process models**: waterfall (sequential), V (decomposition on the left, integration and test on the right), spiral (iterative risk-driven), incremental and evolutionary.

## Key Concepts
- **A-Spec / B-Spec**: the system functional specification (output of concept definition) / the system development specification (output of advanced development). These are later refined into component specifications and then system production specifications.
- **Configuration item (CI)**: a component under formal configuration control.
- **Materialization**: the progressive transformation of the system from concept to hardware and software.
- **Unk-unks**: unanticipated problems that only appear through test or operation.
- **Predecessor system**: an existing system the new one evolves from; a source of reusable architecture and lessons.

## Mental Models
- **Same four steps, different altitude**:
  - In needs analysis, the method runs at mission level.
  - In engineering design, it runs at component level.
  - If you know which phase you are in, you know at what level to apply the method.
- **Plan tests to hunt unk-unks**: design tests that stress interactions and environments, not just confirm expected behaviour.
- **Treat each specification as the contract for the next phase**: the A-Spec closes concept definition, the B-Spec closes advanced development, and the component and production specs close design.

## Anti-patterns
- **Running the method once**: the SE method is meant to be repeated in every phase with growing detail.
- **Skipping functional definition**: jumping from requirements to hardware loses alternatives and hides missing functions.
- **Late test planning**: test equipment and facilities have long lead times. Discovering unknowns late is the most expensive outcome.

## Worked Example
*Applied illustration: one turn of the SE method at concept-definition level for a payload-drop UAV:*

1. **Requirements analysis**: clarify the "accurate delivery" requirement. Is accuracy measured as a 90th percentile, in what wind, from what altitude?
2. **Functional definition**: navigate to the drop zone → estimate wind → compute the release point → command release → separate the payload cleanly → return.
3. **Physical definition**: alternatives for "compute release point" are on the autopilot (Lua script) or on a companion computer. Alternatives for "release" are a servo latch or an electromagnet. Score the alternatives on latency, reliability, mass and complexity, and define the interfaces.
4. **Design validation**: simulate drops in SITL with wind models and check the error budget.

## Key Takeaways
1. Know the three stages and eight phases, and the specifications they produce (A-Spec → B-Spec → component → production specs).
2. Apply the four-step SE method in every phase, at the appropriate system level.
3. Development is evolutionary. Leverage predecessor systems but expect change.
4. Make test planning an early SE responsibility, aimed at unk-unks.
5. Match the process model (V, spiral, incremental) to the risk and uncertainty of the project.

## Connects To
- **NASA Ch 3**: NASA phases Pre-A to F, an alternative partitioning of the same life cycle.
- **Kossiakoff Ch 5–8**: concept development stage in detail.
- **Kossiakoff Ch 13–17**: engineering development stage in detail.
- **Kossiakoff Ch 18–19**: post-development stage.
