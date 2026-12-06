import grades
import numpy as np


def frame(rgb, spread=0.45):
    ramp = np.linspace(-spread, spread, 64)[:, None, None]
    return np.clip(np.array(rgb, np.float32)[None, None, :] + ramp + np.zeros((64, 64, 3)), 0, 1)


def test_neutral_clip_gets_saturation_only():
    g = grades.decide(grades.measure([frame([0.5, 0.5, 0.5])]), 1.1, keep=False)
    assert g["notes"] == [] and g["saturation"] == 1.1 and np.allclose(g["slope"], 1)


def test_warm_dark_flat_clip():
    m = grades.measure([frame([0.30, 0.20, 0.12], spread=0.1)])
    assert m["v"] > 8 and m["u"] < -4 and m["luma"] < 0.27
    g = grades.decide(m, 1.1, keep=False)
    assert g["notes"][0] == "cooler" and g["notes"][1].startswith("brighter") and g["notes"][2] == "more contrast"
    assert g["slope"][2] > g["slope"][0]  # blue up relative to red


def test_green_scene_is_not_corrected():
    g = grades.decide(grades.measure([frame([0.3, 0.6, 0.3])]), 1.1, keep=False)
    assert "cooler" not in g["notes"]


def test_keep():
    assert grades.decide(grades.measure([frame([0.3, 0.1, 0.05], 0.05)]), 1.1, keep=True)["notes"] == ["look kept"]


def test_apply_identity():
    img = frame([0.4, 0.5, 0.6])
    g = dict(slope=np.ones(3), offset=np.zeros(3), power=np.ones(3), saturation=1.0)
    assert np.allclose(grades.apply(img, g), img, atol=1e-6)
