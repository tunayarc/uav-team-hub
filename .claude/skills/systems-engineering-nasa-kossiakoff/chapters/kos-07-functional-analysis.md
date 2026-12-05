# Kossiakoff Ch 7: Functional Analysis
*Source: Kossiakoff et al., 3rd ed., Ch 7*

## Core Idea
Concept definition selects a preferred system configuration and defines the system's functional specifications, together with a development schedule and cost. **Functional analysis** is the engine of this phase:
- it identifies and models what the system must do;
- it **allocates** functions to components;
- it **traces** them to requirements;
- it explores the **concept development space** to generate alternatives.

## Frameworks Introduced
- **Concept definition activities**:
  1. **Performance requirements analysis**: relate the requirements to operational objectives.
  2. **Functional analysis and formulation**: allocate functions to components.
  3. **Concept selection**: choose the preferred concept by trade-off analysis.
  4. **Concept validation**: confirm the validity and superiority of the chosen concept.
- **Functional modelling tools**:
  - **FFBD (functional flow block diagram)**: functions plus the flow of control (sequence, parallelism, branching). Can be layered hierarchically.
  - **IDEF0**: a strict-rule functional model. Each function is a box. **Inputs** enter from the left, **outputs** exit to the right, **controls** enter from the top and **mechanisms** (implementation) enter from the bottom. These are the *ICOMs*.
  - **FBD (functional block diagram)**: the simplest form. Function boxes are joined by labelled directional arrows showing what passes between them; external entities are shown too. There is no flow structure and there are no strict rules.
  - Function names begin with a **verb** (e.g., "measure airspeed").
- **Functional allocation**:
  - Map functions to components, with the functional building blocks of Ch 2 as the vocabulary.
  - Developing alternatives is part art and part science. Use the predecessor system as a baseline, plus brainstorming and other team innovation techniques.
  - Carry comparably effective alternatives forward instead of choosing prematurely.
- **Traceability to requirements**: every function links to the requirement(s) it satisfies, and every requirement is covered by functions.
- **Concept development space**:
  - Start with a **context diagram**: what is in and out of scope, the external entities and the interfaces with their direction.
  - Check its completeness with questions:
    - Is the scope right?
    - Are any entities missing, including future ones?
    - Are the interface directions right?
    - Does it cover regular, emergency and maintenance operations?
    - Are human users represented?
  - Use a **morphological box** to combine options per function and generate concept alternatives creatively.

## Key Concepts
- **Functional analysis**: identify, describe and relate the functions a system must perform.
- **Functional allocation**: assign functions to physical or logical components.
- **FFBD / IDEF0 / FBD**: three functional diagramming techniques, from most to least formal: IDEF0 has the strictest rules, FFBD shows flow, FBD shows only blocks and arrows.
- **ICOM**: Inputs, Controls, Outputs, Mechanisms (IDEF0).
- **Context diagram**: the system as a single box surrounded by the external entities it interacts with.
- **Morphological box**: a matrix of functions × alternative means. Combinations become concepts.
- **Functional specification**: describes what the system must do and how well; the output of concept definition.

## Mental Models
- **Verb-noun or it's not a function**: "Release payload", "Estimate wind". Noun-only boxes ("GPS") are components, not functions.
- **Draw the context diagram before the inside**: wrong scope means wrong requirements.
- **Use the morphological box to escape your first idea**: force at least two means per function.

## Anti-patterns
- **Allocating functions to components you already bought**: the functional analysis becomes post-hoc justification.
- **Missing control flows**: FBDs without sequence or control hide timing and mode logic (e.g., arming, failsafe).
- **Premature concept selection**: dropping comparable alternatives before analysis can discriminate between them.

## Worked Example
*The chapter uses a coffee maker FFD as a simple example. Paraphrased:* functions such as "receive water", "heat water", "receive grounds", "brew" and "dispense" are connected by flows of water, heat and coffee. Controls (the user's on/off command) and mechanisms (heater, pump) show how the IDEF0 view adds structure.

*Applied illustration: morphological box for a payload-delivery UAV:*

| Function | Option A | Option B | Option C |
|---|---|---|---|
| Generate lift | Conventional wing + tail | Twin-boom | Flying wing |
| Provide thrust | Tractor prop | Pusher prop | Twin motors |
| Estimate wind | Airspeed − ground speed | Circle maneuver | Forecast only |
| Compute release point | Autopilot script | Companion computer | GCS-side |
| Release payload | Servo latch | Electromagnet | Bay door |

Concept 1 = A-A-A-A-A (conventional, simple). Concept 2 = B-B-A-B-C (twin-boom pusher with a bay door and a companion computer). Each concept goes to evaluation (Ch 8).

IDEF0 for "Release payload":
- Input: payload loaded.
- Control: release command + arming state.
- Output: payload separated + release confirmation.
- Mechanism: servo latch + 5 V supply.

## Key Takeaways
1. Concept definition = performance requirements analysis + functional analysis + concept selection + concept validation.
2. Model functions with FFBD, IDEF0 or FBD, using verb-based names.
3. Allocate functions to components and trace both ways to requirements.
4. Start the concept development space with a reviewed context diagram.
5. Use a morphological box and team creativity to generate real alternatives.

## Connects To
- **NASA Ch 4.3**: logical decomposition, FFBD and N² diagrams.
- **Kossiakoff Ch 8**: evaluation and selection of the generated concepts.
- **Kossiakoff Ch 9**: functional, physical and allocated architectures.
- **Capella**: System Analysis (system functions, functional exchanges, functional chains).
