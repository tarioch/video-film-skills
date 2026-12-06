"""Measure the sound of every cut (EBU R128 loudness and peak) and set its gain to a common level.

Usage: loudness.py --project <folder>
Writes audio.json (per cut: lufs, peak, gain_db, mode) and analysis/audio.md (the same as a table). Cuts listed in
project.json sound.mute_clip get mode "mute" (the music bed carries them), files without sound "none". Gains are
capped at +-15 dB: louder peaks are the limiter's job on the final mix, not a reason to turn a clip down.
Standard library only (plus ffmpeg).
"""

import argparse
import re

import project_sound as proj

MAX_GAIN = 15.0
USE = {"clip": "clip sound", "mute": "muted, music", "none": "no sound, music"}


def matches(cut: proj.Cut, entries: list[str]) -> bool:
    """An entry is a chapter id ("02") or a cut ("02.3")."""
    return cut.chapter in entries or cut.key in entries


def parse_ebur128(stderr: str) -> tuple[float | None, float | None]:
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", stderr)
    pk = re.findall(r"Peak:\s+([-+]?[\d.]+|-inf) dBFS", stderr)
    lufs = float(i[-1]) if i else None
    peak = float(pk[-1]) if pk and pk[-1] != "-inf" else None
    return (lufs if lufs is not None and lufs > -70 else None), peak


def gain(lufs: float, target: float) -> float:
    return round(max(-MAX_GAIN, min(MAX_GAIN, target - lufs)), 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    args = ap.parse_args()
    p = proj.Project(args.project)
    cfg = p.cfg.get("sound", {})
    target = float(cfg.get("clip_lufs", -18))
    mute = cfg.get("mute_clip", [])
    result, lines, chapter = (
        {},
        ["# Sound per cut", "", f"Target {target:.0f} LUFS, gain capped at +-{MAX_GAIN:.0f} dB.", ""],
        None,
    )
    for c in p.cuts():
        src = p.source(c.file)
        lufs = peak = None
        if proj.probe(src)["audio"]:
            r = proj.run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-ss",
                    f"{c.tin}",
                    "-t",
                    f"{c.dur}",
                    "-i",
                    str(src),
                    "-vn",
                    "-af",
                    "ebur128=peak=true",
                    "-f",
                    "null",
                    "-",
                ],
                check=False,
            )
            lufs, peak = parse_ebur128(r.stderr)
        mode = "none" if lufs is None else "mute" if matches(c, mute) else "clip"
        g = gain(lufs, target) if lufs is not None else None
        result[c.key] = dict(lufs=lufs, peak=peak, gain_db=g, mode=mode)
        if c.chapter != chapter:
            chapter = c.chapter
            lines += [
                "",
                f"## {chapter}",
                "",
                "| Cut | What | Loudness | Peak | Gain | Use |",
                "|---|---|---|---|---|---|",
            ]
        lines.append(
            f"| {c.key} | {c.what[:40]} | {'-' if lufs is None else f'{lufs:.1f} LUFS'} | "
            f"{'-' if peak is None else f'{peak:.1f} dB'} | {'-' if g is None else f'{g:+.1f} dB'} | "
            f"{USE[mode]} |"
        )
        print(c.key, mode, "" if lufs is None else f"{lufs:.1f} LUFS -> {g:+.1f} dB", flush=True)
    p.write_json("audio.json", result)
    p.out("analysis", "audio.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote audio.json and analysis/audio.md")


if __name__ == "__main__":
    main()
