"""Kapandji opposition test: the thumb tip must touch 10 standard targets (Kapandji 1986).

Score 1..10 counts targets reached. A target is a point on a finger bone axis (or on the palm
surface); touching means the thumb tip sphere sits on its surface, i.e. the tip is
`r_thumb + r_target` from the point, within `TOL`. The target finger may flex (a person does
the same); finger-finger collisions are not checked.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from model.build_hand import load_model
from model.ik import FingerIK

TOL = 0.001  # m
FLEX = np.linspace(0, 1, 6)  # target-finger flexion, fraction of each joint's max


@dataclass(frozen=True)
class Target:
    n: int
    name: str
    body: str  # bone the point is on ("hand" = palm)
    at: float  # position along the bone axis, 0 = proximal joint, 1 = distal end
    radial: bool = False  # touch the radial side (pulp of thumb on the side of the index)


TARGETS = (
    Target(1, "index proximal phalanx, radial side", "index_0", 0.5, True),
    Target(2, "index middle phalanx, radial side", "index_1", 0.5, True),
    Target(3, "index tip", "index_2", 1.0),
    Target(4, "middle tip", "middle_2", 1.0),
    Target(5, "ring tip", "ring_2", 1.0),
    Target(6, "little tip", "little_2", 1.0),
    Target(7, "little DIP crease", "little_2", 0.0),
    Target(8, "little PIP crease", "little_1", 0.0),
    Target(9, "little MCP crease", "little_0", 0.0),
    Target(10, "distal palmar crease", "hand", 0.85),
)


@dataclass
class TargetResult:
    n: int
    name: str
    error: float  # m, |distance - contact distance|
    flex: float

    @property
    def reached(self):
        return self.error <= TOL


def _geom(m, body):
    return next(g for g in range(m.ngeom) if m.geom_bodyid[g] == m.body(body).id)


def _point(m, d, t):
    """Target point (world) and the radius of the surface around it."""
    g = _geom(m, t.body)
    b = m.body(t.body).id
    rot = d.xmat[b].reshape(3, 3)
    if t.body == "hand":  # palm box: little-finger side of the palmar face
        hx, hy, hz = m.geom_size[g]
        local = m.geom_pos[g] + np.array([0.6 * hx, (2 * t.at - 1) * hy, -hz])
        return d.xpos[b] + rot @ local, 0.0
    r, half = m.geom_size[g][:2]
    return d.xpos[b] + rot @ np.array([0, 2 * half * t.at, 0]), r


def _flex(m, d, finger, s):
    for j in ("mcp_flex", "pip_flex", "dip_flex"):
        jid = m.joint(f"{finger}_{j}").id
        d.qpos[m.jnt_qposadr[jid]] = s * m.jnt_range[jid][1]
    mujoco.mj_kinematics(m, d)


def reach(m, t, ik):
    d = mujoco.MjData(m)
    r_thumb = m.geom_size[_geom(m, "thumb_2")][0]
    finger = t.body.split("_")[0]
    best = TargetResult(t.n, t.name, np.inf, 0.0)
    for s in FLEX if finger != "hand" else (0.0,):
        if finger != "hand":
            _flex(m, d, finger, s)
        else:
            mujoco.mj_kinematics(m, d)
        hand_rot = d.xmat[m.body("hand").id].reshape(3, 3)
        p, r = _point(m, d, t)
        dist = r + r_thumb
        u = -hand_rot[:, 0] if t.radial else -hand_rot[:, 2]  # radial = -x, palmar = -z
        q = None
        for _ in range(3):
            res = ik.solve(p + dist * u, q)
            tip = ik.tip(res.qpos)
            q = res.qpos
            if not t.radial:
                u = (tip - p) / max(np.linalg.norm(tip - p), 1e-9)
        err = abs(np.linalg.norm(tip - p) - dist)
        if err < best.error:
            best = TargetResult(t.n, t.name, float(err), float(s))
        if best.reached:
            break
    return best


def run(model=None):
    m = model or load_model()
    ik = FingerIK(m, "thumb", rng=0, seeds=16)
    return [reach(m, t, ik) for t in TARGETS]


def score(results):
    return sum(r.reached for r in results)
