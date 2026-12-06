"""A tiny film project with generated footage, for the tests that run ffmpeg (skipped without it)."""

import json
import shutil
import subprocess

import pytest

FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")
needs_ffmpeg = pytest.mark.skipif(not FFMPEG, reason="needs ffmpeg and ffprobe")


def make_clip(path, seconds, colour="blue", tone=440, size="640x360", audio=True):
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=size={size}:rate=30000/1001:duration={seconds}",
    ]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency={tone}:sample_rate=48000:duration={seconds}"]
    cmd += ["-vf", f"drawbox=c={colour}@0.3:t=fill", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"]
    cmd += (["-c:a", "aac", "-ac", "2"] if audio else []) + [str(path)]
    subprocess.run(cmd, check=True)


CUTLIST = """# Test film - cut list

## 01 Garden  (~0:08)

Title (opening): Test film | 2026
Title: Garden | Spring

| # | File | In | Out | Len | What | Zoom |
|---|------|----|-----|-----|------|------|
| 1 | clip_a | 0:01 | 0:04 | 3s | Swing | none |
| 2 | clip_b | 0:00.5 | 0:05 | 4.5s | Ball game | push 1.0->1.4 @0.6,0.4 ball |

## 02 Lake

Title (closing): The end | 2026

| # | File | In | Out | Len | What | Zoom |
|---|------|----|-----|-----|------|------|
| 1 | clip_c | 0:02 | 0:06 | 4s | Boats, no sound | punch 1.2 @0.5,0.5 |
"""


@pytest.fixture(scope="session")
def film_project(tmp_path_factory):
    if not FFMPEG:
        pytest.skip("needs ffmpeg and ffprobe")
    root = tmp_path_factory.mktemp("film")
    media = root / "media"
    media.mkdir()
    make_clip(media / "clip_a.mp4", 6, "red", 330)
    make_clip(media / "clip_b.mp4", 6, "orange", 440)
    make_clip(media / "clip_c.mp4", 8, "green", audio=False)
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=220:sample_rate=48000:duration=30",
            "-ac",
            "2",
            str(root / "music.wav"),
        ],
        check=True,
    )
    proj = root / "project"
    proj.mkdir()
    (proj / "project.json").write_text(
        json.dumps(
            {
                "title": "Test film",
                "media": str(media),
                "width": 640,
                "height": 360,
                "chapters": {"01 Garden": ["clip_a", "clip_b"], "02 Lake": ["clip_c"]},
                "timeline": {"title_sec": 2, "end_sec": 2},
                "sound": {
                    "music": [
                        {"from": "title", "track": str(root / "music.wav")},
                        {"from": "02", "track": str(root / "music.wav")},
                    ],
                    "mute_bed": ["01.2"],
                },
            }
        ),
        encoding="utf-8",
    )
    (proj / "cutlist.md").write_text(CUTLIST, encoding="utf-8")
    return proj
