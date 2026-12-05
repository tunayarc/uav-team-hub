# Kossiakoff Ch 8: Evaluation and Selection
*Source: Kossiakoff et al., 3rd ed., Ch 8*

## Core Idea
Concepts developed in functional analysis are evaluated across the **full alternative space**:
- operational performance and compatibility;
- program cost and schedule (including affordability and life-cycle cost);
- the risks in achieving each of these.

The preferred concept is selected through an organized, exhaustive, semiquantitative, comprehensive and documented **trade-off analysis**. It is then validated and justified to decision-makers.

## Frameworks Introduced
- **Alternatives analysis**:
  - Consider the whole design space for executing the functional architecture.
  - Enumerating combinations is a start. Narrow down to a few feasible concepts for the decision-makers.
- **Operations research techniques**:
  - **Linear programming (LP)**: maximize or minimize an objective function subject to constraints, e.g., best performance per cost.
  - **Decision analysis** visualizes the decision space.
- **Economics and affordability**:
  - Cost estimating and analysis, especially the **Life Cycle Cost Estimate (LCCE)** from cradle to grave.
  - Investment decision analysis.
  - Resource efficiencies.
  - Program cost is derived from the system life-cycle cost.
- **Program risk** = likelihood of failing to achieve the objectives × impact of that failure on the program. Typical sources:
  - unproven technology
  - difficult performance requirements
  - severe environments
  - inadequate funding or staffing
  - an unduly short schedule
- **Trade-off analysis properties for concept selection**:
  - **Organized**: set up as a distinct process.
  - **Exhaustive**: consider the full range of alternatives.
  - **Semiquantitative**: use relative weightings of criteria.
  - **Comprehensive**: consider all major characteristics.
  - **Documented**: describe the results fully.
- **Justification of the selected concept**:
  - Show the validity of the need.
  - Give the reasons for selection over the alternatives.
  - Describe the program risks and how they will be contained.
  - Give evidence of detailed plans (WBS, SEMP).
  - Show previous experience and successes.
  - Present life-cycle costing.
- **Concept validation**: confirm that the selected concept satisfies the operational requirements and is superior, typically by effectiveness analysis and simulation.

## Key Concepts
- **Alternative space**: all combinations of means that could realize the functions.
- **Linear programming**: an optimization with a linear objective and linear constraints.
- **LCCE**: life cycle cost estimate. Development + production + operation and support + disposal.
- **Affordability**: whether the system fits the resources available across its portfolio and lifetime.
- **Program risk**: the combination of the likelihood and impact of not meeting objectives.
- **Concept validation**: evidence that the chosen concept meets needs better than the others.
- **Decision events**: points where choices lock in the schedule and the operational outcome.

## Mental Models
- **Evaluate on three axes simultaneously**: performance, cost/schedule and risk. A concept that wins one axis but is unacceptable on another is not the winner.
- **Think in life-cycle cost, not purchase cost**: operations and support often dominate.
- **Justify as if to a skeptic**: the justification list is a checklist for any design report.

## Anti-patterns
- **Comparing only the favourite and a straw man**: the selection is not exhaustive.
- **Ignoring program risk in selection**: a high-performance concept with unproven technology may lose overall.
- **Undocumented selection**: the rationale is lost, and the decision is re-litigated later.

## Worked Example
*Applied illustration: concept evaluation summary for the UAV:*

| Concept | Performance & compatibility | Cost/schedule | Risk (likelihood/impact) | Verdict |
|---|---|---|---|---|
| Conventional tractor | Good L/D, payload under CG feasible | Lowest build effort | Low/Medium (well understood) | Preferred baseline |
| Twin-boom pusher | Best payload bay access, prop safe for hand handling | Higher build effort (booms, tail joint) | Medium/Medium (boom stiffness, tail flutter) | Strong alternative |
| Flying wing | Light, simple build | Lowest parts count | High/High (CG range vs. 50% payload drop) | Rejected |

The justification to the team or advisors follows the list above:
- the need (rulebook mission);
- the reasons (CG robustness, build time);
- the risks and their containment (CG test, boom load test);
- the plans (WBS, schedule);
- the experience (previous builds);
- the costs (materials + spares).

## Key Takeaways
1. Evaluate concepts across the full alternative space before narrowing.
2. Use OR techniques (LP) and decision analysis where the problem is quantifiable.
3. Include affordability and life-cycle cost, not just development cost.
4. Assess program risk by likelihood and impact from known risk sources.
5. Select with an organized, exhaustive, semiquantitative, comprehensive, documented trade, then validate and justify it.

## Connects To
- **Kossiakoff Ch 11**: the detailed trade-off and decision methods.
- **Kossiakoff Ch 12**: risk management.
- **NASA Ch 4.4 and Ch 6.8**: design solution and decision analysis.
