# Capability → model node map (draft for approval)

Status: **draft**, 2026-12-06. Not in `data/model.json` yet: until the product owner approves it, `Capability.nodes` stays empty and node progress uses only progress-rail ticks (SPEC §4.1).

Once approved, each `caps` entry in `data/model.json` gets a third element, the list of node keys: `["fs", "Failsafe (≤ 5 s)", ["F10", "fs", "rc"]]`. A capability links to the SA functions it exercises and the LA components that do the work; PA nodes inherit nothing automatically. The latest test result of each linked capability then counts toward those nodes' progress (Milestone 4).

| Capability | Nodes | Reasoning |
|---|---|---|
| `to` Autonomous take-off | F3, F1, guid, tecs, att, mis | OA "Take off autonomously" allocates to F3 (follow path) and F1 (lift and thrust); in LA the take-off is flown by guidance, TECS and attitude control under the mission manager. |
| `f8` Autonomous figure-eight | F3, F2, guid, tecs, ekf, mis | OA "Fly figure-eight" allocates to F3, F2 and F1; the laps test path following (guidance, TECS) and state estimation (EKF), sequenced by the mission manager. F1 left out: the take-off already tests it. |
| `det` Target detection | F4, cam, det | F4 "Detect targets" is allocated to the camera and the detector; R14 (reject hexagons and triangles) belongs to F4. |
| `drop4` Drop on 4×4 target | F5, F6, F7, geo, carp, rel | A drop needs the target's position (F5, geolocator), the release point (F6, CARP) and the release itself (F7, mechanism). |
| `drop2` Drop on 2×2 target | F5, F6, F7, geo, carp, rel | Same chain as the 4×4 drop; R21's accuracy budget makes CARP and the geolocator the critical parts. |
| `land` Autonomous landing | F3, guid, tecs, att | OA "Land autonomously" allocates to F3 (and F1); the landing is flown by guidance, TECS and attitude control. R20 (no damage on landing) belongs to F3. |
| `vid` Live video on GCS | F16, cam, dl, disp | F16 "Stream live video to GCS" is allocated to the camera, the downlink and the GCS display (R23). |
| `fs` Failsafe (≤ 5 s) | F10, fs, rc | F10 "Enter failsafe" is allocated to the failsafe manager; R04 starts the 5 s from RC signal loss, so the RC link is part of the test. |
| `setup` Setup ≤ 8 min | F14, F11, wing, fus, box, psw | OA "Assemble UAV from box" allocates to F14 (pack into box: wing, fuselage, box) and F11 (power switch, R10 "power off in the box"). |
| `zero` Zero-intervention full mission | F3, F4, F6, F7, mis | R22 lists exactly these functions for "take-off to landing without human input"; the mission manager runs the whole chain. |

Questions for the product owner:

- Should a capability also count toward PA nodes (e.g. `fs` → `p_fc`, `p_rx`)? Proposed: no; PA progress comes from rail items and, from Milestone 5, inventory.
- `f8` without F1, and `land` without F1: fine, or link F1 to every flight capability?
