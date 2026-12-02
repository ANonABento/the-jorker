import math

import mujoco
import numpy as np
import pytest

from model.build_hand import load_model, load_spec, targets_mm

SPEC = load_spec()


def forward(spec):
    m = load_model(spec)
    d = mujoco.MjData(m)
    mujoco.mj_forward(m, d)
    return m, d


@pytest.fixture(scope="module")
def sim():
    return forward(SPEC)


def site(sim, name):
    m, d = sim
    return d.site_xpos[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_SITE, name)]


def test_model_loads_with_five_digits_and_an_actuator_per_joint(sim):
    m, _ = sim
    sites = [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_SITE, i) for i in range(m.nsite)]
    assert sum(s.endswith("_tip") for s in sites) == 5
    assert m.nu == m.njnt == 20
    assert all(m.actuator_trntype[i] == mujoco.mjtTrn.mjTRN_JOINT for i in range(m.nu))


@pytest.mark.parametrize("dim,a,b", [
    ("hand_length", "wrist_crease", "middle_tip"),
    ("hand_breadth", "breadth_radial", "breadth_ulnar"),
    ("palm_length", "wrist_crease", "middle_mcp"),
])
def test_dimensions_within_2pct(sim, dim, a, b):
    measured = np.linalg.norm(site(sim, b) - site(sim, a)) * 1000
    target = targets_mm(SPEC)[dim]
    assert abs(measured - target) <= 0.02 * target, f"{dim}: {measured:.1f} mm vs {target} mm"


def test_targets_inside_percentile_bounds():
    for k, v in SPEC["dimensions"].items():
        assert v["p5"] < v["p50"] < v["p95"], k


def test_joint_limits_inside_human_rom(sim):
    m, _ = sim
    rom = SPEC["rom_deg"]
    for j in range(m.njnt):
        name = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_JOINT, j)
        key = name if name.startswith("thumb_") else name.split("_", 1)[1]
        lo, hi = np.degrees(m.jnt_range[j])
        assert m.jnt_limited[j], name
        assert rom[key][0] - 1e-6 <= lo < hi <= rom[key][1] + 1e-6, f"{name}: [{lo:.1f}, {hi:.1f}] vs {rom[key]}"


def test_scale_resizes_hand():
    s = forward(dict(SPEC, scale=1.1))
    length = np.linalg.norm(site(s, "middle_tip") - site(s, "wrist_crease")) * 1000
    assert math.isclose(length, 186 * 1.1, rel_tol=0.02)
