# Capability → model node map

Status: **approved** by the product owner on 2026-12-06 (D54), with F2 and ekf added to `to` and `land`. It is in `data/model.json`: each `caps` entry has a third element, the list of node keys, e.g. `["fs", "Failsafe (≤ 5 s)", ["F10", "fs", "rc"]]`.

A capability links to the SA functions it exercises and the LA components that do the work. It never links OA or PA elements: `import_model` refuses them. Each linked capability adds one to an element's progress total, and counts as done once its latest test result is a success (results arrive with the project log, Milestone 4).

| Capability | Nodes | Reasoning |
|---|---|---|
| `to` Autonomous take-off | F3, F1, F2, guid, tecs, att, ekf, mis | OA "Take off autonomously" allocates to F3 (follow path) and F1 (lift and thrust). F2 (estimate state) and its component, the state estimator (EKF): the climb-out holds attitude and airspeed from the estimate. In LA the take-off is flown by guidance, TECS and attitude control under the mission manager. F1 is linked here only. |
| `f8` Autonomous figure-eight | F3, F2, guid, tecs, ekf, mis | OA "Fly figure-eight" allocates to F3, F2 and F1; the laps test path following (guidance, TECS) and state estimation (EKF), sequenced by the mission manager. F1 left out: the take-off already tests it. |
| `det` Target detection | F4, cam, det | F4 "Detect targets" is allocated to the camera and the detector; R14 (reject hexagons and triangles) belongs to F4. |
| `drop4` Drop on 4×4 target | F5, F6, F7, geo, carp, rel | A drop needs the target's position (F5, geolocator), the release point (F6, CARP) and the release itself (F7, mechanism). |
| `drop2` Drop on 2×2 target | F5, F6, F7, geo, carp, rel | Same chain as the 4×4 drop; R21's accuracy budget makes CARP and the geolocator the critical parts. |
| `land` Autonomous landing | F3, F2, guid, tecs, att, ekf | OA "Land autonomously" allocates to F3. F2 (estimate state) and the state estimator (EKF): the approach and flare depend on the estimated height and airspeed. Flown by guidance, TECS and attitude control. R20 (no damage on landing) belongs to F3. |
| `vid` Live video on GCS | F16, cam, dl, disp | F16 "Stream live video to GCS" is allocated to the camera, the downlink and the GCS display (R23). |
| `fs` Failsafe (≤ 5 s) | F10, fs, rc | F10 "Enter failsafe" is allocated to the failsafe manager; R04 starts the 5 s from RC signal loss, so the RC link is part of the test. |
| `setup` Setup ≤ 8 min | F14, F11, wing, fus, box, psw | OA "Assemble UAV from box" allocates to F14 (pack into box: wing, fuselage, box) and F11 (power switch, R10 "power off in the box"). |
| `zero` Zero-intervention full mission | F3, F4, F6, F7, mis | R22 lists exactly these functions for "take-off to landing without human input"; the mission manager runs the whole chain. |

Decided (2026-12-06):

- Capabilities do not count toward PA parts. PA progress comes from rail steps and, from Milestone 5, inventory.
- F1 (lift and thrust) is linked to take-off only.
- F2 and ekf are added to take-off and landing.
