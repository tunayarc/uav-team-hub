# Patterns & Techniques — Systems Engineering (NASA + Kossiakoff)

## Write a Good Requirement (NASA App C)
**When to use**: every requirement, and every peer review of a requirements set.
**How**:
- Use the form "The [product] shall [verb] [object] [value ± tolerance] [conditions]", with one thought per statement.
- Add a rationale, a unique ID, a parent trace and a verification method (T/A/I/D).
- Remove vague words; state what, not how; minimize TBDs (use TBR with an owner and a date).
- Ask the two worst-case questions: "What if it were not included?" and "What if the tolerance were doubled or tripled?"
**Trade-offs**: rigor costs time; untestable requirements cost far more later.

## MOE → MOP → TPM Tree (NASA 4.1–4.2, Kossiakoff Ch 6)
**When to use**: linking stakeholder success to engineering parameters and progress tracking.
**How**:
- MOE (stakeholder view) → 2+ MOPs (quantitative) → a few TPMs tracked with planned profiles and margins at each milestone.
**Trade-offs**: too many TPMs dilute attention; pick the 3–6 that threaten success.

## ConOps Walkthrough (NASA 4.1, Kossiakoff Ch 5)
**When to use**: before writing system requirements; when requirements feel incomplete.
**How**:
- Step through each phase and scenario, nominal and off-nominal.
- At each step ask: what must the system do? Who decides, the human or the machine? What interfaces are active?
- Record the new functions and requirements.
**Trade-offs**: time-consuming, but cheapest at this stage.

## Objectives Tree (Kossiakoff Ch 5)
**When to use**: clarifying what matters before defining functions.
**How**:
- Overarching objective → primary → secondary objectives ("provide…").
- Stop when an objective becomes verifiable or turns into a function. Keep it 1–2 levels deep.
**Trade-offs**: deeper trees drift into design.

## Functional Analysis with FFBD / IDEF0 / N² (NASA 4.3, App F; Kossiakoff Ch 7)
**When to use**: decomposing requirements into functions and interfaces.
**How**:
- Verb-noun functions.
- FFBD for sequence and logic; IDEF0 boxes with inputs (left), controls (top), outputs (right), mechanisms (bottom).
- N² matrix for interfaces: every off-diagonal cell needs an interface definition and an owner.
**Trade-offs**: formality vs. speed; FBD is a quick start.

## Morphological Box (Kossiakoff Ch 7)
**When to use**: generating concept alternatives.
**How**:
- Rows are functions; columns are alternative means.
- Pick consistent combinations to form 3–5 concepts.
**Trade-offs**: combinatorial explosion; screen with musts first.

## Error / Performance Budget Allocation (NASA 4.3)
**When to use**: end-to-end performance requirements (accuracy, latency, mass, power).
**How**:
- Decompose into contributions and allocate each with a margin.
- Combine independent errors by RSS and additive budgets (mass, power, latency) by sum.
- Track the budgets as TPMs.
**Trade-offs**: over-tight allocations push cost to one subsystem; rebalance iteratively.

## Functional / Physical / Allocated Architecture (Kossiakoff Ch 9)
**When to use**: defining the system architecture.
**How**:
1. Build the functional architecture.
2. Build the physical architecture.
3. Build the allocation matrix (functions × components). Check that there are no unallocated functions and no purposeless components.
**Trade-offs**: allocation choices drive interfaces; minimize coupling.

## Seven-Step Trade Study (Kossiakoff Ch 11; NASA 6.8)
**When to use**: any significant choice among alternatives.
**How**:
1. Define the objective.
2. Identify the alternatives; screen them with the musts.
3. Define the criteria as MOEs.
4. Set the weights by pair-wise comparison or AHP, before scoring.
5. Assign value ratings: subjective, step function or utility function, with operationally defined scales.
6. Compute weighted scores.
7. Run a sensitivity analysis (zero or vary each weight).
- If the result is not decisive, analyze further or present the close options.
**Trade-offs**: false precision; weights encode values, so document their rationale.

