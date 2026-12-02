"""Regression gate (plan Req 8): score a hand spec and compare it with the frozen human baseline.

baseline.json holds the task-5 human scores. A model fails when Kapandji drops by more than
`KAPANDJI_DROP` points, the valid-grasp count by more than `COVERAGE_DROP` of the baseline count,
or YCB picks held by more than `YCB_DROP` objects.
"""
import json
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from bench import coverage, kapandji
from model.build_hand import load_model, load_spec
from model.pick import run_pick
from model.ycb import YCB

BASELINE = Path(__file__).resolve().parents[1] / "baseline.json"
KAPANDJI_DROP = 1
COVERAGE_DROP = 0.10
YCB_DROP = 1


def _held(spec, name):
    return run_pick(name, spec=spec).success


def scores(spec_path):
    spec = load_spec(spec_path)
    m = load_model(spec)
    with ProcessPoolExecutor() as pool:
        held = sum(pool.map(partial(_held, spec), sorted(YCB)))
    return {"kapandji": kapandji.score(kapandji.run(m)), "coverage_valid": coverage.run(m)["valid"],
            "ycb_held": held}


def load_baseline(path=BASELINE):
    return json.loads(Path(path).read_text())["scores"]


def regressions(got, base):
    """Human-readable list of every limit the scores break; empty means the gate passes."""
    out = []
    if base["kapandji"] - got["kapandji"] > KAPANDJI_DROP:
        out.append(f"Kapandji {got['kapandji']} vs baseline {base['kapandji']} (max drop {KAPANDJI_DROP})")
    if base["coverage_valid"] - got["coverage_valid"] > COVERAGE_DROP * base["coverage_valid"]:
        out.append(f"coverage {got['coverage_valid']} grasps vs baseline {base['coverage_valid']} "
                   f"(max drop {COVERAGE_DROP:.0%})")
    if base["ycb_held"] - got["ycb_held"] > YCB_DROP:
        out.append(f"YCB {got['ycb_held']} held vs baseline {base['ycb_held']} (max drop {YCB_DROP})")
    return out
