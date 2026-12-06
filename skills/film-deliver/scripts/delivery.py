"""Render settings for the film, a check of the rendered file, and a repair when the check fails.

Usage:
  delivery.py settings --project <folder>          the Deliver page settings, with the render range
  delivery.py check <file> [--project <folder>] [--decode]
                                                   streams, H.264 profile/level, bitrate, timecode track,
                                                   faststart, length, loudness, clipping, black at the end
  delivery.py finish <in> <out> [--duration <s>] [--video copy|encode]
                                                   MP4 for TVs: video copied (or encoded H.264 High 4.1), sound
                                                   limited to -1.5 dBFS and AAC 256k, no timecode track, faststart
Standard library only (plus ffmpeg/ffprobe). Targets in references/targets.md.
"""

import argparse
import json
import re
import struct
import sys
from fractions import Fraction
from pathlib import Path

import project_deliver as proj

MAX_LEVEL = 41  # H.264 level 4.1: what every TV and streaming stick decodes
MAX_KBPS = 20000
LIMIT = 0.84  # -1.5 dBFS sample peak after the limiter


def settings(p: proj.Project) -> list[str]:
    tl = p.read_json("timeline.json")
    fps = Fraction(tl["fps"])
    film_out = tl["total"] - 1
    return [
        f"Timeline: {p.width}x{p.height}, {float(fps):.3f} fps, range In {p.timecode(0)} Out {p.timecode(film_out)} "
        f"({tl['total']} frames, {proj.mmss(float(tl['total'] / fps))}): set In/Out, render 'In/Out Range'",
        "Render: Single clip. Format MP4. Codec H.264 (on Studio with an NVIDIA/AMD/Intel GPU the hardware encoder is "
        "fine; on Free the native encoder)",
        "Quality: Restrict to 15000 Kb/s. Profile: High. Key frames: Automatic (every 1-2 s). Entropy: CABAC where offered",
        f"Resolution {p.width}x{p.height}, frame rate {float(fps):.3f}, field rendering off",
        "Audio: Codec AAC, 256 kb/s (or the highest offered), 48 kHz, stereo, same as timeline / main bus",
        "File: name it after the film, write it outside the project's media folder",
    ]


def atoms(path: Path, limit: int = 64) -> list[str]:
    """Top-level MP4/MOV box types in order."""
    out = []
    with open(path, "rb") as f:
        while len(out) < limit:
            head = f.read(8)
            if len(head) < 8:
                break
            size, kind = struct.unpack(">I4s", head)
            if size == 1:
                size = struct.unpack(">Q", f.read(8))[0]
                f.seek(size - 16, 1)
            elif size == 0:
                out.append(kind.decode("latin-1"))
                break
            else:
                f.seek(size - 8, 1)
            out.append(kind.decode("latin-1"))
    return out


def check_streams(info: dict, atom_order: list[str], expected: float | None) -> list[tuple[str, str]]:
    """[(ok|warn|fail, message)] from ffprobe -show_streams -show_format JSON."""
    res = []
    fmt = info["format"]
    v = [s for s in info["streams"] if s["codec_type"] == "video"]
    a = [s for s in info["streams"] if s["codec_type"] == "audio"]
    data = [s for s in info["streams"] if s["codec_type"] == "data"]
    res.append(
        (
            "ok"
            if "mp4" in fmt["format_name"] and Path(fmt["filename"]).suffix.lower() in (".mp4", ".m4v")
            else "fail",
            f"container {fmt['format_name']} ({Path(fmt['filename']).suffix})",
        )
    )
    if len(v) != 1:
        res.append(("fail", f"{len(v)} video streams"))
    else:
        s = v[0]
        prof = s.get("profile", "?")
        res.append(("ok" if s["codec_name"] == "h264" else "fail", f"video {s['codec_name']} {prof}"))
        level = int(s.get("level", 0))
        res.append(("ok" if 0 < level <= MAX_LEVEL else "fail", f"level {level / 10:g} (max {MAX_LEVEL / 10:g})"))
        res.append(("ok" if s.get("pix_fmt") == "yuv420p" else "fail", f"pixel format {s.get('pix_fmt')}"))
        kbps = int(s.get("bit_rate") or fmt.get("bit_rate") or 0) // 1000
        res.append(("ok" if 0 < kbps <= MAX_KBPS else "warn", f"video {kbps} kb/s (max {MAX_KBPS})"))
    if len(a) != 1:
        res.append(("fail", f"{len(a)} audio streams"))
    else:
        s = a[0]
        res.append(
            (
                "ok" if s["codec_name"] == "aac" else "fail",
                f"audio {s['codec_name']} {int(s.get('bit_rate') or 0) // 1000} kb/s {s.get('sample_rate')} Hz "
                f"{s.get('channels')} ch",
            )
        )
    res.append(
        ("ok" if not data else "warn", f"{len(data)} data streams (timecode track)" if data else "no data streams")
    )
    if "moov" in atom_order and "mdat" in atom_order:
        fast = atom_order.index("moov") < atom_order.index("mdat")
        res.append(
            ("ok" if fast else "fail", "faststart (moov before mdat)" if fast else "moov after mdat: no faststart")
        )
    dur = float(fmt.get("duration", 0))
    if expected:
        diff = dur - expected
        res.append(
            ("ok" if abs(diff) < 0.2 else "fail", f"length {dur:.2f} s, timeline {expected:.2f} s ({diff:+.2f})")
        )
    else:
        res.append(("ok", f"length {dur:.2f} s"))
    return res


