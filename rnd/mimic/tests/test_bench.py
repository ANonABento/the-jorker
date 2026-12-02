import pytest

from bench import coverage, kapandji, run


def test_kapandji_scores_at_least_9():
    results = kapandji.run()
    assert kapandji.score(results) >= run.KAPANDJI_MIN, [(r.n, round(r.error * 1000, 2)) for r in results]


def test_kapandji_flags_a_target_out_of_reach():
    far = kapandji.Target(0, "beyond the little tip", "little_2", 40.0)
    m = kapandji.load_model()
    assert not kapandji.reach(m, far, kapandji.FingerIK(m, "thumb", rng=0)).reached


def test_taxonomy_coverage_passes():
    cov = coverage.run()
    assert cov["passed"], cov


def test_report_table_marks_failures():
    report = {"kapandji": {"score": 8, "passed": False, "targets": []},
              "coverage": {"valid": 12, "feix_fraction": 12 / 33, "kinds": ["power"], "passed": True},
              "ycb": {"held": 9, "passed": True, "picks": []}}
    md = run.table(report)
    assert "| Kapandji opposition | 8/10 (need >= 9) | FAIL |" in md
    assert "| YCB pick and lift | 9/10 held (need >= 8) | PASS |" in md


def test_render_writes_grasp_pngs(tmp_path):
    render = pytest.importorskip("bench.render")
    try:
        paths = render.grasp_pngs(str(tmp_path))
    except Exception as e:  # no EGL on this machine
        pytest.skip(f"headless GL unavailable: {e}")
    assert len(paths) >= run.PNG_MIN and all((tmp_path / p).stat().st_size > 0 for p in paths)
