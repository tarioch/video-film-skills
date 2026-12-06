# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy"]
# ///
"""Build one music bed for the whole film, aligned to timeline.json, as a single audio file for its own track.

Usage: musicbed.py --project <folder>
- One music track per part (project.json sound.music), normalised to the clips' loudness, faded in and out.
- The bed sits bed_db under clips with sound and ducks (up to duck_db) where their sound is active; it plays at
  loud_db under the opening and closing title and under clips that are muted or have no sound; it is silent under
  sound.mute_bed (clips with their own music or singing).
- The opening title's music fades out over the first 1.5 s of the film.
Writes music/music_bed.wav (24 bit, starts at the timeline start) and analysis/preview_mix.m4a (clips at their
gains with the bed, for listening). Needs timeline.json (film-plan) and audio.json (loudness.py).
"""

import argparse
import re
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np
import project_sound as proj

SR = 48000
BLOCK = SR // 100  # level resolution: 10 ms
DEFAULTS = dict(clip_lufs=-18.0, bed_db=-11.0, loud_db=0.0, duck_db=-7.0)
SILENT = -120.0


def in_list(key: str, entries: list[str]) -> bool:
    return key in entries or key.split(".")[0] in entries


def parts(tl: dict, music: list[dict], fps: Fraction) -> list[tuple[int, int, str]]:
    """(first frame, end frame, track) per music part; the last part runs to the end of the timeline."""
    first, last = {}, {}
    for c in tl["cuts"]:
        ch = c["cut"].split(".")[0]
        first.setdefault(ch, c)
        last[ch] = c
    out = []
    for k, m in enumerate(music):
        if m["from"] == "title":
            t0, t1 = 0, tl["title_gap"] + round(Fraction(3, 2) * fps)
        else:
            to = m.get("to", m["from"])
            if m["from"] not in first or to not in last:
                raise SystemExit(f"music part {m['from']}-{to}: no such chapter in timeline.json")
            t0, t1 = first[m["from"]]["offset"], last[to]["offset"] + last[to]["dur"]
        if k == len(music) - 1:
            t1 = tl["total"]
        out.append((t0, t1, m["track"]))
    return out


def plan_levels(tl: dict, audio: dict, cfg: dict, fps: Fraction) -> np.ndarray:
    """The bed's level in dB per 10 ms block, before smoothing and ducking."""
    blk = lambda frames: int(float(frames / fps) * 100)  # noqa: E731
    level = np.full(blk(tl["total"]) + 100, SILENT)
    for t0, t1, _ in parts(tl, cfg["music"], fps):
        level[blk(t0) : blk(t1)] = np.maximum(level[blk(t0) : blk(t1)], cfg["bed_db"])
    level[: blk(tl["title_gap"])] = cfg["loud_db"]
    if tl.get("end_gap"):
        level[blk(tl["total"] - tl["end_gap"]) :] = cfg["loud_db"]
    mute_bed = cfg.get("mute_bed", [])
    for c in tl["cuts"]:
        i0, i1 = blk(c["offset"]), blk(c["offset"] + c["dur"])
        if in_list(c["cut"], mute_bed):
            level[i0:i1] = SILENT
        elif audio.get(c["cut"], {}).get("mode") != "clip" and level[i0] > SILENT + 20:
            level[i0:i1] = cfg["loud_db"]  # muted or no sound: the music carries it
    if tl["title_gap"]:
        g0 = blk(tl["title_gap"])
        level[g0 : g0 + 150] = np.maximum(level[g0 : g0 + 150], cfg["bed_db"])  # title music fades out over 1.5 s
    return level


def smooth(x: np.ndarray, tau_blocks: float) -> np.ndarray:
    y, a, v = np.empty_like(x), 1.0 / max(tau_blocks, 1), x[0]
    for i, s in enumerate(x):
        v += (s - v) * a
        y[i] = v
    return y


def duck_amount(dialog_db: np.ndarray) -> np.ndarray:
    """0..1 per block from the clips' level: attack about 80 ms, release about 600 ms."""
    target = np.clip((dialog_db + 45) / 15, 0, 1)
    out, v = np.empty_like(target), 0.0
    for i, x in enumerate(target):
        v += (x - v) * (1 / 8 if x > v else 1 / 60)
        out[i] = v
    return out


