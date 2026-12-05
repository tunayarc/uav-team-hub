# NASA Ch 4.2: Technical Requirements Definition
*Source: NASA SP-2016-6105 Rev2, Section 4.2, plus Appendix C*

## Core Idea
Technical Requirements Definition transforms baselined stakeholder expectations into a validated set of **"shall" statements**. Each statement must be:
- clear and unambiguous,
- complete and traceable,
- verifiable and feasible,
- free of implementation.

Each requirement also carries a rationale. **MOPs** and **TPMs** are derived here to track whether the design will meet the MOEs.

## Frameworks Introduced
- **Process activities**:
  1. Prepare to define requirements: understand constraints, the ConOps and the operational environment.
  2. Define requirements: functional, performance, interface, environmental, safety, reliability, human factors, etc.
  3. Define technical requirements in acceptable statements: "shall", with a rationale.
  4. Validate the technical requirements against expectations.
  5. Define MOPs and TPMs.
  6. Establish the technical requirements baseline (usually at SRR).
  7. Capture work products.
- **Requirement types**:
  - **Functional**: what the system must do.
  - **Performance**: how well; quantitative, with tolerances.
  - **Interface**: connections to other systems.
  - **Environmental**: launch, thermal, vibration, EMI, etc.
  - **"-ilities"**: reliability, maintainability, safety, etc.
  - **Human factors**.
  - **Constraints**.
- **The MOE → MOP → TPM chain**:
  - **MOE** (stakeholder view, may be qualitative).
  - → **MOPs**: quantitative, supplier view. There are usually several MOPs per MOE.
  - → **TPMs**: the critical subset of MOPs, *tracked over time* against planned values and margins to detect deficiencies early.
- **Requirement word convention (App C)**:
  - **shall** = binding requirement.
  - **will** = statement of fact or purpose.
  - **should** = goal.
- **Good-requirement checklist (App C), condensed**:
  - **Form**: "The [product] shall [verb] [object] [performance with tolerance] [conditions]". Use active voice and one thought per statement.
  - **Implementation-free**: state WHAT, not HOW. Ask "why do you need it?" to find the real requirement.
  - **Not an operation**: "The operator shall…" is almost always an operational statement, not a product requirement. Put it in the ConOps.
  - **Positive form**: avoid "shall not" where possible.
  - **TBD/TBR**: minimize TBDs. Prefer a best estimate marked TBR, with an owner and a closure date.
  - **Rationale**: each requirement carries one, including its assumptions.
  - **No ambiguous terms**: e.g., "as appropriate", "etc.", "and/or", "but not limited to".
  - **No unverifiable words**: e.g., "flexible, easy, sufficient, safe, adequate, user-friendly, fast, lightweight, small, maximize, minimize, robust", or other "-ly" and "-ize" words.
  - **Traceable**: bidirectionally traceable to a parent requirement or NGO, and uniquely numbered.
  - **Testability**: verifiable by test, analysis, inspection or demonstration.
  - **Tolerance sanity**: "What is the worst thing that could happen if the tolerance was doubled or tripled?"
  - **Necessity**: "What is the worst that could happen if the requirement was not included?" If nothing, it is a want, not a need.

## Key Concepts
- **Technical requirements baseline**: the approved, configuration-controlled requirement set (e.g., SRD, PRD, IRD, SRS).
- **MOP (Measure of Performance)**: a quantitative measure that, when met, helps ensure an MOE is satisfied.
- **TPM (Technical Performance Measure)**: a critical MOP monitored and trended against planned values. Examples: mass, power, link margin, pointing accuracy.
- **Rationale**: the recorded reason for a requirement. It prevents later "requirement creep" and supports change decisions.
- **TBD / TBR**: To Be Determined (value unknown) / To Be Resolved (value estimated, pending confirmation).
- **Derived requirement**: a requirement created by design decisions rather than directly by stakeholders.
- **Allocated requirement**: a parent requirement apportioned to a lower-level element.

## Mental Models
- **Every "shall" should have a verification method in mind when written**: if you cannot imagine the test or analysis, rewrite the requirement.
- **Think of TPMs as a budget with a margin burn-down chart**: track the current best estimate vs. the allocation over time. A shrinking margin is an early warning.
- **Use the "why?" ladder**: asking "why?" climbs from an implementation-flavoured statement to the real need.

## Anti-patterns
- **Design-in-disguise requirements**: "shall use a Pixhawk 6X" (unless it is a genuine constraint).
- **Compound requirements**: "shall fly 30 min and carry 2 kg and survive rain". Split them; each needs its own verification.
- **Vague adjectives**: "lightweight", "robust", "fast". Replace them with numbers and conditions.
- **Requirements without rationale**: nobody remembers why a value exists, so nobody dares change it, or everybody does.

## Worked Example
*Rewriting weak requirements using the App C checklist (applied illustration):*

| Weak | Problem | Improved |
|---|---|---|
| "The UAV shall be lightweight." | Unverifiable adjective | "The UAV shall have a maximum takeoff mass ≤ 4.0 kg including payload." |
| "The UAV should fly long." | "should" = goal; vague | "The UAV shall complete a 20 min mission at sea-level ISA with ≤ 8 m/s wind while retaining ≥ 25% battery energy." |
| "The operator shall release the payload over the target." | An operation, not a product requirement | "The payload release subsystem shall release the payload upon autopilot command within 50 ms." |
| "The autopilot shall be safe." | Unverifiable | "The UAV shall enter RTL mode within 1 s after the RC and GCS links have both been lost for ≥ 2 s." |

MOE → MOP → TPM chain for delivery accuracy:
- **MOE**: payload delivered "accurately".
- **MOPs**: horizontal release error ≤ 5 m (90th percentile); release timing latency ≤ 50 ms; position estimate error ≤ 2 m.
- **TPM**: simulated drop error (Monte Carlo), tracked every design iteration.

## Key Takeaways
1. Write requirements as "The [product] shall…" with numbers, tolerances and conditions.
2. Every requirement needs a rationale, a unique ID, a parent trace and a verification method.
3. Separate requirements (product) from ConOps (operations) and from the SOW (tasks for people).
4. Derive MOPs from MOEs, then pick a few TPMs to trend with margins.
5. Use the App C checklist as a peer-review tool before SRR.

## Connects To
- **NASA Ch 4.1**: source of the expectations.
- **NASA Ch 6.2**: requirements management (traceability, change control).
- **NASA Ch 5.3**: verification of each "shall".
- **NASA App D**: Requirements Verification Matrix.
- **Kossiakoff Ch 6**: requirements hierarchy (operational → system → performance → component) and MOE/MOP definitions.
