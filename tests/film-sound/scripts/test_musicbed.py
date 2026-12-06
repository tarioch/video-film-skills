import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import musicbed
import numpy as np
import pytest

FPS = Fraction(30)  # whole numbers keep the block arithmetic readable
TL = {
    "title_gap": 60,
    "end_gap": 60,
    "total": 60 + 300 + 300 + 60,
    "cuts": [
        {"cut": "01.1", "offset": 60, "dur": 150},
        {"cut": "01.2", "offset": 210, "dur": 150},
        {"cut": "02.1", "offset": 360, "dur": 300},
    ],
}
CFG = dict(musicbed.DEFAULTS, music=[{"from": "title", "track": "t"}, {"from": "02", "track": "m"}], mute_bed=["01.2"])


def test_parts():
    assert musicbed.parts(TL, CFG["music"], FPS) == [(0, 105, "t"), (360, 720, "m")]


def test_unknown_chapter_is_refused():
    with pytest.raises(SystemExit, match="07"):
        musicbed.parts(TL, [{"from": "07", "track": "x"}], FPS)


def test_levels():
    audio = {"01.1": {"mode": "clip"}, "01.2": {"mode": "clip"}, "02.1": {"mode": "none"}}
    level = musicbed.plan_levels(TL, audio, CFG, FPS)
    at = lambda seconds: level[int(seconds * 100)]  # noqa: E731
    assert at(1) == CFG["loud_db"]  # opening title
    assert at(2.5) == CFG["bed_db"]  # fading out over the first clip
    assert at(4.5) == musicbed.SILENT  # 01.1 has sound and no music part
    assert at(9) == musicbed.SILENT  # 01.2 is in mute_bed
    assert at(15) == CFG["loud_db"]  # 02.1 has no sound: the music carries it
    assert at(23) == CFG["loud_db"]  # closing title


def test_ducking_follows_the_clip_sound():
    duck = musicbed.duck_amount(np.r_[np.full(50, -80.0), np.full(100, -20.0), np.full(300, -80.0)])
    assert duck[49] == 0 and duck[149] > 0.95 and duck[160] > 0.5 and duck[-1] < 0.05


def test_bed_on_real_media(film_project):
    for script, name in (
        (Path(musicbed.__file__).with_name("loudness.py"), "audio.json"),
        (Path(musicbed.__file__), "music/music_bed.wav"),
    ):
        if not (film_project / "timeline.json").exists():
            fcp = Path(musicbed.__file__).parents[2] / "film-plan" / "scripts" / "fcpxml.py"
            subprocess.run([sys.executable, str(fcp), "--project", str(film_project)], check=True)
        r = subprocess.run(
            [sys.executable, str(script), "--project", str(film_project)], capture_output=True, text=True
        )
        assert r.returncode == 0, r.stderr
        assert (film_project / name).exists()
    audio = json.loads((film_project / "audio.json").read_text(encoding="utf-8"))
    assert audio["01.1"]["mode"] == "clip" and audio["02.1"]["mode"] == "none"
    tl = json.loads((film_project / "timeline.json").read_text(encoding="utf-8"))
    bed = musicbed.decode(film_project / "music" / "music_bed.wav")
    assert abs(len(bed) - round(tl["total"] / Fraction(tl["fps"]) * musicbed.SR)) <= 2
