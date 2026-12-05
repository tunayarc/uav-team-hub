# Cheatsheet — SE Decisions (NASA + Kossiakoff)

## Which process am I in? (decision tree)
- Don't yet know who wants what, or why → **Stakeholder expectations / needs analysis** (N3, K5): NGOs, objectives tree, ConOps, MOEs.
- Know the need, need measurable "shall"s → **Technical requirements** (N4, K6): App C checklist, MOP and TPM.
- Have requirements, need to know what the system must *do* → **Logical decomposition / functional analysis** (N5, K7): FFBD, IDEF0, N², budgets.
- Have functions, need to pick *how* → **Design solution / evaluation and selection** (N6, K8, K11): alternatives → trade study → TRL check.
- Have parts and need a working whole → **Integration** (N7, K16): sequence, stubs, DSM.
- Need proof → **Verification** (spec, DT) or **Validation** (ConOps, users, OT&E) (N8, K17).
- Something uncertain could hurt → **Risk** (N10, K12).
- Something changed → **CM / requirements management** (N9, N10).

## Decision rules
- **When** writing any requirement, **write** its verification method at the same time, **because** an unverifiable requirement is a wish.
- **When** a requirement says "operator shall…", **move** it to the ConOps; **because** it's an operation, not a product requirement.
- **When** a trade-study winner beats the runner-up by less than the scoring uncertainty, **don't** decide yet: refine the top 1–2 criteria or present both.
- **When** zeroing one weight flips the winner, **state** that the decision hinges on that criterion and **measure** it better.
- **When** a technology is "heritage" but the environment or architecture changed, **rate** it at TRL ≤ 5 until it is shown again.
- **When** entering PDR, **require** TRL ≥ 6 for critical technology (NASA practice).
- **When** a requirement makes the solution inordinately complex, costly or unreliable, **seek relief early** (K12), not after burning resources.
- **When** a new-technology component is critical, **develop a fallback** in parallel (K12).
- **When** integrating, **add one thing at a time and test**, because fault isolation needs it.
- **When** testing, **predict first**, because without a prediction a deviation can't be interpreted.
- **When** risk likelihood and criticality are rated, **keep both labels** (K12); a single product number hides the type of risk.
- **When** a flight or test happens, **log the configuration ID**, otherwise the evidence is invalid after the next change.

## Thresholds & defaults
| Item | Default |
|---|---|
| TRL for critical tech at PDR | ≥ 6 |
| Objectives tree depth | 1–2 levels |
| TPMs to track | 3–6 critical ones |
| Pair-wise scale | 1 equal, 3 more, 5 much more (reciprocals below) |
| Risk criticality (K12) | High: 50–90% perf. loss or 30–70% cost/schedule growth; Medium: 10–50% / 10–30%; Low: < 10% / < 10% |
| Series reliability | R = ∏Rᵢ; failure rates add |
| Parallel (2 units) | R = R₁ + R₂ − R₁R₂ |
| Availability | MTBF/(MTBF + MTTR) |
| Interface chain success | (1 − Pᵢ)ᴺ |
| Requirement words | shall = binding, will = fact, should = goal |

## Verification method selector
| Situation | Method |
|---|---|
| Physical feature, label, dimension, workmanship | Inspection |
| Performance predictable by model; test impractical | Analysis (validated model) |
| Observable function, little data needed | Demonstration |
| Critical, uncertain, safety-related, quantitative | Test (instrumented) |
| Percentile/statistical requirement | Analysis (Monte Carlo) + sample test |

## Integration strategy selector
| Situation | Choose |
|---|---|
| Mostly COTS, well-defined interfaces, small system | Bottom-up |
| Early system-level demo needed, software-heavy | Top-down with stubs (SITL/HIL) |
| Tiny system, mature parts | Big-bang (rarely justified) |
| Mixed hardware + software | Hybrid: hardware bottom-up, software top-down |

## NASA review → evidence (small-project version)
| Review | Must exist |
|---|---|
| MCR | NGOs, draft ConOps, candidate concepts, feasibility |
| SRR | Baselined ConOps + requirements (with rationale and verification method), SEMP |
| PDR | Preliminary design, budgets/TPMs, TRL ≥ 6, risks, preliminary ICDs and V&V plan |
| CDR | Build-to design, final ICDs, V&V plan baselined, FMEA/reliability |
| TRR/FRR | Verification evidence to date, procedures, safety, configuration ID |

## Tells & smells
- Requirements full of "fast, light, robust, easy" → unverifiable, rewrite them.
- No off-nominal scenarios in the ConOps → missing failsafe requirements.
- An N² cell with a flow but no ICD → integration surprise ahead.
- A TPM within its limit but its margin shrinking every review → it will break.
- "It flew fine once" as evidence → no statistical verification.
- A trade study with weights set after the scores → rationalized decision.
- A risk register untouched for weeks → risks unmanaged.
- Integration happening on the flight article → no integration environment.
