"""Damped least-squares fingertip IK, one digit at a time.

Only the digit's own joints move; the rest of the hand stays where it is.
Joint limits are enforced by clamping every step. A target counts as reachable
when some seed converges to within `tol` of it.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from model.build_hand import FINGERS

DIGITS = FINGERS + ("thumb",)


@dataclass
class IKResult:
    qpos: np.ndarray  # joint angles (rad) for the digit's joints, in model order
    error: float  # final fingertip distance to target, metres
    reachable: bool


class FingerIK:
    def __init__(self, model, digit, damping=1e-3, tol=1e-3, iters=200, seeds=8, rng=0):
        if digit not in DIGITS:
            raise ValueError(f"unknown digit {digit!r}, expected one of {DIGITS}")
        self.m, self.d = model, mujoco.MjData(model)
        self.digit, self.lam2, self.tol, self.iters, self.seeds = digit, damping**2, tol, iters, seeds
        self.rng = np.random.default_rng(rng)
        self.site = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, f"{digit}_tip")
        if self.site < 0:
            raise ValueError(f"model has no site {digit}_tip")
        jids = [j for j in range(model.njnt)
                if mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_JOINT, j).startswith(f"{digit}_")]
        self.qadr = model.jnt_qposadr[jids]
        self.dadr = model.jnt_dofadr[jids]
        self.lo, self.hi = model.jnt_range[jids].T

    def tip(self, q):
        self.d.qpos[self.qadr] = q
        mujoco.mj_kinematics(self.m, self.d)
        return self.d.site_xpos[self.site].copy()

    def random_q(self):
        return self.rng.uniform(self.lo, self.hi)

    def _descend(self, target, q):
        jacp = np.zeros((3, self.m.nv))
        for _ in range(self.iters):
            e = target - self.tip(q)
            if np.linalg.norm(e) < self.tol * 0.1:
                break
            mujoco.mj_comPos(self.m, self.d)
            mujoco.mj_jacSite(self.m, self.d, jacp, None, self.site)
            J = jacp[:, self.dadr]
            dq = J.T @ np.linalg.solve(J @ J.T + self.lam2 * np.eye(3), e)
            stuck = ((q <= self.lo) & (dq < 0)) | ((q >= self.hi) & (dq > 0))
            if stuck.any():  # drop joints pinned at a limit so the rest can still move
                J = J * ~stuck
                dq = J.T @ np.linalg.solve(J @ J.T + self.lam2 * np.eye(3), e)
            q = np.clip(q + dq, self.lo, self.hi)
        return q, float(np.linalg.norm(target - self.tip(q)))

    def solve(self, target, q0=None):
        target = np.asarray(target, dtype=float)
        start = (self.lo + self.hi) / 2 if q0 is None else np.asarray(q0, dtype=float)
        best = self._descend(target, start)
        for _ in range(self.seeds - 1):
            if best[1] <= self.tol:
                break
            cand = self._descend(target, self.random_q())
            if cand[1] < best[1]:
                best = cand
        return IKResult(best[0], best[1], best[1] <= self.tol)
