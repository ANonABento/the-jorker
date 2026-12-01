import sys, os, math; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import pytest
from hand5f.hand import *
def test_travel_full_curl():
    assert travel_mm(sum(FINGER_LIMITS)) == pytest.approx(36.0, abs=0.1)
def test_full_curl_fits_ds3218():
    h = Hand(); assert h.finger("index", 1.0) <= 270.0
    assert servo_deg_from_travel(travel_mm(258)) == pytest.approx(271.3, abs=0.5)
def test_coupling_ratio():
    k,m,t = curl_angles(0.5); assert t/m == pytest.approx(0.66, abs=0.01)
def test_clamp():
    h = Hand(); assert h.finger("ring", 2.0) == h.finger("ring", 1.0)
    assert h.finger("ring", -1) == 0.0
    assert h.spread(99) == h.spread(20)
    with pytest.raises(ValueError): h.finger("pinky", 0.5)
def test_spread_line():
    assert Hand().spread(20) == pytest.approx(math.degrees(8.55/3.0), abs=0.1)
def test_spread_directions():
    a = Hand().finger_spread_angles(20)
    assert a["index"] < 0 and a["middle"] == 0 and a["ring"] > 0 and a["little"] == 20
def test_pwm_ticks():
    h = Hand(); h.open()
    assert all(t == round(500/20000*4096) for t in h.pwm.ticks.values())
    h.close(); assert h.pwm.ticks[6] == round(2500/20000*4096)
    assert len(h.pwm.ticks) == 8
def test_pinch():
    h = Hand(); h.pinch()
    assert h.servo["middle"] == 0 and h.servo["index"] > 0 and h.servo["thumb"] > 0