## Pair-Wise Weighting (Kossiakoff Ch 11)
**When to use**: eliciting criterion weights from stakeholders.
**How**:
- Build a reciprocal matrix (1, 3, 5 = equal, more, much more important; reciprocals below the diagonal).
- Weight = row sum / total. Full AHP uses the principal eigenvector.
- Record the rationale for each pair.
**Trade-offs**: inconsistency in judgments; check consistency.

## Risk Statement and Register (NASA 6.4, Kossiakoff Ch 12)
**When to use**: continuous risk management.
**How**:
- Write the statement as "Given [condition], [departure] may occur, leading to [consequence]".
- Rate likelihood and criticality separately, using defined tables.
- Choose a handling option (mitigate, accept, watch, research) with triggers and an owner.
- Review the register regularly.
**Trade-offs**: register overhead; keep it short and live.

## Risk Mitigation Toolbox (Kossiakoff Ch 12)
**When to use**: a risk is rated medium or high.
**How**: management and technical reviews; special oversight; special analysis and tests; rapid prototyping; relief of excessive requirements; fallback alternatives.
**Trade-offs**: fallbacks cost performance or money but buy certainty.

## Interface Chain Probability (Kossiakoff Ch 12)
**When to use**: estimating the likelihood that a multi-step chain succeeds.
**How**: P(success) = (1 − Pᵢ)ᴺ for N independent steps. Reduce N or Pᵢ.
**Trade-offs**: assumes independence; common-cause failures make it optimistic.

## Reliability Block Math (Kossiakoff Ch 15)
**When to use**: allocating reliability; deciding on redundancy.
**How**:
- Series: R = ∏Rᵢ. Parallel: R = 1 − ∏(1 − Rᵢ).
- Exponential model: R = e^(−t/MTBF), λ = 1/MTBF, and failure rates add in series.
- Availability: A = MTBF/(MTBF + MTTR).
- Put redundancy where the unreliability is largest.
**Trade-offs**: redundancy adds mass, cost and complexity, and common-mode failures.

## Successive Refinement (NASA 4.4)
**When to use**: design definition under uncertainty.
**How**: loop goals → concepts → trades → select → increase resolution. Keep 2–3 concepts alive until the analysis discriminates.
**Trade-offs**: carrying alternatives costs effort; dropping them early costs options.

## TRL Assessment (NASA 4.4, App G)
**When to use**: technology risk, at PDR and before committing.
**How**:
- Rate each critical element TRL 1–9 *for this environment*, and estimate AD².
- Target TRL 6 by PDR.
- Treat modified heritage as technology development.
**Trade-offs**: optimism bias; use independent assessors.

## Incremental Integration (NASA 5.2, Kossiakoff Ch 16)
**When to use**: assembling any multi-element system.
**How**:
- Choose bottom-up, top-down with stubs, or a hybrid. Sequence by DSM dependencies.
- Test at every step with pass/fail criteria. Build simulators and fixtures early.
**Trade-offs**: stubs cost effort; big-bang costs fault isolation.

## Verification Matrix and V&V (NASA 5.3–5.4, App D; Kossiakoff Ch 17)
**When to use**: closing requirements and proving operational suitability.
**How**:
- RVM: requirement → method (T/A/I/D) → level → success criteria → evidence.
- Verification against specifications (DT); validation against the ConOps with users (OT&E).
- Predict the outcomes before testing. Test as you fly.
**Trade-offs**: testing is expensive; use analysis where confidence is adequate.

## Configuration Management (NASA 6.5, Kossiakoff Ch 15)
**When to use**: from the first baseline onward.
**How**:
- Identify CIs.
- Define the baselines (functional → allocated → product).
- Control changes via the CCB with impact analysis.
- Do status accounting.
- Hold functional and physical audits.
**Trade-offs**: bureaucracy vs. integrity; scale the formality to the risk.

## Tailoring with a Compliance Matrix (NASA 3.11)
**When to use**: small or low-risk projects.
**How**: list each process requirement → compliant, tailored or waived, with a rationale. Combine reviews and documents; prefer models to documents.
**Trade-offs**: under-tailoring wastes effort; silent skipping hides risk.
