"""Benchmark suite: Kapandji, grasp-taxonomy coverage and YCB pick-and-lift, plus demo renders.

Run from rnd/mimic: `python -m bench.run` (headless, MUJOCO_GL=egl). Writes to bench/out/:
report.json, report.md (pass/fail table), ycb_picks.mp4 (every pick, one after the other),
picks/<object>.mp4 and one grasp_<feix id>_<name>.png per library grasp.
Exits 0 only when every benchmark passes.
"""
import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from bench import coverage, kapandji
from model.pick import LIFT_MIN, SLIP_MAX, run_pick
from model.scene import TIMESTEP
from model.ycb import YCB

OUT = Path(__file__).resolve().parent / "out"
KAPANDJI_MIN = 9
PICKS_MIN = 8
PNG_MIN = 10


def pick(name, out_dir=None):
    """One YCB pick; with out_dir, also writes picks/<name>.mp4."""
    rec, path = None, None
    if out_dir:
        from bench.render import FPS, PickRecorder
        path = Path(out_dir) / "picks" / f"{name}.mp4"
        rec = PickRecorder(str(path), max(1, round(1 / (FPS * TIMESTEP))))
    try:
        r = run_pick(name, on_step=rec)
    finally:
        if rec:
            rec.close()
    row = {"object": name, "grasp": r.grasp, "lift_m": r.lift, "slip_m": r.slip, "success": r.success}
    if out_dir:
        from bench.render import count_frames
        row["frames"] = count_frames(str(path))
    return row


def table(report):
    rows = [("Kapandji opposition", f"{report['kapandji']['score']}/10 (need >= {KAPANDJI_MIN})",
             report["kapandji"]["passed"]),
            ("Taxonomy coverage", f"{report['coverage']['valid']} grasps, {report['coverage']['feix_fraction']:.0%} of "
             f"Feix 33, kinds {', '.join(report['coverage']['kinds'])}", report["coverage"]["passed"]),
            ("YCB pick and lift", f"{report['ycb']['held']}/10 held (need >= {PICKS_MIN})", report["ycb"]["passed"])]
    if "renders" in report:
        rd = report["renders"]
        rows.append(("Renders", f"{rd['pngs']} grasp PNGs, MP4 {rd['mp4_frames']} frames", rd["passed"]))
    lines = ["| Benchmark | Result | Pass |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {'PASS' if c else 'FAIL'} |" for a, b, c in rows]
    lines += ["", "| Kapandji target | Error (mm) | Pass |", "|---|---|---|"]
    lines += [f"| {t['n']}. {t['name']} | {t['error_mm']:.2f} | {'PASS' if t['reached'] else 'FAIL'} |"
              for t in report["kapandji"]["targets"]]
    lines += ["", "| Object | Grasp | Lift (cm) | Slip (mm) | Frames | Pass |", "|---|---|---|---|---|---|"]
    lines += [f"| {p['object']} | {p['grasp']} | {p['lift_m'] * 100:.1f} | {p['slip_m'] * 1000:.1f} | "
              f"{p.get('frames', '-')} | {'PASS' if p['success'] else 'FAIL'} |" for p in report["ycb"]["picks"]]
    return "\n".join(["# mimic benchmark", ""] + lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--no-render", action="store_true", help="skip the MP4 and PNGs")
    args = ap.parse_args(argv)
    render = not args.no_render
    (args.out / "picks").mkdir(parents=True, exist_ok=True)

    kap = kapandji.run()
    cov = coverage.run()
    with ProcessPoolExecutor() as pool:
        picks = list(pool.map(pick, sorted(YCB), [args.out if render else None] * len(YCB)))
    held = sum(p["success"] for p in picks)
    report = {
        "kapandji": {"score": kapandji.score(kap), "passed": kapandji.score(kap) >= KAPANDJI_MIN,
                     "tol_mm": kapandji.TOL * 1000,
                     "targets": [{"n": t.n, "name": t.name, "error_mm": t.error * 1000, "flex": t.flex,
                                  "reached": t.reached} for t in kap]},
        "coverage": cov,
        "ycb": {"held": held, "passed": held >= PICKS_MIN, "lift_min_m": LIFT_MIN, "slip_max_m": SLIP_MAX,
                "picks": picks},
    }
    if render:
        from bench.render import concat_mp4, count_frames, grasp_pngs
        mp4 = args.out / "ycb_picks.mp4"
        concat_mp4(str(mp4), [str(args.out / "picks" / f"{p['object']}.mp4") for p in picks])
        pngs = grasp_pngs(str(args.out))
        n = count_frames(str(mp4))
        report["renders"] = {"mp4": mp4.name, "mp4_frames": n, "pngs": len(pngs),
                             "png_files": [os.path.basename(p) for p in pngs],
                             "passed": len(pngs) >= PNG_MIN and n > 0 and all(p["frames"] > 0 for p in picks)}
    report["passed"] = all(v["passed"] for v in report.values() if isinstance(v, dict))
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    (args.out / "report.md").write_text(table(report))
    print(table(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
