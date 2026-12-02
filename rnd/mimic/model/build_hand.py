"""Build the reference right-hand MJCF from spec/hand_anthro.yaml.

Hand-built (no MyoHand or MANO data; see README 'Model source and licenses').
Capsule bones, hinge joints with human ROM limits, one position actuator per joint.
Frame: wrist crease at the origin, fingers along +y, palm normal +z, thumb on -x.
Run `python -m model.build_hand` from rnd/mimic to write model/right_hand.xml.
"""
from pathlib import Path

import yaml

SPEC = Path(__file__).resolve().parents[1] / "spec" / "hand_anthro.yaml"
FINGERS = ("index", "middle", "ring", "little")
KP = 2.0  # actuator stiffness, N*m/rad


def load_spec(path=SPEC):
    with open(path) as f:
        return yaml.safe_load(f)


def targets_mm(spec):
    return {k: v["p50"] * spec["scale"] for k, v in spec["dimensions"].items()}


def _joint(name, axis, rom):
    return (f'<joint name="{name}" type="hinge" axis="{axis}" '
            f'range="{rom[0]} {rom[1]}"/>')


def _chain(prefix, lengths, r, joints):
    """Nested bodies for one digit; joints[i] is a list of (suffix, axis, rom) at segment i."""
    xml, close = [], []
    for i, seg in enumerate(lengths):
        pos = "0 0 0" if i == 0 else f"0 {lengths[i - 1]:.5f} 0"
        xml.append(f'<body name="{prefix}_{i}" pos="{pos}">')
        xml += [_joint(f"{prefix}_{s}", a, rom) for s, a, rom in joints[i]]
        tip = seg - r if i == len(lengths) - 1 else seg
        xml.append(f'<geom type="capsule" size="{r * (1 - 0.08 * i):.5f}" fromto="0 0 0 0 {tip:.5f} 0"/>')
        close.append("</body>")
    xml.append(f'<site name="{prefix}_tip" pos="0 {lengths[-1]:.5f} 0" size="0.002"/>')
    return xml + close


def build_mjcf(spec):
    t = {k: v / 1000.0 for k, v in targets_mm(spec).items()}
    lay, rom = spec["layout"], spec["rom_deg"]
    hb, pl = t["hand_breadth"], t["palm_length"]
    r = lay["finger_radius"] * hb
    finger_len = t["hand_length"] - pl
    split = lay["phalanx_split"]
    xs = [-hb / 2 + r + i * (hb - 2 * r) / 3 for i in range(4)]
    body = [f'<geom name="palm" type="box" size="{hb / 2 - r:.5f} {pl / 2:.5f} {r * 0.9:.5f}" pos="0 {pl / 2:.5f} 0"/>',
            '<site name="wrist_crease" pos="0 0 0" size="0.002"/>']
    actuated = []
    for x, f in zip(xs, FINGERS):
        y = lay["mcp_height"][f] * pl
        L = finger_len * lay["finger_length"][f]
        body.append(f'<site name="{f}_mcp" pos="{x:.5f} {y:.5f} 0" size="0.002"/>')
        body.append(f'<body name="{f}_base" pos="{x:.5f} {y:.5f} 0">')
        js = [[("mcp_flex", "-1 0 0", rom["mcp_flex"]), ("mcp_abd", "0 0 1", rom["mcp_abd"])],
              [("pip_flex", "-1 0 0", rom["pip_flex"])],
              [("dip_flex", "-1 0 0", rom["dip_flex"])]]
        body += _chain(f, [L * s for s in split], r, js)
        body.append("</body>")
        actuated += [f"{f}_{s}" for seg in js for s, _, _ in seg]
    # breadth is measured between the outer surfaces of the index and little MCPs
    body.append(f'<site name="breadth_radial" pos="{xs[0] - r:.5f} {lay["mcp_height"]["index"] * pl:.5f} 0" size="0.002"/>')
    body.append(f'<site name="breadth_ulnar" pos="{xs[3] + r:.5f} {lay["mcp_height"]["little"] * pl:.5f} 0" size="0.002"/>')
    tc = lay["thumb_cmc"]
    Lt = finger_len * lay["finger_length"]["thumb"]
    te = " ".join(str(a) for a in lay["thumb_euler"])
    body.append(f'<body name="thumb_base" pos="{-tc["x"] * hb:.5f} {tc["y"] * pl:.5f} 0" euler="{te}">')
    tj = [[("cmc_flex", "0 0 1", rom["thumb_cmc_flex"]), ("cmc_abd", "-1 0 0", rom["thumb_cmc_abd"])],
          [("mcp_flex", "0 0 1", rom["thumb_mcp_flex"])],
          [("ip_flex", "0 0 1", rom["thumb_ip_flex"])]]
    body += _chain("thumb", [Lt * s for s in lay["thumb_split"]], r * 1.1, tj)
    body.append("</body>")
    actuated += [f"thumb_{s}" for seg in tj for s, _, _ in seg]
    acts = [f'<position name="act_{j}" joint="{j}" kp="{KP}" inheritrange="1"/>' for j in actuated]
    return "\n".join([
        '<mujoco model="mimic_right_hand">',
        '<compiler angle="degree" autolimits="true"/>',
        '<default><geom rgba="0.85 0.7 0.6 1" density="1100"/><joint damping="0.05" armature="0.001"/></default>',
        '<worldbody><body name="hand" pos="0 0 0.3">', *body, "</body></worldbody>",
        "<actuator>", *acts, "</actuator>", "</mujoco>"])


def load_model(spec=None):
    import mujoco
    return mujoco.MjModel.from_xml_string(build_mjcf(spec or load_spec()))


if __name__ == "__main__":
    out = Path(__file__).with_name("right_hand.xml")
    out.write_text(build_mjcf(load_spec()) + "\n")
    print(out)
