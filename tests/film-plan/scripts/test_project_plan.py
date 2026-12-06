from fractions import Fraction

import project_plan as proj
import pytest

TEXT = """# Film

## 01 Birthdays  (~1:00)

Title (opening): Our year | 2026
Title: Birthdays | January

| # | File | In | Out | Len | What | Zoom |
|---|------|----|-----|-----|------|------|
| 1 | a | 0:03 | 0:17 | 14s | Candles | none |
| 2 | b | 1:00.5 | 1:10 | 9.5s | Singing | push 1.0->1.35 @0.58,0.37 singer [upscale] |

Skipped: | 9 | not a cut because the table is over? it still has seven cells | x | y | z | w |

## 02 Snow

Title (closing): The end

| # | File | In | Out | Len | What | Zoom |
|---|------|----|-----|-----|------|------|
| 1 | c | 0:00 | 0:05 | 5s | Ski | punch 1.2 @0.5,0.6 |
"""


def test_parse_cutlist():
    chapters = proj.parse_cutlist(TEXT)
    assert [(ch.id, ch.name) for ch in chapters] == [("01", "Birthdays"), ("02", "Snow")]
    first = chapters[0]
    assert first.opening == "Our year | 2026" and first.title == "Birthdays | January"
    assert chapters[1].closing == "The end"
    a, b = first.cuts
    assert (a.key, a.tin, a.tout, a.zoom) == ("01.1", 3.0, 17.0, None)
    assert b.key == "01.2" and b.tin == 60.5 and b.upscale and not a.upscale
    assert b.zoom == proj.Zoom("push", 1.0, 1.35, 0.58, 0.37, "singer")


@pytest.mark.parametrize(
    "text, zoom",
    [
        ("punch 1.2", proj.Zoom("punch", 1.2, 1.2, None, None)),
        ("push 1.0→1.5 @.4,.3", proj.Zoom("push", 1.0, 1.5, 0.4, 0.3)),
        (
            "push 1 -> 1.8 @0.45,0.30 climber near the top",
            proj.Zoom("push", 1.0, 1.8, 0.45, 0.30, "climber near the top"),
        ),
        ("none [upscale]", None),
    ],
)
def test_parse_zoom(text, zoom):
    assert proj.parse_zoom(text) == zoom


@pytest.mark.parametrize("text", ["push 1.3", "zoom a bit", "pan left"])
def test_parse_zoom_refuses(text):
    with pytest.raises(ValueError):
        proj.parse_zoom(text)


def test_out_before_in_is_refused():
    with pytest.raises(ValueError, match="01.1"):
        proj.parse_cutlist("## 01 X\n| 1 | a | 0:10 | 0:05 | 5s | x | none |\n")


def test_timecode_round_trip():
    fps = Fraction(30000, 1001)
    assert proj.tc_frames("01:00:00:00", fps) == 108000
    assert proj.timecode(108000 + 17128, fps) == "01:09:30:28"
    assert proj.timecode(proj.tc_frames("00:59:59:29", fps), fps) == "00:59:59:29"


def test_titles_and_slug():
    chapters = proj.parse_cutlist(TEXT)
    assert [(k, t) for k, t, _ in proj.titles(chapters)] == [
        ("opening", "Our year | 2026"),
        ("title", "Birthdays | January"),
        ("closing", "The end"),
    ]
    assert proj.slug("Hühner füttern!") == "huehner_fuettern"
    assert proj.split_title("Snow | February") == ("Snow", "February")


def test_project_paths(tmp_path):
    (tmp_path / "project.json").write_text('{"media": "footage", "fps": "25"}', encoding="utf-8")
    p = proj.Project(tmp_path)
    assert p.source("clip") == tmp_path / "footage" / "clip.mp4"
    assert p.source("clip.mov") == tmp_path / "footage" / "clip.mov"
    assert p.frames(2.0) == 50 and p.timecode(25) == "01:00:01:00"
    assert p.out("analysis", "x.jpg").parent.is_dir()
