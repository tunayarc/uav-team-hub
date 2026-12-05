# Kossiakoff Ch 2: Structure of Complex Systems
*Source: Kossiakoff et al., 3rd ed., Ch 2*

## Core Idea
Complex systems are hierarchies of subsystems, components, subcomponents and parts. The systems engineer's domain extends **from the system down to the component level, across all disciplines**. The specialist's domain runs from parts up to components, within one discipline. **Components (system building blocks)** and their **interfaces** are therefore the level at which the SE must understand the system.

## Frameworks Introduced
- **System hierarchy**: system → subsystems → components → subcomponents → parts.
  - SE domain: system to component, across disciplines.
  - Design specialist domain: part to component, within one discipline.
- **System building blocks**: components that perform a distinct, significant function within a single engineering discipline. They have both functional and physical attributes.
- **Functional elements: four classes by operating medium**:
  - **Signal elements**: sense and communicate information.
  - **Data elements**: interpret, organize and manipulate information.
  - **Material elements**: provide structure and process material.
  - **Energy elements**: provide energy or power.
- **Components: six classes by materials of construction**:
  - Electronic
  - Electro-optical
  - Electromechanical
  - Mechanical
  - Thermomechanical
  - Software
- **System environment** (everything outside that interacts with the system):
  1. System operators (part of the system function, but outside the delivered system).
  2. Maintenance, housing and support systems.
  3. Shipping, storage and handling.
  4. Weather and other physical environments.
  5. Threats.
- **Interface interaction categories**:
  - **Connect**: transfer signal, data, material or energy.
  - **Isolate**: prevent unwanted interaction (e.g., shielding, vibration isolation).
  - **Convert**: change form (e.g., a connector between different standards, a transducer).
  - Interfaces require identification, specification, coordination and control.
  - **Test interfaces** are provided for integration and maintenance.
- **Complexity: systems of systems (SoS) characteristics**:
  - operational independence
  - managerial independence
  - geographic distribution
  - emergent behaviour
  - evolutionary development
  - self-organization
  - adaptation
  - **Enterprise systems** add social systems, which makes complexity less predictable.

## Key Concepts
- **Subsystem**: a major portion of the system performing a closely related subset of functions.
- **Component**: a building block within a single discipline; the lowest level the SE must master.
- **Functional element**: the functional equivalent of a component, classified by medium (signal, data, material, energy).
- **External interface**: a boundary between the system and its environment.
- **Internal interface**: a boundary between system elements.
- **Emergent behaviour**: behaviour arising from interactions, not present in any single element.
- **Test interface (test point)**: an access point designed in for integration and maintenance testing.

## Mental Models
- **Know the system to component depth, not part depth**: enough to judge interfaces, risks and trades, without redesigning resistors.
- **Classify every function by medium**: signal, data, material and energy flows make interfaces visible. Every flow crossing a boundary is an interface to specify.
- **Design test interfaces in**: integration and field troubleshooting depend on them.

## Anti-patterns
- **Forgetting the operator and maintainer as part of the system environment**: usability and maintainability then fail.
- **Ignoring shipping, storage and handling environments**: damage occurs before the system ever operates.
- **No designed-in test access**: integration then requires taking things apart.

## Worked Example
*Applied illustration: building-block view of a UAV avionics chain:*

| Functional element (medium) | Component (class) |
|---|---|
| Sense attitude/rates (signal) | IMU (electromechanical/MEMS) |
| Estimate state, run control law (data) | Flight controller + firmware (electronic + software) |
| Store and deliver energy (energy) | Li-ion pack + power module (electronic/electrochemical) |
| Produce thrust (energy → material motion) | ESC + motor + prop (electronic + electromechanical + mechanical) |
| Carry loads (material) | Wing spar, fuselage (mechanical) |
| Release payload (material) | Servo latch (electromechanical) |

Interfaces by category:
- **Connect**: power bus, servo PWM, telemetry link.
- **Isolate**: vibration dampers for the flight controller, EMI separation of GPS from ESC wiring.
- **Convert**: BEC (power conversion 22 V → 5 V), pitot (pressure → airspeed).

## Key Takeaways
1. Model the system as a hierarchy and work down to the component level.
2. Use the four functional element classes and six component classes to organize understanding.
3. Define the system environment, including operators, support, handling, weather and threats.
4. Specify and control every interface (connect, isolate, convert), and design in test interfaces.
5. Recognize SoS and enterprise characteristics when the system is part of something larger.

## Connects To
- **Kossiakoff Ch 7 and Ch 9**: functional elements in functional analysis and architecture.
- **Kossiakoff Ch 20 and Ch 21**: SoS and enterprise SE.
- **NASA Ch 6.3**: interface management.
