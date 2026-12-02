from concurrent.futures import ProcessPoolExecutor

import pytest

from model.grasps import GRASPS
from model.pick import LIFT_MIN, PICKS, SLIP_MAX, run_pick
from model.ycb import YCB


def test_ten_ycb_objects_each_with_a_library_grasp():
    assert len(YCB) == 10 and set(PICKS) == set(YCB)
    assert all(p.grasp in GRASPS for p in PICKS.values())
    for o in YCB.values():
        assert o.mass > 0 and all(s > 0 for s in o.size)


@pytest.fixture(scope="module")
def results():
    with ProcessPoolExecutor() as pool:
        return list(pool.map(run_pick, sorted(YCB)))


def test_at_least_8_of_10_lifted_10cm_and_held_3s(results):
    table = "\n".join(f"{r.obj:16} {r.grasp:16} lift {r.lift * 100:5.1f} cm  slip {r.slip * 1000:4.1f} mm  "
                       f"{'PASS' if r.success else 'FAIL'}" for r in results)
    print("\n" + table)
    wins = sum(r.success for r in results)
    assert wins >= 8, f"{wins}/10 held (lift >= {LIFT_MIN} m, slip <= {SLIP_MAX} m)\n{table}"
