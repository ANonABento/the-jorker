import numpy as np
import pytest

from model.build_hand import load_model
from model.grasps import GRASPS, closed_pose, preshape
from model.ik import FingerIK

MODEL = load_model()
REQUIRED = {"large_diameter", "power_sphere", "tripod", "tip_pinch", "lateral_pinch", "hook"}


def test_library_has_10_feix_grasps_including_required():
    assert len(GRASPS) >= 10
    assert REQUIRED <= set(GRASPS)
    ids = [g.feix_id for g in GRASPS.values()]
    assert len(set(ids)) == len(ids) and all(1 <= i <= 33 for i in ids)


@pytest.mark.parametrize("name", sorted(GRASPS))
def test_closed_pose_is_within_joint_limits(name):
    q = closed_pose(MODEL, GRASPS[name])
    for j, v in {**q, **preshape(q)}.items():
        lo, hi = MODEL.joint(j).range
        assert lo - 1e-9 <= v <= hi + 1e-9, f"{name}: {j}={np.degrees(v):.1f} deg"


@pytest.mark.parametrize("name", sorted(n for n, g in GRASPS.items() if g.tips))
def test_fingertip_targets_reached_within_2mm(name):
    g = GRASPS[name]
    q = closed_pose(MODEL, g)
    origin = MODEL.body("hand").pos
    for digit, tip in g.tips.items():
        ik = FingerIK(MODEL, digit)
        names = [MODEL.joint(i).name for i in range(MODEL.njnt) if MODEL.joint(i).name.startswith(f"{digit}_")]
        reached = ik.tip(np.array([q[n] for n in names]))
        assert np.linalg.norm(reached - (origin + tip)) <= 0.002
