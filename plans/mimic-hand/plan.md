# Plan: mimic-hand (human-first 5-finger end effector)
Repo: ANonABento/the-jorker

## Requirements
1. Repo top level is split into parallel R&D folders: `rnd/forge/` (all existing CAD-first work, moved as-is with history, still builds) and `rnd/mimic/` (this project). A root README lists both.
2. The reference hand is a 50th-percentile adult right hand: hand length 186 mm (wrist crease to middle fingertip), breadth 83 mm across the knuckles, palm length 112 mm. These are the midpoint of ANSUR II male and female medians (193/180, 88/78, 116/108 mm). The values live in one `rnd/mimic/spec/hand_anthro.yaml` with min and max for the 5th and 95th percentiles.
3. The MuJoCo human hand model (from the MyoHand skeleton, with tendons/muscles replaced by joint position actuators) is scaled to match Req 2 within ±2%. Joint limits follow published human ranges of motion.
4. Per-finger IK: given a fingertip target, each finger reaches it within 2 mm when the target is reachable and reports failure when it isn't.
5. Grasp library: at least 10 Feix taxonomy grasps as scripted poses plus approach/close/lift sequences.
6. Benchmarks produce `report.json` and a pass/fail table:
   - Kapandji score (0–10), where the human target is ≥ 9.
   - Taxonomy coverage: grasps that hold.
   - YCB pick-and-lift: lift ≥ 10 cm, hold for 3 s, success on ≥ 8 of 10 objects.
7. A rendered MP4 shows the human hand picking up the YCB objects, plus a still render of each grasp.
8. Baseline freeze: the human scores are saved to `baseline.json`. The gate test fails any later model that drops below its threshold: Kapandji −1, coverage −10%, YCB −1 object.

## Design
- **MuJoCo with position actuators first.** Scripted IK doesn't need muscles. Keeping the MyoHand bone geometry and joint axes preserves the anatomy, and position actuators keep control simple.
- **Midpoint size**, so the hand isn't biased toward either sex. A scale factor in the yaml lets you resize the hand later, including to your own hand.
- **The gate is a pytest test against `baseline.json`.** Every later hardware swap (bones → joints → tendons → motors) has to pass it. That's the enforcement mechanism.
- **Headless EGL rendering** so CI and the sandbox can produce videos.

## Tasks
See the task list in chat (6 tasks, in dependency order).

## Risks
- MyoHand license and asset terms: check them before vendoring. The fallback is MANO plus a hand-built MJCF.
- Contact tuning (friction, soft contacts) may make grasps look fake. Fix it with tuned `solref`/`solimp` and pad geoms.
- Scripted grasps on unfamiliar YCB shapes may fail. Each object gets a per-object approach pose.
- Moving files could break forge's relative paths. Task 1 has to verify that forge still renders.

## Handoff
### Task 1: split repo into R&D folders (done)
- Done: `git mv` of AGENTS.md, CHANGELOG.md, README.md, STATUS.md, cad/, docs/ into `rnd/forge/`. Empty `rnd/mimic/` with README. New root README listing both.
- Paths: no edits needed. cad/ and docs/ moved together, so every `include <../../lib/params.scad>` and every doc reference (`docs/...`, `cad/...`) still resolves relative to `rnd/forge/`.
- Renders (OpenSCAD 2021.01): 8 of 12 .scad render to STL. The 4 that don't (p10_prox_v4_7, p11_mid_v4_7, p12_tip_v4_3, p16_metacarpal_v4_7) `import()` STLs (p10_v46, p11_v46, p11_v47_swept, p12_v42, p16_v46, p10_v47) that were never committed. They fail the same way at the pre-move commit, so the move didn't cause it.
- Left: commit those input STLs (or regenerate them) so the v4.x files build. Their headers also ask for OpenSCAD 2025+ (Manifold).
- Surprise: the repo had no plan.md, so this file is now in the repo at `plans/mimic-hand/plan.md`.

### Task 2: human hand model scaled to spec (done)
- Done: `rnd/mimic/spec/hand_anthro.yaml` (186/83/112 mm p50 with p5/p95, `scale`, ROM table) and `rnd/mimic/model/build_hand.py`, which generates a MuJoCo right hand: capsule bones, 5 digits, 20 hinge joints with limits from the yaml ROM table, one position actuator per joint. pytest checks it loads, length/breadth/palm within ±2% (measured from sites in the compiled model), every limit inside the ROM table, and that `scale` resizes it.
- License: MyoHub/myo_sim is Apache-2.0 (checked), so vendoring is allowed. Not vendored yet: the generated parametric hand was enough for the size and ROM gates, and stripping MyoHand's muscles and refitting its meshes to 186/83/112 is its own job.
- Left: swap capsule bones for MyoHand bone meshes/joint axes if anatomy fidelity matters for grasps (keep the site names: `wrist_crease`, `<digit>_tip`, `<finger>_mcp`, `breadth_radial/ulnar`). Contact params (`solref`/`solimp`, pads) not tuned yet.
- Surprise: the repo has no test runner config, so `swe.sh check` finds no checks; run pytest from `rnd/mimic`.