def decode(path: Path, ss: float | None = None, t: float | None = None) -> np.ndarray:
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", f"{ss:.3f}"] if ss is not None else []) + ["-i", str(path)]
    cmd += (["-t", f"{t:.3f}"] if t is not None else []) + ["-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
    a = np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.float32)
    return a.reshape(-1, 2) if a.size else np.zeros((0, 2), np.float32)


def integrated_lufs(path: Path) -> float:
    r = proj.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vn", "-af", "ebur128", "-f", "null", "-"], check=False)
    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    if not found:
        raise SystemExit(f"cannot measure {path}: {r.stderr[-300:]}")
    return float(found[-1])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    args = ap.parse_args()
    p = proj.Project(args.project)
    cfg = {**DEFAULTS, **p.cfg.get("sound", {})}
    if not cfg.get("music"):
        raise SystemExit("no music parts in project.json sound.music")
    tl, audio = p.read_json("timeline.json"), p.read_json("audio.json")
    fps = Fraction(tl["fps"])
    S = lambda frames: int(round(float(frames / fps) * SR))  # noqa: E731
    n = S(tl["total"]) + SR

    # the clips' own sound at its planned gain: reference for ducking and the preview mix
    dialog = np.zeros((n, 2), np.float32)
    for c in tl["cuts"]:
        a = audio.get(c["cut"], {})
        if a.get("mode") != "clip":
            continue
        snd = decode(p.source(c["file"]), c["tin"], float(c["dur"] / fps))
        st = S(c["offset"])
        snd = snd[: n - st] * 10 ** (a["gain_db"] / 20)
        dialog[st : st + len(snd)] += snd

    level = smooth(plan_levels(tl, audio, cfg, fps), 40)
    nb = len(level)
    mono = np.pad(dialog.mean(axis=1), (0, max(0, nb * BLOCK - n)))[: nb * BLOCK]
    dialog_db = 20 * np.log10(np.sqrt((mono.reshape(nb, BLOCK) ** 2).mean(axis=1)) + 1e-9)
    gain_db = level + duck_amount(dialog_db) * cfg["duck_db"]
    gain = np.repeat(10 ** (gain_db / 20), BLOCK)[:n].astype(np.float32)
    gain = np.pad(gain, (0, n - len(gain)))

    music = np.zeros((n, 2), np.float32)
    for t0, t1, track in parts(tl, cfg["music"], fps):
        a = decode(Path(track)) * 10 ** ((cfg["clip_lufs"] - integrated_lufs(Path(track))) / 20)
        length = min(len(a), S(t1) - S(t0))
        a = a[:length].copy()
        fi, fo = min(int(1.5 * SR), length), min(int((2.0 if t0 == 0 else 3.0) * SR), length)
        a[:fi] *= np.linspace(0, 1, fi)[:, None]
        a[length - fo :] *= np.linspace(1, 0, fo)[:, None]
        music[S(t0) : S(t0) + length] += a
        short = (S(t1) - S(t0) - length) / SR
        print(
            f"{Path(track).stem}: {p.timecode(t0)}-{p.timecode(t1)}"
            + (f"  WARNING: the track ends {short:.0f} s early, add a part or a longer track" if short > 1 else "")
        )
    bed = music * gain[:, None]

    total = S(tl["total"])

    def write(arr, path, extra):
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", *extra, str(path)],
            input=arr[:total].astype(np.float32).tobytes(),
            check=True,
        )

    out = p.out("music", "music_bed.wav")
    write(bed, out, ["-c:a", "pcm_s24le"])
    write(
        dialog + bed,
        p.out("analysis", "preview_mix.m4a"),
        ["-af", "alimiter=limit=0.89", "-c:a", "aac", "-b:a", "192k"],
    )
    print(
        f"wrote {out} ({total / SR / 60:.1f} min, place it at {p.tc_start} on its own track) and "
        "analysis/preview_mix.m4a"
    )


if __name__ == "__main__":
    main()
