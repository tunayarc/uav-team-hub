# Kossiakoff Ch 9: Systems Architecting
*Source: Kossiakoff et al., 3rd ed., Ch 9*

## Core Idea
The systems architect works with the stakeholders, interprets their vision and translates it into a form that designers can build. Architecture is developed as three linked products:
- a **functional** architecture (what the system does);
- a **physical** architecture (what it is made of);
- an **allocated** architecture (which component performs which function).

These are presented through **views** defined by an **architecture framework**. The fundamental purpose of any architecture is to **communicate**.

## Frameworks Introduced
- **Three types of architecture**:
  - **Functional**: the functions/actions the system must perform to achieve its mission. Developed first.
  - **Physical**: the actual components and subsystems, typically a physical block diagram.
  - **Allocated**: the merger of the two. It checks that every function is assigned to a component and every component has a purpose.
- **Architecture framework**:
  - A set of standards prescribing a structured approach, products and principles for developing system architecture.
  - Examples: **DoDAF** (US DoD), **MODAF** (UK), **NAF** (NATO), **UAF** (unified), **TOGAF** (enterprise IT), **Zachman** (enterprise classification).
  - Every large development needs at least a minimum set of views.
- **Three common architectural views**:
  - **Operational view**: the users' or operators' perspective.
  - **Logical view**: the manager's or customer's perspective.
  - **Physical view**: the designers' perspective.
- **Architecture development flow**:
  1. Learn the stakeholders' vision of how the system should operate.
  2. Develop the functional perspective.
  3. Develop the physical perspective.
  4. Consult between the two to allocate all functions and components.
- **Architecture traceability**:
  - Functional elements link to the requirements they satisfy.
  - Physical elements link to the functions they execute.
  - Non-functional requirements (safety, durability, resilience, maintainability, interoperability) are linked to the physical parts that must be evaluated for them.
- **Architecture validation**: first identify the architecture's purpose.
  - A "**to-be**" (future concept) architecture is hard to validate: the right stakeholders may be difficult to find, especially for radical designs.
  - An "**as-is**" architecture, capturing existing systems, can be validated by current users.

## Key Concepts
- **Systems architect**: a liaison between stakeholders and engineers who preserves the system vision.
- **Functional architecture**: the hierarchy and interactions of functions.
- **Physical architecture**: the hierarchy and interconnections of components.
- **Allocated architecture**: the mapping of functions to components, plus the derived interfaces.
- **Architecture framework**: a standard set of viewpoints and products (DoDAF, TOGAF, etc.).
- **View / viewpoint**: a representation of the system for a stakeholder concern / the rules for building that view.
- **As-is vs. to-be architecture**: current state vs. future state.

## Mental Models
- **Architecture is communication**: if a stakeholder cannot read the view, the architecture failed, however correct it is.
- **Function first, form second, then marry them**: the allocation matrix is where gaps (unallocated functions) and gold-plating (purposeless components) appear.
- **Choose views by audience**: operators get operational views, managers logical views, designers physical views.

## Anti-patterns
- **Starting with the physical architecture**: it locks in components before the functions are understood.
- **Framework worship**: producing every view a framework allows, regardless of purpose.
- **Unvalidated to-be architectures**: the architecture embodies assumptions that real users would reject.

## Worked Example
*Applied illustration: allocation matrix (functions × components) for a UAV:*

| Function \ Component | Flight controller | Airspeed sensor | GNSS | Release servo | GCS |
|---|---|---|---|---|---|
| Measure airspeed | | ● | | | |
| Estimate position/wind | ● | ○ | ○ | | |
| Compute release point | ● | | | | |
| Command release | ● | | | | ○ |
| Separate payload | | | | ● | |
| Monitor mission | | | | | ● |

(● = primary, ○ = contributes.) Every row has a ● (no unallocated function) and every column has at least one entry (no purposeless component).

Mapping to Capella (Arcadia):
- operational view ≈ Operational Analysis;
- functional architecture ≈ System Analysis / Logical Architecture functions;
- physical architecture ≈ Physical Architecture;
- allocation ≈ functional allocation to logical and physical components.

## Key Takeaways
1. Develop functional, then physical, then allocated architectures.
2. Use an architecture framework appropriate to the domain, but only the views you need.
3. Present operational, logical and physical views to the matching audiences.
4. Maintain traceability: requirements ↔ functions ↔ components, including non-functional requirements.
5. Validate the architecture against its purpose (as-is vs. to-be).

## Connects To
- **Kossiakoff Ch 7**: functional analysis feeds the functional architecture.
- **Kossiakoff Ch 10**: MBSE tools implement these views.
- **NASA Ch 4.3**: logical decomposition and architecture.
