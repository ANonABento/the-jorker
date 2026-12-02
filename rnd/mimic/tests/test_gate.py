"""Regression gate: `pytest tests/test_gate.py --model <spec.yaml>` fails if the model regresses."""
import copy

import pytest
import yaml

from bench import gate
from model.build_hand import SPEC, load_spec

BASE = {"kapandji": 10, "coverage_valid": 12, "ycb_held": 10}


@pytest.fixture
def model_path(request):
    return request.config.getoption("--model") or str(SPEC)


def test_gate(model_path):
    problems = gate.regressions(gate.scores(model_path), gate.load_baseline())
    assert not problems, "; ".join(problems)


def test_baseline_matches_task5_report():
    assert gate.load_baseline() == BASE


@pytest.mark.parametrize("got, ok", [
    ({"kapandji": 9, "coverage_valid": 11, "ycb_held": 9}, True),    # each at its limit
    ({"kapandji": 8, "coverage_valid": 12, "ycb_held": 10}, False),
    ({"kapandji": 10, "coverage_valid": 10, "ycb_held": 10}, False),  # 2 of 12 > 10%
    ({"kapandji": 10, "coverage_valid": 12, "ycb_held": 8}, False),
])
def test_regression_limits(got, ok):
    assert (not gate.regressions(got, BASE)) == ok


def test_gate_fails_with_thumb_opposition_locked(tmp_path):
    spec = copy.deepcopy(load_spec())
    spec["rom_deg"]["thumb_cmc_abd"] = [0, 0.01]  # opposition (CMC abduction) held at rest
    path = tmp_path / "locked_thumb.yaml"
    path.write_text(yaml.safe_dump(spec))
    assert gate.regressions(gate.scores(str(path)), BASE)
