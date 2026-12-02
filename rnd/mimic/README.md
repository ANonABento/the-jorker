# mimic: human-first hand

Starts from a simulated 50th-percentile human hand (MuJoCo), benchmarks it
(Kapandji, grasp taxonomy, YCB pick-and-lift) and freezes that as the baseline
every later hardware version must pass.

Empty for now. The plan is in [`plans/mimic-hand/plan.md`](../../plans/mimic-hand/plan.md).

## Hand model (task 2)
- `spec/hand_anthro.yaml`: size targets (p5/p50/p95), `scale`, layout fractions, human ROM table.
- `model/build_hand.py`: builds the MJCF right hand (5 digits, 20 hinge joints, a position actuator each) from the yaml.
- Test: `pip install -r requirements.txt && python -m pytest` (from `rnd/mimic`).

## Per-finger IK (task 3)
- `model/ik.py`: `FingerIK(model, digit).solve(target)` runs damped least-squares on that digit's 4 joints
  (clamped to their limits, random restarts) and returns `IKResult(qpos, error, reachable)`;
  `reachable` means the tip got within `tol` (1 mm).
- Test: `tests/test_ik.py` (50 reachable targets per digit within 2 mm, 10 out-of-workspace targets flagged).

## Benchmark suite (task 5)
- `python -m bench.run` (from `rnd/mimic`; headless, needs EGL, e.g. `apt install libegl1`) runs
  Kapandji (`bench/kapandji.py`, thumb tip on the 10 standard targets, 1 mm), taxonomy coverage
  (`bench/coverage.py`) and the 10 YCB picks, and writes `bench/out/`: `report.json`, `report.md`
  (pass/fail table), `ycb_picks.mp4` and one `grasp_*.png` per grasp. Exit 0 = all pass.
  `--no-render` skips the video and PNGs.
- Test: `tests/test_bench.py`.

## Model source and licenses
- MyoHand (MyoHub/myo_sim, used by MyoSuite) was checked: its repo is Apache License 2.0
  (https://github.com/MyoHub/myo_sim/blob/main/LICENSE), so vendoring it would have been allowed
  with the license copy, change notices and attribution.
- Not used anyway: MyoHand is driven by muscles/tendons and ships mesh bones; plan Req 3 would strip those
  for position actuators, and re-scaling its meshes to the yaml targets (and to `scale`) is harder than
  generating the hand. A generated capsule hand keeps every size in `spec/hand_anthro.yaml`.
- MANO was not used either (its license is non-commercial research only). No MANO or MyoHand data,
  meshes or parameters are in this repo.
- `model/build_hand.py` builds the hand from scratch: sizes from ANSUR II hand dimensions (midpoint of
  male/female medians, see the yaml), joint limits from AAOS joint-motion norms and Hume et al. 1990,
  and our own layout fractions for MCP heights, finger lengths and phalanx splits.
