"""Scripted grasp library: Feix et al. (2016) GRASP taxonomy grasps for the reference hand.

Each grasp is a closed joint pose (degrees) plus optional fingertip targets (metres, hand frame:
wrist crease at the origin, fingers +y, palm normal +z, flexion curls toward -z). Digits with a
target get their joints from per-finger IK; all other joints come from `pose`. The pre-shape is
the closed pose scaled by `PRESHAPE`, thumb included, so it opens with the fingers.
"""
from dataclasses import dataclass, field

import mujoco
import numpy as np

from model.build_hand import FINGERS
from model.ik import FingerIK

PRESHAPE = 0.25


def fingers(mcp, pip, dip, abd=(0, 0, 0, 0), which=FINGERS):
    q = {}
    for f, a in zip(FINGERS, abd):
        if f in which:
            q.update({f"{f}_mcp_flex": mcp, f"{f}_pip_flex": pip, f"{f}_dip_flex": dip, f"{f}_mcp_abd": a})
    return q


def thumb(cmc_flex, cmc_abd, mcp, ip):
    return {"thumb_cmc_flex": cmc_flex, "thumb_cmc_abd": cmc_abd, "thumb_mcp_flex": mcp, "thumb_ip_flex": ip}


@dataclass(frozen=True)
class Grasp:
    feix_id: int
    name: str
    kind: str  # Feix opposition: power, intermediate or precision
    pose: dict
    tips: dict = field(default_factory=dict)  # digit -> (x, y, z) fingertip target, hand frame, m


PINCH = (-0.0263, 0.1006, -0.0492)  # a point both thumb and index tips can reach

GRASPS = {g.name: g for g in (
    Grasp(1, "large_diameter", "power", {**fingers(60, 50, 30), **thumb(0, 50, 20, 20)}),
    Grasp(2, "small_diameter", "power", {**fingers(85, 100, 60), **thumb(0, 60, 40, 50)}),
    Grasp(3, "medium_wrap", "power", {**fingers(70, 80, 45), **thumb(0, 55, 30, 35)}),
    Grasp(11, "power_sphere", "power", {**fingers(55, 70, 45, (-12, -4, 4, 12)), **thumb(10, 55, 30, 40)}),
    Grasp(13, "precision_sphere", "precision", {**fingers(40, 50, 40, (-12, -4, 4, 12)), **thumb(10, 50, 20, 30)}),
    Grasp(14, "tripod", "precision", {**fingers(80, 100, 70, which=("ring", "little")), **thumb(0, 50, 20, 20)},
          tips={"thumb": PINCH, "index": PINCH, "middle": (-0.010, 0.100, -0.052)}),
    Grasp(24, "tip_pinch", "precision", {**fingers(80, 100, 70, which=FINGERS[1:]), **thumb(0, 50, 20, 20)},
          tips={"thumb": PINCH, "index": PINCH}),
    Grasp(9, "palmar_pinch", "precision", {**fingers(80, 100, 70, which=FINGERS[1:]), **thumb(0, 50, 20, 20)},
          tips={"thumb": PINCH, "index": (-0.022, 0.104, -0.050)}),
    Grasp(16, "lateral_pinch", "intermediate", {**fingers(80, 100, 60), **thumb(0, 20, 20, 10)},
          tips={"thumb": (-0.0508, 0.1183, -0.0332)}),
    Grasp(18, "hook", "power", {**fingers(0, 90, 60), **thumb(0, 0, 0, 0)}),
    Grasp(22, "parallel_extension", "precision", {**fingers(70, 0, 0), **thumb(0, 60, 10, 10)}),
    Grasp(26, "sphere_4_finger", "power", {**fingers(65, 80, 50, (-10, -3, 3, 10)), **thumb(10, 58, 35, 45)}),
)}


def closed_pose(model, grasp):
    """Joint targets (rad) for the closed grasp; fingertip targets are solved with FingerIK."""
    q = {j: np.radians(v) for j, v in grasp.pose.items()}
    if grasp.tips:
        d = mujoco.MjData(model)
        mujoco.mj_kinematics(model, d)
        hb = model.body("hand").id
        origin, rot = d.xpos[hb].copy(), d.xmat[hb].reshape(3, 3).copy()
    for digit, tip in grasp.tips.items():
        ik = FingerIK(model, digit, rng=0, seeds=30)
        res = ik.solve(origin + rot @ np.asarray(tip))
        if not res.reachable:
            raise ValueError(f"{grasp.name}: {digit} tip target {tip} unreachable ({res.error * 1000:.1f} mm)")
        for adr, v in zip(ik.qadr, res.qpos):
            q[mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_JOINT, int(np.where(model.jnt_qposadr == adr)[0][0]))] = v
    return q


def preshape(q):
    return {j: v * PRESHAPE for j, v in q.items()}
