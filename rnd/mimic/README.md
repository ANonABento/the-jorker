# mimic: human-first hand

Starts from a simulated 50th-percentile human hand (MuJoCo), benchmarks it
(Kapandji, grasp taxonomy, YCB pick-and-lift) and freezes that as the baseline
every later hardware version must pass.

Empty for now. The plan is in [`plans/mimic-hand/plan.md`](../../plans/mimic-hand/plan.md).

## Hand model (task 2)
- `spec/hand_anthro.yaml`: size targets (p5/p50/p95), `scale`, layout fractions, human ROM table.
- `model/build_hand.py`: builds the MJCF right hand (5 digits, 20 hinge joints, a position actuator each) from the yaml.
- Test: `pip install -r requirements.txt && python -m pytest` (from `rnd/mimic`).
