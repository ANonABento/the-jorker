"""Approach / close / lift / hold sequence for one YCB object, palm down from above.

Phases: pre-shape above the object, descend `DESCEND`, close to the grasp pose, lift `LIFT`,
then hold for `HOLD` seconds. Slip is how far the object moves in the hand frame during the hold.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from model.grasps import GRASPS, closed_pose, preshape, thumb
from model.scene import TIMESTEP, load_scene
from model.ycb import YCB

DESCEND = 0.04  # m
LIFT = 0.12  # m, mount travel; the object must rise >= LIFT_MIN
LIFT_MIN = 0.10
HOLD = 3.0  # s
SLIP_MAX = 0.005  # m


@dataclass(frozen=True)
class Pick:
    grasp: str
    offset: tuple  # hand origin relative to object top centre before the descent, m
    thumb: tuple = None  # (cmc_flex, cmc_abd, mcp, ip) deg, overrides the grasp's thumb


@dataclass
class PickResult:
    obj: str
    grasp: str
    lift: float  # m the object rose
    slip: float  # m the object moved in the hand frame during the hold

    @property
    def success(self):
        return self.lift >= LIFT_MIN and self.slip <= SLIP_MAX


# Per-object approach and thumb pose, tuned by searching offsets and thumb angles in simulation.
PICKS = {
    "tomato_soup_can": Pick("sphere_4_finger", (-0.002, -0.108, 0.010), (44, 9, -7, 66)),
    "tuna_fish_can": Pick("sphere_4_finger", (-0.009, -0.079, 0.008), (44, 9, -7, 66)),
    "potted_meat_can": Pick("sphere_4_finger", (-0.002, -0.093, 0.007), (-19, 42, 6, 40)),
    "banana": Pick("small_diameter", (0.006, -0.093, 0.005), (-18, 40, -3, 72)),
    "apple": Pick("precision_sphere", (-0.006, -0.085, 0.010), (38, 8, 40, 15)),
    "lemon": Pick("power_sphere", (0.008, -0.093, 0.006), (27, 41, 40, 26)),
    "orange": Pick("precision_sphere", (0.009, -0.105, 0.005), (38, 8, 40, 15)),
    "tennis_ball": Pick("power_sphere", (0.001, -0.101, 0.017), (43, 15, 51, 48)),
    "foam_brick": Pick("power_sphere", (0.015, -0.082, 0.004), (20, 11, -1, 59)),
    "rubiks_cube": Pick("sphere_4_finger", (0.011, -0.092, 0.009), (44, 9, -7, 66)),
}


def _top(obj):
    return 2 * obj.rest_z


def run_pick(name, pick=None, settle=0.2, close_time=0.8, lift_time=1.0, on_step=None, spec=None):
    """on_step(model, data), if given, is called after every physics step (e.g. to record frames).
    spec: hand spec dict to build the hand from (default: the human spec)."""
    obj, pick = YCB[name], pick or PICKS[name]
    start = np.array([pick.offset[0], pick.offset[1], _top(obj) + pick.offset[2] + DESCEND])
    m = load_scene(obj, start, (0, 0, 0), spec)
    d = mujoco.MjData(m)
    ob, hb = m.body("object").id, m.body("hand").id

    def set_targets(q):
        for j, v in q.items():
            d.ctrl[m.actuator(f"act_{j}").id] = v

    def mount(z):
        d.ctrl[m.actuator("act_mount_z").id] = z

    def run(t):
        for _ in range(int(round(t / TIMESTEP))):
            mujoco.mj_step(m, d)
            if on_step:
                on_step(m, d)

    def in_hand():
        return d.xmat[hb].reshape(3, 3).T @ (d.xpos[ob] - d.xpos[hb])

    closed = closed_pose(m, GRASPS[pick.grasp])
    if pick.thumb:
        closed.update({j: np.radians(v) for j, v in thumb(*pick.thumb).items()})
    set_targets(preshape(closed))
    run(settle)
    mount(-DESCEND)
    run(0.5)
    set_targets(closed)
    run(close_time)
    z0 = d.xpos[ob][2]
    mount(LIFT - DESCEND)
    run(lift_time)
    r0 = in_hand()
    run(HOLD)
    return PickResult(name, pick.grasp, float(d.xpos[ob][2] - z0), float(np.linalg.norm(in_hand() - r0)))
