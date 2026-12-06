import struct
import subprocess
import sys
from pathlib import Path

import delivery


def box(kind, payload=b""):
    return struct.pack(">I4s", 8 + len(payload), kind.encode()) + payload


def test_atoms(tmp_path):
    f = tmp_path / "a.mp4"
    f.write_bytes(box("ftyp", b"isom") + box("moov", b"x" * 20) + box("mdat", b"y" * 100))
    assert delivery.atoms(f) == ["ftyp", "moov", "mdat"]


def probe(level=41, data=False, codec="h264", name="film.mp4", kbps=15000):
    streams = [
        {
            "codec_type": "video",
            "codec_name": codec,
            "profile": "High",
            "level": level,
            "pix_fmt": "yuv420p",
            "bit_rate": str(kbps * 1000),
        },
        {"codec_type": "audio", "codec_name": "aac", "bit_rate": "256000", "sample_rate": "48000", "channels": 2},
    ]
    if data:
        streams.append({"codec_type": "data", "codec_name": "none"})
    return {
        "format": {"format_name": "mov,mp4,m4a,3gp,3g2,mj2", "filename": name, "duration": "571.5"},
        "streams": streams,
    }


def fails(res):
    return [m for s, m in res if s == "fail"]


def test_good_file_passes():
    assert fails(delivery.check_streams(probe(), ["ftyp", "moov", "mdat"], 571.5)) == []


def test_master_render_fails():
    """What Resolve's H.264 Master preset writes: MOV, level 5, timecode track, moov at the end, a black tail."""
    res = delivery.check_streams(
        probe(level=50, data=True, name="film.mov", kbps=56000), ["ftyp", "mdat", "moov"], 560.0
    )
    assert len(fails(res)) == 4  # container, level, faststart, length
    assert ("warn", "1 data streams (timecode track)") in res


def test_sound():
    out = "I: -18.7 LUFS\n Sample peak:\n    Peak:  +0.23 dBFS\n True peak:\n    Peak:  +0.9 dBFS\n"
    res = delivery.check_sound(out)
    assert res[0][0] == "ok" and res[1] == ("fail", "sample peak +0.23 dBFS (clipping)") and res[2][0] == "ok"


def test_black_tail():
    err = "black_start:8.5 black_end:20.0 black_duration:11.5"
    assert delivery.black_tail(err, 551.5, 571.5) == [("warn", "black for the last 11.5 s")]
    assert delivery.black_tail("", 551.5, 571.5)[0][0] == "ok"


def test_finish_command():
    cmd = delivery.finish_cmd("in.mov", "out.mp4", 571.504, "copy")
    assert cmd[cmd.index("-t") + 1] == "571.504" and cmd[cmd.index("-c:v") + 1] == "copy"
    assert "-write_tmcd" in cmd and "+faststart" in cmd and cmd[-1] == "out.mp4"
    assert "-level:v" in delivery.finish_cmd("in.mov", "out.mp4", None, "encode")


def test_finish_then_check_on_real_media(film_project, tmp_path):
    script = Path(delivery.__file__)
    src = Path(delivery.proj.Project(film_project).source("clip_a"))
    out = tmp_path / "film.mp4"
    r = subprocess.run(
        [sys.executable, str(script), "finish", str(src), str(out), "--video", "encode"], capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr
    r = subprocess.run([sys.executable, str(script), "check", str(out), "--decode"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "ready to deliver" in r.stdout
