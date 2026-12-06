import json
import subprocess
import sys
from pathlib import Path

import edit_sheet


def test_position_centres_the_point():
    assert edit_sheet.position(0.5, 0.5, 1.4, 1920, 1080) == (0.0, 0.0)
    # right of centre: move the picture left; below centre: move it up (Resolve Y points up)
    assert edit_sheet.position(0.6, 0.6, 1.3, 1920, 1080) == (-249.6, 140.4)
    # a centre at the edge is moved in so the window stays inside the frame
    assert edit_sheet.position(1.0, 0.5, 2.0, 1920, 1080) == edit_sheet.position(0.75, 0.5, 2.0, 1920, 1080)


def test_zoom_keys():
    push = dict(type="push", start_zoom=1.0, end_zoom=1.4, cx=0.6, cy=0.4)
    assert edit_sheet.zoom_keys(push, 300, 8, 1920, 1080) == [(8, 1.0, 0.0, 0.0), (292, 1.4, -268.8, -151.2)]
    punch = dict(type="punch", start_zoom=1.2, end_zoom=1.2, cx=0.5, cy=0.5)
    assert edit_sheet.zoom_keys(punch, 300, 8, 1920, 1080) == [(0, 1.2, 0.0, 0.0)]
    assert edit_sheet.zoom_keys(push, 20, 8, 1920, 1080)[0][0] == 5  # short clip: keyframes move in


def test_volume():
    assert edit_sheet.volume({"mode": "clip", "gain_db": -2.34}) == "-2.3 dB"
    assert edit_sheet.volume({"mode": "mute"}) == "mute" and edit_sheet.volume(None) == "?"


def test_sheet_and_titles_on_real_media(film_project):
    here = Path(edit_sheet.__file__)
    fcp = here.parents[2] / "film-plan" / "scripts" / "fcpxml.py"
    zooms = here.parents[2] / "film-plan" / "scripts" / "zooms.py"
    for cmd in ([fcp], [zooms], [here.with_name("titles.py")], [here]):
        r = subprocess.run(
            [sys.executable, str(cmd[0]), "--project", str(film_project)], capture_output=True, text=True
        )
        assert r.returncode == 0, r.stderr
    sheet = (film_project / "edit_sheet.md").read_text(encoding="utf-8")
    assert "| 01.2 |" in sheet and "@8: 1, 0, 0; " in sheet
    assert "01:00:00:00: opening `Test film | 2026`: titles/test_film.mov\n" in sheet
    assert len(list((film_project / "titles").glob("*.mov"))) == 3
    assert json.loads((film_project / "zooms.json").read_text(encoding="utf-8"))[0]["cut"] == "01.2"
