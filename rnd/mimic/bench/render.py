"""Headless renders (EGL): one PNG per library grasp and the YCB pick videos."""
import os

os.environ.setdefault("MUJOCO_GL", "egl")

import imageio.v2 as imageio  # noqa: E402
import mujoco  # noqa: E402
import numpy as np  # noqa: E402

from model.build_hand import load_model  # noqa: E402
from model.grasps import GRASPS, closed_pose  # noqa: E402

W, H = 480, 360
FPS = 30


def camera(lookat, distance, azimuth=135, elevation=-25):
    cam = mujoco.MjvCamera()
    cam.lookat[:], cam.distance, cam.azimuth, cam.elevation = lookat, distance, azimuth, elevation
    return cam


def grasp_pngs(out_dir):
    """Hand alone in each closed grasp pose, seen from the palm side. Returns the paths."""
    m = load_model()
    m.vis.global_.offwidth, m.vis.global_.offheight = W, H
    d = mujoco.MjData(m)
    paths = []
    with mujoco.Renderer(m, H, W) as r:
        for name, g in sorted(GRASPS.items()):
            d.qpos[:] = 0
            for j, v in closed_pose(m, g).items():
                d.qpos[m.jnt_qposadr[m.joint(j).id]] = v
            mujoco.mj_kinematics(m, d)
            hb = m.body("hand").id
            r.update_scene(d, camera(d.xpos[hb] + d.xmat[hb].reshape(3, 3) @ [0, 0.09, -0.02], 0.32, 200, 35))
            path = os.path.join(out_dir, f"grasp_{g.feix_id:02d}_{name}.png")
            imageio.imwrite(path, r.render())
            paths.append(path)
    return paths


class PickRecorder:
    """`run_pick` step hook that streams a frame every `every` physics steps into an MP4."""

    def __init__(self, path, every):
        self.every, self.frames, self.r, self.n = every, 0, None, 0
        self.w = imageio.get_writer(path, fps=FPS, codec="libx264", macro_block_size=8)

    def __call__(self, m, d):
        if self.n % self.every == 0:
            if self.r is None:
                self.r = mujoco.Renderer(m, H, W)
            self.r.update_scene(d, camera(np.array([0, 0, 0.08]), 0.45))
            self.w.append_data(self.r.render())
            self.frames += 1
        self.n += 1

    def close(self):
        self.w.close()
        if self.r is not None:
            self.r.close()


def concat_mp4(path, parts):
    """Join MP4s frame by frame without holding them in memory."""
    with imageio.get_writer(path, fps=FPS, codec="libx264", macro_block_size=8) as w:
        for part in parts:
            with imageio.get_reader(part) as rd:
                for f in rd:
                    w.append_data(f)


def count_frames(path):
    with imageio.get_reader(path) as rd:
        return sum(1 for _ in rd)
