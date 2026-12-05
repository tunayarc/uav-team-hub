# NASA Ch 5.0–5.2: Product Realization Overview, Product Implementation and Product Integration
*Source: NASA SP-2016-6105 Rev2, Sections 5.0–5.2; Appendix H (integration plan outline)*

## Core Idea
Product realization is the right side of the V. Products are made, bought or reused at the lowest level (**Implementation**), then assembled stepwise into higher-level products (**Integration**). Each assembled level is verified and validated before moving up. Integration is planned from the start, not improvised at the end.

## Frameworks Introduced
- **The five realization processes**: Implementation → Integration → Verification → Validation → Transition. They are applied bottom-up at each level of the PBS.
- **Product Implementation: make, buy or reuse**:
  - **Buy (COTS)**: review the vendor data and the product's fit for the environment. Perform receiving inspection and acceptance.
  - **Make**: fabricate or code to the design description, with peer reviews and workmanship standards.
  - **Reuse**: verify that the reused product meets the V&V needed *in the new system*. Its pedigree in the original application does not carry over automatically. Document any gaps.
  - Activities:
    1. Prepare to conduct implementation.
    2. Perform the implementation (procure, make or reuse).
    3. Capture work products: manuals, as-built data, "pedigree".
- **Product Integration**:
  - Activities:
    1. Develop an **integration strategy** and a detailed plan and sequence.
    2. Prepare the integration environment, including facilities, tools, fixtures and people.
    3. Obtain the lower-level products, already verified and validated.
    4. Confirm that the products are ready for integration.
    5. Assemble and integrate.
    6. Capture work products.
  - The integration strategy weighs technical, cost and schedule factors. It defines the order in which elements are assembled and how each intermediate configuration is tested.
- **Integration plan contents (App H)**: integration sequence, facilities, test equipment, interface verification, roles and contingency handling.
- **Interfaces as the centre of integration**: most integration problems are interface problems. Integration confirms that all system interactions are identified and properly balanced.

## Key Concepts
- **Product realization**: making the designed products real and showing they work.
- **COTS**: commercial off-the-shelf items.
- **Pedigree**: the history and evidence for a reused or procured product.
- **Integration strategy**: the planned order and method of combining components into higher assemblies.
- **Integration environment**: the facilities, fixtures, simulators and test equipment for integration.
- **Enabling products**: needed here, e.g., integration fixtures, harness test boxes, simulators.
- **As-built configuration**: the actual product, documented, including deviations from the design.

## Mental Models
- **Integrate incrementally and test at each step**: when something breaks, the cause is in the last thing added.
- **Treat a reused product's history as a hypothesis, not proof**: new loads, temperatures, vibration or software interfaces can invalidate heritage.
- **Plan integration when you design the architecture**: the order of integration and the test points are architectural decisions.

## Anti-patterns
- **"Big bang" integration**: assembling everything at once makes fault isolation nearly impossible.
- **Accepting COTS without receiving inspection**: counterfeit, mis-labelled or out-of-spec parts enter the system.
- **Integration without interface verification**: connectors, pinouts, protocols and units mismatch (classic unit and sign errors).

## Worked Example
*Applied illustration of an incremental integration sequence for a student UAV:*

1. **Bench**:
   - Power system: battery → power module → ESC → motor with a prop on the thrust stand. Measure current and thrust and check them against the power budget.
   - Avionics: flight controller + GPS + airspeed + telemetry on the bench. Check sensor orientation, calibration and the RC/GCS link.
2. **Software-in-the-loop (SITL)**: the mission, failsafes and drop logic in a simulator before any hardware.
3. **Hardware-in-the-loop**: the real flight controller driving a simulator. Servos are connected and their directions checked.
4. **Airframe integration**:
   - Install avionics and harness. Check control-surface throws and directions.
   - Do the CG measurement, with and without payload.
5. **Ground tests**: range test, motor run-up with vibration logging, release mechanism functional test.
6. **Flight tests, incremental**: manual → stabilized → auto waypoints → drop with a dummy payload → full mission.

Each step has pass/fail criteria. The next step starts only when the current one passes.

## Key Takeaways
1. Decide make, buy or reuse for each component. Verify reused and COTS items in the new environment.
2. Write an integration strategy and sequence early, then build the integration environment.
3. Integrate only verified lower-level products, incrementally, testing at each step.
4. Most integration failures are interface failures. Verify the interfaces explicitly.
5. Record the as-built configuration and the deviations.

## Connects To
- **NASA Ch 5.3–5.5**: verification, validation and transition of the integrated product.
- **NASA Ch 6.3**: interface management.
- **Kossiakoff Ch 16**: integration (component → subsystem → system) and its test equipment.
