import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

import fcpxml
import project_plan as proj

FPS = Fraction(30000, 1001)
CFG = dict(title_sec=5, end_sec=6, xf_chapter=15, xf_in=15, xf_out=30)


def chapters(text):
    return proj.parse_cutlist(text)


def run_layout(text, frames=3000):
    return fcpxml.layout(
        chapters(text),
        FPS,
        lambda path: dict(frames=frames, w=1920, h=1080, arate=48000, ach=2),
        lambda c: (Path(c.file), 0.0, False),
        CFG,
    )


TWO = """## 01 A
Title (opening): Film
| 1 | a | 0:10 | 0:20 | | x | none |
| 2 | b | 0:05 | 0:08 | | y | none |
## 02 B
Title (closing): End
| 1 | c | 0:00 | 0:04 | | z | none |
"""


def test_cuts_back_to_back_after_the_title_slot():
    lay = run_layout(TWO)
    cuts = lay["cuts"]
    assert lay["title_gap"] == 150 and lay["end_gap"] == 180
    assert cuts[0]["offset"] == 150
    for prev, nxt in zip(cuts, cuts[1:], strict=False):
        assert nxt["offset"] == prev["offset"] + prev["dur"]
    assert lay["total"] == cuts[-1]["offset"] + cuts[-1]["dur"] + 180
    # title -> film, between the chapters, film -> black
    assert [n for _, n in lay["transitions"]] == [15, 15, 30]


def test_a_cut_at_the_file_start_moves_for_the_fade():
    lay = run_layout(TWO)
    c = lay["cuts"][2]  # 02.1 starts at 0:00 but needs 8 frames before it for the chapter fade
    assert c["media_in"] == 8 and c["dur"] == round(4 * FPS)
    assert "02.1 +8f" in lay["moved"]


def test_cut_without_room_at_the_end_moves_back():
    lay = run_layout(
        "## 01 A\n| 1 | a | 0:00 | 0:03 | | x | none |\n## 02 B\n| 1 | b | 0:01 | 0:02 | | y | none |\n", frames=90
    )
    first = lay["cuts"][0]
    assert first["media_in"] + first["dur"] + 8 <= 90


def test_build_on_real_media(film_project):
    script = Path(fcpxml.__file__)
    r = subprocess.run(
        [sys.executable, str(script), "--project", str(film_project), "--name", "Test v1"],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
    root = ET.parse(film_project / "Test v1.fcpxml").getroot()
    clips = root.findall(".//spine/asset-clip")
    assert [c.get("name") for c in clips] == ["01.1 Swing", "01.2 Ball game", "02.1 Boats, no sound"]
    assert len(root.findall(".//spine/transition")) == 3
    tl = json.loads((film_project / "timeline.json").read_text(encoding="utf-8"))
    assert tl["title_gap"] == 60 and tl["end_gap"] == 60
    assert tl["total"] == 60 + sum(c["dur"] for c in tl["cuts"]) + 60
