# Kossiakoff Ch 12: Risk Management
*Source: Kossiakoff et al., 3rd ed., Ch 12*

## Core Idea
Every new system development carries uncertainties. Risk management is a major SE challenge, and **program risk must be reduced as program investment rises**. Risk has two components:
- **likelihood**: the probability of failing to meet a goal;
- **criticality**: the impact of that failure.

Kossiakoff recommends keeping the two **separate** (e.g., "medium–high") rather than multiplying them into one number. Risks are traced to requirements, design and test, and they are mitigated with a toolbox of SE actions.

## Frameworks Introduced
- **Risk = likelihood + criticality**:
  - If the impact would be catastrophic, even low likelihood is intolerable.
  - If the likelihood is high, choose a different approach even when the impact is only moderate.
- **Risk likelihood indicators**:
  - **High**: significant extension from past designs; multiple new, untried components; complex components or interfaces; marginal analytical tools and data.
  - **Medium**: moderate extension; complex but not highly stressed components; analytical tools available.
  - **Low**: qualified components; medium complexity; mature technologies and tools.
  - Software adds its own drivers: many external interrupts, concurrency, new operating systems and high logic content are more failure-prone than mostly computational code.
- **Risk criticality** (system impact / program impact):
  - **High**: 50–90% performance degradation or a serious safety problem / 30–70% cost or schedule growth, production cutbacks.
  - **Medium**: 10–50% degradation, short losses of operability, costly support / 10–30% cost or schedule growth, intense oversight, production delays.
  - **Low**: < 10% degradation, occasional brief delays, more maintenance / < 10% cost or schedule growth, vigorous reviews.
- **Risk cube** (3×3 or 5×5 likelihood × criticality display): the probabilities are mostly qualitative and need experienced judgment.
- **Against a single risk factor**: multiplying numerical likelihood × criticality creates an *illusion of quantitative knowledge* and *destroys information*. Keep the two ratings as separate labels.
- **Risk mitigation options**:
  - **Technical and management reviews**: formal design reviews focused on risk areas.
  - **Oversight of designated components**: regular SE oversight of risky components.
  - **Special analysis and testing**.
  - **Rapid prototyping**: for unproven components.
  - **Relief of excessive requirements**: if meeting a requirement makes the solution inordinately complex, costly or unreliable, renegotiate it. Do this rarely, but not too late.
  - **Fallback alternatives**: conservative backup designs, developed in parallel during advanced development. They usually cost performance or money, but are more certain to succeed.
- **Risk traceability and allocation**:
  - Trace risks to requirements: monitor risks that could make a requirement unachievable, and reconsider the requirement if the risk materializes.
  - Trace risks to design: manufacturing, supply chain, quality, labour, subcontractors, integration, compatibility.
  - Trace risks to test and operations.
- **Risk analysis techniques**:
  - Component failure: use the probability of failure or time to failure.
  - Interface chains: the probability that a chain of N independent interfaces/activities all succeed is (1 − Pᵢ)ᴺ. It drops quickly with N.
  - Plot the results on the risk cube.

## Key Concepts
- **Risk likelihood**: the probability that a risk event occurs.
- **Risk criticality**: the severity of the consequences on the system and the program.
- **Risk cube / risk matrix**: a likelihood × criticality grid.
- **Risk management plan**: how risks are identified, assessed, mitigated and reported.
- **Fallback alternative**: a conservative backup design.
- **Relief of requirements**: deliberately relaxing a requirement whose cost outweighs its value.
- **Risk traceability**: the links between risks and requirements, design, test and operations.

## Mental Models
- **Buy down risk before you buy in**: retire the largest uncertainties while the program is cheap (concept and advanced development).
- **Two labels beat one fake number**: "high likelihood, medium criticality" tells you *what kind* of problem it is.
- **Interfaces multiply risk**: with 20 interfaces each 99% reliable, chain success is only about 82%.

## Anti-patterns
- **Single risk score fetish**: L × C = 12 hides whether you face a likely nuisance or a rare catastrophe.
- **No fallback for new technology**: when the new design fails late, there is nothing to switch to.
- **Holding sacred an unachievable requirement**: burning resources on a requirement that should have been relieved early.

## Worked Example
*From the chapter's approach (paraphrased):* a computer system's failure risk is estimated from component failure probabilities and from the number of interfaces that must all work. The result is plotted on a risk cube, and the mitigation (e.g., redundancy) moves the point toward low likelihood.

*Applied illustration with numbers:*
- **Drop chain**: GPS fix → EKF → release-point script → servo command → latch → clean separation. That is N = 6 sequential "interfaces".
- If each has Pᵢ = 0.02 of failing in a given attempt, then P(success) = 0.98⁶ ≈ 0.886, so about 11% of drops fail on the chain alone.
- **Mitigations**:
  - A bench and SITL test campaign to lower each Pᵢ.
  - Remove a link (e.g., run the script on the autopilot instead of a companion computer: N = 5, success ≈ 0.904).
  - Add a go-around if the release conditions are not met.
- **Risk cube placement**: likelihood medium, criticality high (mission failure). Keep both labels.

## Key Takeaways
1. Assess every risk on likelihood and criticality, using defined criteria tables.
2. Keep the two ratings separate; avoid a single multiplied risk number.
3. Choose mitigations: reviews, oversight, special tests, prototyping, requirement relief, fallbacks.
4. Trace risks to requirements, design, test and operations, and update them continuously.
5. Reduce risk early, as investment grows.

## Connects To
- **NASA Ch 6.4**: RIDM + CRM, risk statements, 5×5 matrix.
- **Kossiakoff Ch 13**: advanced development as the main risk-reduction phase.
- **Kossiakoff Ch 15**: reliability calculations (series and parallel).
