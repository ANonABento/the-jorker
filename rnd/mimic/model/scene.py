"""MuJoCo scene: the reference hand on a 3-axis slide mount above a floor, plus one YCB object.

The hand body from build_hand is wrapped in a `mount` body with x/y/z slide joints and stiff
position actuators, so scripts can move the wrist. Hand bodies get gravity compensation, so the
mount holds its pose; the object does feel gravity.
"""
import mujoco
import numpy as np

from model.build_hand import build_mjcf, load_spec

HAND_OPEN = '<worldbody><body name="hand" pos="0 0 0.3">'
MOUNT_KP = 4000.0  # N/m
HAND_CONTACT = dict(friction="1.5 0.02 0.002", condim="4", solref="0.004 1", solimp="0.95 0.99 0.001")
TIMESTEP = 0.002


def build_scene_xml(obj, hand_pos, hand_euler, spec=None):
    """obj: a ycb.YCBObject. hand_pos (m) and hand_euler (deg) place the hand frame in the world."""
    xml = build_mjcf(spec or load_spec())
    if xml.count(HAND_OPEN) != 1 or xml.count("<actuator>") != 1:
        raise RuntimeError("build_hand output changed; scene anchors not found")
    p = " ".join(f"{v:.5f}" for v in hand_pos)
    e = " ".join(f"{v:.3f}" for v in hand_euler)
    world = (
        "<worldbody>"
        '<light pos="0 0 1.5" dir="0 0 -1"/>'
        '<geom name="floor" type="plane" size="1 1 0.01" rgba="0.3 0.3 0.35 1" friction="1 0.005 0.0001"/>'
        f'<body name="object" pos="0 0 {obj.rest_z:.5f}"><freejoint name="object_free"/>'
        f'<geom name="object" {obj.geom_xml()} rgba="0.9 0.4 0.2 1"/></body>'
        f'<body name="mount" pos="{p}">'
        '<joint name="mount_x" type="slide" axis="1 0 0" range="-0.5 0.5" damping="200"/>'
        '<joint name="mount_y" type="slide" axis="0 1 0" range="-0.5 0.5" damping="200"/>'
        '<joint name="mount_z" type="slide" axis="0 0 1" range="-0.5 0.5" damping="200"/>'
        f'<body name="hand" pos="0 0 0" euler="{e}">'
    )
    xml = xml.replace(HAND_OPEN, world).replace("</body></worldbody>", "</body></body></worldbody>")
    mount = "".join(f'<position name="act_mount_{a}" joint="mount_{a}" kp="{MOUNT_KP}" inheritrange="1"/>'
                    for a in "xyz")
    xml = xml.replace("<actuator>", "<actuator>" + mount)
    return xml.replace('<compiler angle="degree" autolimits="true"/>',
                       f'<compiler angle="degree" autolimits="true"/><option timestep="{TIMESTEP}" cone="elliptic" impratio="10"/>')


def load_scene(obj, hand_pos, hand_euler, spec=None):
    m = mujoco.MjModel.from_xml_string(build_scene_xml(obj, hand_pos, hand_euler, spec))
    obj_body = m.body("object").id
    for b in range(m.nbody):
        if b != obj_body:
            m.body_gravcomp[b] = 1.0
    hand_geoms = [g for g in range(m.ngeom) if m.geom_bodyid[g] not in (0, obj_body)]
    fr = np.array([float(v) for v in HAND_CONTACT["friction"].split()])
    for g in hand_geoms:
        m.geom_friction[g] = fr
        m.geom_condim[g] = int(HAND_CONTACT["condim"])
        m.geom_solref[g] = [float(v) for v in HAND_CONTACT["solref"].split()]
        m.geom_solimp[g][:3] = [float(v) for v in HAND_CONTACT["solimp"].split()]
    return m
