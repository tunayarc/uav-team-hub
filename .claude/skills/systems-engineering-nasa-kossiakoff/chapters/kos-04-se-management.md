# Kossiakoff Ch 4: Systems Engineering Management
*Source: Kossiakoff et al., 3rd ed., Ch 4*

## Core Idea
SE is the part of project management that provides technical guidance, system integration and technical coordination. Its primary planning tools are:
- the **Work Breakdown Structure (WBS)**, which gives every piece of work a place;
- schedule networks with the **Critical Path Method (CPM)**;
- the **SEP/SEMP**, which define how the technical effort will be run.

The SE organization must communicate "what, when and why" across all participants.

## Frameworks Introduced
- **Roles**:
  - The program/project manager owns cost, schedule and the customer relationship.
  - The systems engineer owns technical direction, integration and technical coordination.
  - They work as partners in planning, budgeting and execution.
- **WBS** (typical defense-style example):
  - **Level 1**: the system project.
  - **Level 2**:
    - 1.1 System product
    - 1.2 System support
    - 1.3 System testing
    - 1.4 Project management
    - 1.5 Systems engineering
  - **Level 3**: subsystems under the system product, plus assembly and auxiliary equipment.
  - **Level 4**: components.
  - **Level 5**: work packages per component (functional design, engineering design, fabrication, unit test, documentation). At this level and below, elements are phrased with action verbs.
  - Integration and test is done per subsystem, then for the total system.
  - The WBS is the basis for scheduling, costing, monitoring and cost control.
- **Critical Path Method (CPM)**: build a network of sequential activities from the WBS work elements. The longest path determines the duration; the PM and SE focus on it.
- **SEP vs. SEMP**:
  - **SEP (Systems Engineering Plan)**: often a government (customer) document. It addresses the program's requirements, overall technical approach and metrics.
  - **SEMP (SE Management Plan)**: typically the contractor's document. It plans the implementation of all SE tasks and defines the roles and responsibilities of all participants.
- **Organization of SE**:
  - SE spans disciplines and organizations while adapting to the company structure.
  - Large programs use a system analysis staff and formal **system design teams**: integrated product teams with subsystem, subcontractor, software, support-engineering, test and specialty (concurrent engineering) members, and sometimes user representatives.
  - SE's role in those teams is to keep the focus on the success of the *entire* system.
  - SE provides the technical reviews for all participants.

## Key Concepts
- **WBS**: a hierarchical subdivision of the total effort into successively smaller, manageable work elements.
- **Work package**: the lowest WBS element, with defined scope, budget, schedule and responsible owner.
- **CPM / critical path**: the longest dependency chain through the schedule network.
- **SEP / SEMP**: the customer-level SE plan / the developer's SE management plan.
- **IPT (integrated product team)**: a cross-functional team responsible for a product.
- **Concurrent engineering**: including production, test, support and other specialists in design from the start.
- **Technical review**: a structured SE-led assessment of design maturity.

## Mental Models
- **If it isn't in the WBS, nobody is doing it**: integration, test equipment and documentation are the usual orphans.
- **Manage the critical path, watch the near-critical paths**: a small slip on a near-critical task can create a new critical path.
- **SE communicates "what, when, why"**: the PM handles "how much and by when"; the SE makes sure everyone knows the technical intent.

## Anti-patterns
- **WBS that mirrors the org chart instead of the product**: cross-team products such as harnesses and integration fall through the cracks.
- **No SE or integration WBS element**: SE effort becomes invisible, unfunded overhead.
- **Design teams optimizing subsystems in isolation**: no one owns whole-system success.

## Worked Example
*Applied illustration: 5-level WBS fragment for a student UAV (structure follows the chapter's template):*

- 1 UAV project
  - 1.1 System product
    - 1.1.1 Airframe
      - 1.1.1.1 Wing: functional design, CAD, fabrication, load test, documentation
    - 1.1.2 Propulsion & power
    - 1.1.3 Avionics & software
    - 1.1.4 Payload release
    - 1.1.5 Integration fixtures (CG jig, thrust stand)
  - 1.2 System support: GCS setup, spares, tools, transport case
  - 1.3 System testing: SITL, ground tests, flight test campaign
  - 1.4 Project management: schedule, budget, sponsor relations
  - 1.5 Systems engineering: requirements, ICDs, risk, reviews, reports

Critical path (typical): wing manufacture → integration → first flight → drop tests. The long-lead carbon parts and the motor order often drive the schedule.

## Key Takeaways
1. Build a product-oriented WBS with explicit SE, test and integration elements.
2. Use CPM to find and manage the critical path.
3. Document how SE will be done (SEMP), including roles and reviews.
4. Organize cross-functional design teams; SE keeps them focused on whole-system success.
5. Communicate "what, when and why" continuously.

## Connects To
- **NASA Ch 6.1**: technical planning and SEMP.
- **NASA App J**: SEMP outline.
- **Kossiakoff Ch 12**: risk management as part of SE management.
