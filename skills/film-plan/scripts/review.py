# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow"]
# ///
"""Review the footage of one chapter: an overview row per file, a contact sheet, loudness profile and scene cuts.

Usage: review.py --project <folder> --chapter <id> [--step <s>] [--frames 8]
Writes analysis/<id>/overview.jpg (one row of evenly spaced frames per file), analysis/<id>/<file>_sheet.jpg
(a frame every --step seconds, labelled with its source time) and analysis/<id>/summary.md (length, size,
loudness per 2 s as a bar, loud passages, scene changes). Look at the images before choosing cuts.
"""

import argparse
import io
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import project_plan as proj
from PIL import Image, ImageDraw


def chapter_files(p: proj.Project, cid: str) -> tuple[str, list[str]]:
    for name, files in p.chapters_cfg().items():
        if name.split()[0] == cid or name == cid:
            return name, files
    raise SystemExit(f"chapter {cid!r} not in project.json chapters ({', '.join(p.chapters_cfg())})")


def contact_sheet(path: Path, step: float, out: Path, cols: int = 6, tw: int = 320) -> int:
    label_font = proj.font(22)
    with tempfile.TemporaryDirectory() as td:
        proj.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(path),
                "-vf",
                f"fps=1/{step},scale={tw}:-2",
                "-q:v",
                "4",
                f"{td}/f_%04d.jpg",
            ]
        )
        frames = sorted(Path(td).glob("f_*.jpg"))
        if not frames:
            return 0
        imgs = [Image.open(f).convert("RGB") for f in frames]
    th = max(i.height for i in imgs)
    sheet = Image.new("RGB", (cols * tw, (len(imgs) + cols - 1) // cols * th), "black")
    d = ImageDraw.Draw(sheet)
    for k, im in enumerate(imgs):
        x, y = (k % cols) * tw, (k // cols) * th
        sheet.paste(im, (x, y))
        d.rectangle([x, y, x + 78, y + 26], fill="black")
        d.text((x + 4, y + 2), proj.mmss(k * step + step / 2), fill="yellow", font=label_font)  # fps samples mid-step
    sheet.save(out, quality=80)
    return len(imgs)


def loudness(path: Path, win: float = 0.5) -> list[float]:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
        capture_output=True,
    ).stdout
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768
    n = int(8000 * win)
    if len(a) < n:
        return []
    a = a[: len(a) // n * n].reshape(-1, n)
    return (20 * np.log10(np.sqrt((a**2).mean(axis=1)) + 1e-9)).round(1).tolist()


def describe_loudness(db: list[float], win: float = 0.5) -> tuple[str, str]:
    """A bar of the mean level per 2 s, and the loud passages."""
    if not db:
        return "no sound", ""
    arr = np.array(db)
    per = int(2 / win)
    chunks = [arr[i : i + per].mean() for i in range(0, len(arr), per)]
    lo, hi = np.percentile(arr, 10), np.percentile(arr, 95)
    bars = " .:-=+*#%@"
    bar = "".join(bars[int(np.clip((c - lo) / max(hi - lo, 1) * 9, 0, 9))] for c in chunks)
    ranges: list[list[float]] = []
    for i, v in enumerate(arr):
        if v > hi - 1:
            t = i * win
            if ranges and t - ranges[-1][1] <= 1.0:
                ranges[-1][1] = t + win
            else:
                ranges.append([t, t + win])
    loud = ", ".join(f"{s:.1f}-{e:.1f}s" for s, e in ranges[:12])
    return bar, f"median {np.median(arr):.0f} dB, loud: {loud}"


def scenes(path: Path, threshold: float = 0.3) -> list[float]:
    r = proj.run(
        [
            "ffmpeg",
            "-i",
            str(path),
            "-vf",
            f"scale=320:-2,select='gt(scene,{threshold})',showinfo",
            "-an",
            "-f",
            "null",
            "-",
        ],
        check=False,
    )
    return [round(float(m), 1) for m in re.findall(r"pts_time:([\d.]+)", r.stderr)]


def overview(p: proj.Project, files: list[str], n: int, out: Path, tw: int = 240, th: int = 135) -> None:
    f_label = proj.font(18, bold=True)
    img = Image.new("RGB", (tw * n + 200, len(files) * (th + 4)), "black")
    d = ImageDraw.Draw(img)
    for r, name in enumerate(files):
        path = p.source(name)
        dur = proj.probe(path)["duration"]
        y = r * (th + 4)
        d.text((4, y + 4), name[-15:], fill="yellow", font=f_label)
        d.text((4, y + 28), f"{dur:.0f}s", fill="white", font=f_label)
        for j in range(n):
            t = dur * (j + 0.5) / n
            vf = f"scale={tw}:{th}:force_original_aspect_ratio=decrease,pad={tw}:{th}:(ow-iw)/2:(oh-ih)/2"
            img.paste(Image.open(io.BytesIO(proj.grab(path, t, vf))), (200 + j * tw, y))
            d.text((202 + j * tw, y + 2), f"{t:.0f}", fill="yellow", font=f_label)
    img.save(out, quality=85)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    ap.add_argument("--chapter", required=True, help="chapter id from project.json, e.g. 03")
    ap.add_argument("--step", type=float, default=0, help="seconds between sheet frames (default by length)")
    ap.add_argument("--frames", type=int, default=8, help="frames per file in the overview")
    args = ap.parse_args()
    p = proj.Project(args.project)
    name, files = chapter_files(p, args.chapter)
    outdir = p.out("analysis", args.chapter)
    overview(p, files, args.frames, outdir / "overview.jpg")
    lines = [f"# {name}", "", "Overview: overview.jpg", ""]
    for f in files:
        path = p.source(f)
        info = proj.probe(path)
        step = args.step or (1.0 if info["duration"] < 20 else 2.0 if info["duration"] < 90 else 4.0)
        n = contact_sheet(path, step, outdir / f"{f}_sheet.jpg")
        bar, loud = describe_loudness(loudness(path) if info["audio"] else [])
        cuts = scenes(path)
        orient = "portrait" if info.get("height", 0) > info.get("width", 0) else "landscape"
        lines += [
            f"## {f}",
            f"- {info['duration']:.1f}s, {info.get('width')}x{info.get('height')} {orient}, "
            f"{info.get('fps', 0):.2f} fps, sound: {'yes' if info['audio'] else 'no'}",
            f"- sheet: {f}_sheet.jpg ({n} frames, every {step:g}s)",
            f"- loudness per 2s: `{bar}`",
            f"- {loud}",
            f"- scene changes: {cuts if cuts else 'none (one continuous shot)'}",
            "",
        ]
        print(f, "done", flush=True)
    (outdir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("wrote", outdir / "summary.md")


if __name__ == "__main__":
    main()
