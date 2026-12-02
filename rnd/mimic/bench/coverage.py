"""Grasp-taxonomy coverage: how much of the Feix et al. (2016) GRASP taxonomy the library reaches.

A grasp counts when its closed pose solves (fingertip targets within 2 mm by IK) and every
joint stays inside the human ROM. Pass: at least `MIN_GRASPS` valid grasps covering all three
opposition kinds, including the grasps the plan requires.
"""
import mujoco
import numpy as np

from model.build_hand import load_model
from model.grasps import GRASPS, closed_pose

FEIX_TOTAL = 33
MIN_GRASPS = 10
KINDS = {"power", "intermediate", "precision"}
REQUIRED = {"large_diameter", "power_sphere", "tripod", "tip_pinch", "lateral_pinch", "hook"}
TIP_TOL = 0.002  # m


def check(m, g):
    """None when the grasp is valid, else the reason it is not."""
    try:
        q = closed_pose(m, g)
    except ValueError as e:
        return str(e)
    for j, v in q.items():
        lo, hi = m.joint(j).range
        if not lo - 1e-9 <= v <= hi + 1e-9:
            return f"{j} out of range"
    d = mujoco.MjData(m)
    for j, v in q.items():
        d.qpos[m.jnt_qposadr[m.joint(j).id]] = v
    mujoco.mj_kinematics(m, d)
    hb = m.body("hand").id
    for digit, tip in g.tips.items():
        want = d.xpos[hb] + d.xmat[hb].reshape(3, 3) @ np.asarray(tip)
        if np.linalg.norm(d.site_xpos[m.site(f"{digit}_tip").id] - want) > TIP_TOL:
            return f"{digit} tip off target"
    return None


def run(model=None):
    m = model or load_model()
    rows = [{"name": n, "feix_id": g.feix_id, "kind": g.kind, "problem": check(m, g)} for n, g in GRASPS.items()]
    valid = [r for r in rows if r["problem"] is None]
    names = {r["name"] for r in valid}
    return {
        "grasps": rows,
        "valid": len(valid),
        "feix_fraction": len({r["feix_id"] for r in valid}) / FEIX_TOTAL,
        "kinds": sorted({r["kind"] for r in valid}),
        "missing_required": sorted(REQUIRED - names),
        "passed": len(valid) >= MIN_GRASPS and KINDS <= {r["kind"] for r in valid} and REQUIRED <= names,
    }
