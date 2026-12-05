# Kossiakoff Ch 14: Software Systems Engineering
*Source: Kossiakoff et al., 3rd ed., Ch 14*

## Core Idea
Most modern systems are **dominated by software**, so software engineering is now a full part of system development.
- **Software engineering**: the development and delivery of software products.
- **Software systems engineering**: the application of SE principles to that discipline.

Software differs intrinsically from hardware. It is near-infinitely variable, has few standard components, carries the most critical functions, has many deep and invisible interfaces, is easily changed, fails abruptly and is hard to visualize. These differences demand specific life-cycle models, design methods and management.

## Frameworks Introduced
- **Software = instructions (code) + data structures + documentation**.
- **Software categories**:
  - **System software**: provides services to other software.
  - **Embedded software**: provides functions inside a larger system.
  - **Application software**: stand-alone services.
- **Software-dominated system categories**:
  - **Software-embedded**: mostly hardware, controlled by software. Examples: vehicles, spacecraft, robots, UAVs.
  - **Software-intensive**: computers and networks where software does almost everything. Examples: finance, reservations.
  - **Data-intensive computing**: large-scale computation. Examples: weather prediction, decryption.
- **Intrinsic software vs. hardware differences**:
  - near-infinite variability of structural units;
  - few common components;
  - most critical functions are assigned to software;
  - more numerous, deeper and less visible interfaces;
  - no inherent size or function limits;
  - easily changed, yet simple changes may need extensive retesting;
  - abrupt failures without warning;
  - abstract and hard to visualize.
- **Four basic software life-cycle models**:
  1. **Linear** (waterfall with feedback).
  2. **Incremental**: repeated cycles add capability until it is complete.
  3. **Evolutionary**: early increments for experimentation and learning; later ones are shaped by that experience.
  4. **Agile**: development steps combined for rapid yet robust delivery, e.g., Scrum's short iterative cycles with strong teaming.
- **Software requirements**:
  - For software-embedded systems, the performance requirements are set at system level and verified by the software developers.
  - For software-intensive systems, they are set with close customer interaction, may need rapid prototyping and should not unreasonably stress extensibility.
  - Steps: elicitation → analysis and negotiation → documentation → validation.
- **Design methodologies**:
  - **Structured analysis and design**: functional decomposition, program modules, top-down allocation.
  - **Object-oriented analysis and design (OOAD)**: classes and objects that encapsulate data with operations; iterative.
  - Others: robustness analysis, and hybrid approaches combining structured and OO methods.
  - **UML** supports all OO phases with multiple diagram types and is an industry standard.
- **Coding and unit test**:
  - Source code in a high-level language; every unit gets a unit test before acceptance.
  - The language must fit the software type, the compiler availability, the methodology and the staff experience.
- **Prototyping**:
  - **Exploratory (throwaway)**: discard after learning.
  - **Evolutionary**: build on it, so quality must be built in from the start.
- **Software integration and test; software engineering management**:
  - Process maturity via **CMMI** (Capability Maturity Model Integration), which defines organizational maturity levels.
  - Estimation, metrics and configuration management of code.

## Key Concepts
- **Embedded software**: software providing functions within a larger hardware system.
- **Software-embedded system**: a predominantly hardware system controlled by software.
- **Incremental vs. evolutionary development**: planned increments to a known end state vs. increments shaped by learning.
- **Agile / Scrum**: iterative, short-cycle, team-centric development.
- **OOAD vs. structured design**: objects that encapsulate data and behaviour vs. a functional module hierarchy.
- **Unit test**: verification of an individual program unit.
- **CMMI**: a process-maturity model for organizations.

## Mental Models
- **Treat every software change as a hardware rework**: easy to make does not mean safe to make. Retest proportionally.
- **Software owns the critical functions, so give it critical attention**: in UAVs, the failsafe, the mode logic and the release logic live in software.
- **Choose throwaway or evolutionary prototypes consciously**: don't let a hack become flight code by accident.

## Anti-patterns
- **"It's just a parameter change"**: untested parameter changes causing crashes is a classic.
- **Evolutionary prototype without quality from day one**: technical debt then becomes flight risk.
- **Software requirements derived after the hardware is frozen**: software becomes the dumping ground for every unresolved system issue.

## Worked Example
*Applied illustration: software SE for UAV mission logic:*

- **Category**: software-embedded system; ArduPilot (system and embedded software) plus a Lua mission script (application-like).
- **Life-cycle model**: incremental.
  - Increment 1: waypoint mission + failsafes.
  - Increment 2: fixed release point.
  - Increment 3: wind-compensated release point.
  - Each increment goes through SITL → HIL → flight.
- **Requirements**: derived from the system level (e.g., release latency ≤ 50 ms; go-around if heading error > 10°). Each has a unit test (Lua function tested with recorded inputs) and a SITL scenario test.
- **CM**: Git tags per flight; the parameter file is versioned alongside the code; any parameter change requires a SITL regression run.

## Key Takeaways
1. Treat software as a first-class system element with its own SE discipline.
2. Recognize the software/hardware differences, especially abrupt failure and the cost of changes.
3. Pick a life-cycle model (linear, incremental, evolutionary, agile) suited to the uncertainty.
4. Derive embedded-software requirements from system requirements. Unit-test every unit.
5. Manage software with CM, metrics and process maturity (CMMI).

## Connects To
- **Kossiakoff Ch 3**: system life cycle vs. software life cycles.
- **Kossiakoff Ch 16 and 17**: software integration within system integration and test.
- **NASA Ch 5.3**: software verification; NASA-HDBK-2203 for software reviews.