### Task 3: per-finger IK (done)
- Done: `rnd/mimic/model/ik.py`, damped least-squares (lambda 1e-3) per digit on the task-2 model, joint limits by clamping, up to 8 seeds (mid-range first, then random). `reachable` = tip error <= 1 mm. `tests/test_ik.py`: per digit, 50 targets from random in-limit poses all reached within 2 mm; 10 targets beyond the digit's max reach all flagged unreachable.
- Left: position-only (no fingertip orientation). Out-of-workspace tests use targets beyond reach; targets inside the reach sphere but outside the joint-limited workspace are flagged the same way (no converging seed) but aren't tested separately. IK ignores collisions between fingers.
- Surprise: none; added a root `.gitignore` for `__pycache__`.

### Task 4: scripted grasp library and YCB scenes (done)
- Done: `rnd/mimic/model/grasps.py`, 12 Feix grasps (large/small diameter, medium wrap, power/precision/4-finger sphere, tripod, tip/palmar/lateral pinch, hook, parallel extension) as joint poses; tripod and the pinches add fingertip targets solved with the task-3 IK. `model/ycb.py`: 10 YCB objects as primitives with YCB size/mass and per-object friction/solref/solimp. `model/scene.py` mounts the hand on x/y/z slides (gravity-compensated) over a floor. `model/pick.py`: preshape, descend, close, lift 12 cm, hold 3 s, with a tuned per-object approach offset. `tests/test_ycb_pick.py`: 10/10 objects lift >= 10 cm with <= 5 mm slip in the hold.
- Left: grasps are palm-down only. Offsets came from a random search, and several picks (tuna can, apple, orange, foam brick, banana) fail when the offset moves 3 mm, so treat them as tuned, not robust. Objects are primitives, not the scanned YCB meshes. Sizes and masses are from memory of the YCB table and were not re-checked.
- Surprise: the task-2 thumb barely opposes the fingers. Thumb and index tips share only a small region around (-41, 72, -34) mm in the hand frame, so pinch targets sit there. Most holds are fingers pressing the object into the palm, not true thumb opposition. A better thumb CMC axis would help task 5's coverage numbers.

### Task 5 handoff: benchmark suite and demo renders
- Done: `rnd/mimic/bench/` (kapandji, coverage, render, run). `python -m bench.run` exits 0:
  Kapandji 10/10 (1 mm), 12 valid grasps covering power/intermediate/precision, YCB 10/10 held,
  `bench/out/ycb_picks.mp4` (162 frames per object) and 12 grasp PNGs, `report.json` + `report.md`.
- Surprise: the task-2 thumb could not oppose at all (Kapandji 0/10, misses 30-130 mm): no
  metacarpal (61 mm long) and flexing in the palm plane. Fixed in `hand_anthro.yaml`: thumb
  1.45x middle finger incl. metacarpal, split 0.46/0.31/0.23, CMC at x 0.45 / y 0.20, CMC frame
  euler (75, -77, 71). That broke every task-4 pick, so: pinch targets moved, pre-shape now
  opens the thumb with the fingers, `Pick` takes a per-object thumb pose (searched in sim), and
  `FingerIK` drops joints pinned at a limit from the step (the longer thumb stalled 1.3 mm off
  one random target with a joint at its limit).
- Left: Kapandji ignores finger-finger collisions; the per-object thumb poses are tuned to this
  model and will need re-searching when the hand changes. Renders need EGL (`apt install libegl1`).

### Task 6 handoff: Freeze human baseline and gate
- Done: `rnd/mimic/baseline.json` (task-5 report: Kapandji 10, 12 valid grasps, YCB 10/10); `bench/gate.py` scores any hand
  spec YAML and lists regressions; `tests/test_gate.py` (`pytest tests/test_gate.py --model <spec.yaml>`); CI workflow
  `.github/workflows/mimic-gate.yml` runs the gate on the human spec. `run_pick` gained a `spec=` argument.
- Limits: Kapandji drop > 1, valid grasps drop > 10% of 12 (2 or more lost), YCB held drop > 1.
- Thumb opposition locked (`thumb_cmc_abd` range [0, 0.01] deg) fails the gate; the test builds that copy itself.
- Left: nothing for task 6. "Model path" means a spec YAML, because the YCB scene is built from the spec, not from MJCF.

### Task 7: review fixes round 1 (2026-12-01)
- Done: README section on the MyoHand license (Apache-2.0, checked; not used and why), MANO not used, and what the hand-built model is based on; build_hand.py docstring points to it.
- Left: nothing. Surprise: MyoHand's license would have allowed vendoring; the hand-built choice was technical.
