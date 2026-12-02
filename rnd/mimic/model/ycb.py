"""Ten YCB objects as primitive shapes with their published size and mass, plus contact parameters.

Sizes (m) and masses (kg) follow the YCB object set table (Calli et al. 2015), rounded to the mm.
Shapes are primitives, not the scanned meshes: a box, cylinder, sphere, ellipsoid or capsule
with the object's outer size. Contact parameters are tuned per object for MuJoCo soft contacts:
`friction` is (slide, torsion, roll), `solref` is (time constant s, damping ratio), `solimp`
is (dmin, dmax, width m).
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class YCBObject:
    ycb_id: str
    name: str
    shape: str  # MJCF geom type
    size: tuple  # MJCF geom size, metres
    mass: float  # kg
    friction: tuple = (1.0, 0.01, 0.001)
    solref: tuple = (0.004, 1.0)
    solimp: tuple = (0.95, 0.99, 0.001)

    @property
    def rest_z(self):
        """Height of the geom centre when it stands upright on the floor."""
        if self.shape in ("box", "ellipsoid"):
            return self.size[2]
        if self.shape == "cylinder":
            return self.size[1]
        if self.shape == "sphere":
            return self.size[0]
        if self.shape == "capsule":
            return self.size[0]  # capsules lie along x (see geom_xml)
        raise ValueError(f"unsupported shape {self.shape!r}")

    def geom_xml(self):
        size = " ".join(f"{v:.4f}" for v in self.size)
        euler = ' euler="0 90 0"' if self.shape == "capsule" else ""
        return (f'type="{self.shape}" size="{size}" mass="{self.mass}"{euler} condim="4" '
                f'friction="{" ".join(map(str, self.friction))}" '
                f'solref="{" ".join(map(str, self.solref))}" solimp="{" ".join(map(str, self.solimp))}"')


def _soft(**kw):
    return dict(solref=(0.006, 1.0), solimp=(0.9, 0.98, 0.002), **kw)


YCB = {o.name: o for o in (
    YCBObject("005", "tomato_soup_can", "cylinder", (0.0335, 0.0505), 0.349, friction=(1.0, 0.01, 0.001)),
    YCBObject("007", "tuna_fish_can", "cylinder", (0.0428, 0.0168), 0.171, friction=(1.0, 0.01, 0.001)),
    YCBObject("010", "potted_meat_can", "box", (0.0250, 0.0485, 0.0410), 0.370, friction=(1.0, 0.01, 0.001)),
    YCBObject("011", "banana", "capsule", (0.0180, 0.0700), 0.066, **_soft(friction=(1.1, 0.01, 0.001))),
    YCBObject("013", "apple", "sphere", (0.0375,), 0.068, **_soft(friction=(1.1, 0.01, 0.001))),
    YCBObject("014", "lemon", "ellipsoid", (0.0270, 0.0270, 0.0250), 0.029, **_soft(friction=(1.1, 0.01, 0.001))),
    YCBObject("017", "orange", "sphere", (0.0360,), 0.047, **_soft(friction=(1.2, 0.01, 0.001))),
    YCBObject("056", "tennis_ball", "sphere", (0.0320,), 0.058, **_soft(friction=(1.2, 0.01, 0.001))),
    YCBObject("061", "foam_brick", "box", (0.0250, 0.0375, 0.0250), 0.059, **_soft(friction=(1.3, 0.01, 0.001))),
    YCBObject("077", "rubiks_cube", "box", (0.0285, 0.0285, 0.0285), 0.094, friction=(0.9, 0.01, 0.001)),
)}
