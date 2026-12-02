import numpy as np
import pytest

from model.build_hand import load_model
from model.ik import DIGITS, FingerIK

MODEL = load_model()


@pytest.fixture(params=DIGITS)
def ik(request):
    return FingerIK(MODEL, request.param, rng=1)


def test_reaches_50_random_reachable_targets_within_2mm(ik):
    rng = np.random.default_rng(7)
    for i in range(50):
        target = ik.tip(rng.uniform(ik.lo, ik.hi))
        res = ik.solve(target)
        assert res.reachable, f"{ik.digit} #{i}: err {res.error * 1000:.2f} mm"
        assert np.linalg.norm(ik.tip(res.qpos) - target) <= 0.002
        assert np.all(res.qpos >= ik.lo - 1e-9) and np.all(res.qpos <= ik.hi + 1e-9)


def test_flags_10_out_of_workspace_targets(ik):
    rng = np.random.default_rng(11)
    ik.tip(ik.lo)
    base = ik.d.xpos[MODEL.body(f"{ik.digit}_0").id].copy()
    length = max(np.linalg.norm(ik.tip(ik.random_q()) - base) for _ in range(200))
    for i in range(10):
        u = rng.normal(size=3)
        target = base + u / np.linalg.norm(u) * (length * 1.05 + 0.01 + 0.004 * i)
        res = ik.solve(target)
        assert not res.reachable, f"{ik.digit} #{i} flagged reachable"
        assert res.error > 0.005


def test_unknown_digit_raises():
    with pytest.raises(ValueError):
        FingerIK(MODEL, "pinky")