def check_sound(stderr: str) -> list[tuple[str, str]]:
    """From ffmpeg -af ebur128=peak=sample+true output."""
    res = []
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", stderr)
    if i:
        lufs = float(i[-1])
        res.append(("ok" if -23 <= lufs <= -14 else "warn", f"loudness {lufs:.1f} LUFS (aim -16 to -20)"))
    sp = re.findall(r"Sample peak:\s+Peak:\s+([-+]?[\d.]+|-inf) dBFS", stderr.replace("\n", " "))
    tp = re.findall(r"True peak:\s+Peak:\s+([-+]?[\d.]+|-inf) dBFS", stderr.replace("\n", " "))
    if sp:
        peak = float(sp[-1]) if sp[-1] != "-inf" else -99.0
        res.append(
            ("ok" if peak < 0 else "fail", f"sample peak {peak:+.2f} dBFS" + (" (clipping)" if peak >= 0 else ""))
        )
    if tp:
        peak = float(tp[-1]) if tp[-1] != "-inf" else -99.0
        res.append(("ok" if peak <= 1.0 else "warn", f"true peak {peak:+.2f} dBTP"))
    return res


def black_tail(stderr: str, start: float, duration: float) -> list[tuple[str, str]]:
    """blackdetect output of the stretch from `start` seconds to the end."""
    ends = [
        (start + float(s), start + float(e)) for s, e in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", stderr)
    ]
    tail = [s for s, e in ends if e >= duration - 0.1]
    if tail:
        length = duration - tail[-1]
        return [("warn" if length > 7 else "ok", f"black for the last {length:.1f} s")]
    return [("ok", "no black at the end")]


def cmd_check(args) -> int:
    path = Path(args.file)
    info = json.loads(
        proj.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]).stdout
    )
    expected = None
    if args.project:
        tl = proj.Project(args.project).read_json("timeline.json")
        expected = float(tl["total"] / Fraction(tl["fps"]))
    res = check_streams(info, atoms(path), expected)
    r = proj.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-vn",
            "-af",
            "ebur128=peak=sample+true",
            "-f",
            "null",
            "-",
        ],
        check=False,
    )
    res += check_sound(r.stderr)
    dur = float(info["format"]["duration"])
    start = max(0.0, dur - 20)
    r = proj.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-ss",
            f"{start:.2f}",
            "-i",
            str(path),
            "-an",
            "-vf",
            "blackdetect=d=0.5:pix_th=0.10",
            "-f",
            "null",
            "-",
        ],
        check=False,
    )
    res += black_tail(r.stderr, start, dur)
    if args.decode:
        r = proj.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "null", "-"], check=False)
        errors = [line for line in r.stderr.splitlines() if line.strip()]
        res.append(("ok" if not errors else "fail", f"full decode: {len(errors)} errors"))
    for status, msg in res:
        print(f"{status.upper():4s} {msg}")
    failed = [m for s, m in res if s == "fail"]
    print("result:", "fails: " + "; ".join(failed) if failed else "ready to deliver")
    return 1 if failed else 0


def finish_cmd(src: str, dst: str, duration: float | None, video: str) -> list[str]:
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src]
    if duration:
        cmd += ["-t", f"{duration:.3f}"]
    cmd += ["-map", "0:v:0", "-map", "0:a:0"]
    if video == "copy":
        cmd += ["-c:v", "copy"]
    else:
        cmd += [
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "18",
            "-profile:v",
            "high",
            "-level:v",
            "4.1",
            "-maxrate",
            "20M",
            "-bufsize",
            "40M",
            "-pix_fmt",
            "yuv420p",
        ]
    cmd += [
        "-af",
        f"alimiter=limit={LIMIT}:attack=5:release=50:level=disabled",
        "-c:a",
        "aac",
        "-b:a",
        "256k",
        "-ar",
        "48000",
        "-write_tmcd",
        "0",
        "-map_metadata",
        "-1",
        "-movflags",
        "+faststart",
        dst,
    ]
    return cmd


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("settings")
    s.add_argument("--project", required=True)
    c = sub.add_parser("check")
    c.add_argument("file")
    c.add_argument("--project")
    c.add_argument("--decode", action="store_true", help="decode the whole file (takes about a minute per 10 min)")
    f = sub.add_parser("finish")
    f.add_argument("src")
    f.add_argument("dst")
    f.add_argument("--duration", type=float, help="cut the file to this many seconds (a black tail)")
    f.add_argument("--video", choices=["copy", "encode"], default="copy")
    args = ap.parse_args()
    if args.cmd == "settings":
        print("\n".join(settings(proj.Project(args.project))))
    elif args.cmd == "check":
        sys.exit(cmd_check(args))
    else:
        if Path(args.src).resolve() == Path(args.dst).resolve():
            raise SystemExit("write to a new file, not over the render")
        proj.run(finish_cmd(args.src, args.dst, args.duration, args.video))
        print("wrote", args.dst, "- run check on it")


if __name__ == "__main__":
    main()
