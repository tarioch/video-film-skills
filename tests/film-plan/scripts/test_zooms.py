import project_plan as proj
import pytest
import zooms


def test_centre_is_kept_inside_the_frame():
    assert zooms.clamp_centre(0.95, 0.05, 2.0) == (0.75, 0.25)
    assert zooms.clamp_centre(0.5, 0.5, 1.0) == (0.5, 0.5)


def test_plan_needs_a_centre():
    cuts = proj.parse_cutlist("## 01 A\n| 1 | a | 0:00 | 0:03 | | x | punch 1.2 |\n")[0].cuts
    with pytest.raises(SystemExit, match="01.1"):
        zooms.plan(cuts)


def test_plan_rows():
    cuts = proj.parse_cutlist("## 01 A\n| 1 | a | 0:00 | 0:03 | | x | push 1.0->2.0 @0.9,0.1 kid [upscale] |\n")[0].cuts
    (row,) = zooms.plan(cuts)
    assert row == dict(
        cut="01.1", file="a", type="push", start_zoom=1.0, end_zoom=2.0, cx=0.75, cy=0.25, upscaled=True, note="kid"
    )
