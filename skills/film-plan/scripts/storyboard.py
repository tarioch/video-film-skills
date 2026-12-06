# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow"]
# ///
"""Storyboard of cutlist.md: one row per cut with four frames from in to out, its source range, film position and
zoom, to review the cut list before anything is built.

Usage: storyboard.py --project <folder> [--chapter <id>]   (default: every chapter)
Writes analysis/storyboard_<id>.jpg per chapter.
"""

import argparse
import io

import project_plan as proj
from PIL import Image, ImageDraw

TW, TH, LW, N, GAP = 288, 162, 380, 4, 6


def wrap(text: str, width: int = 34) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + len(word) + 1 > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return lines + [cur] if cur else lines


def board(p: proj.Project, ch: proj.Chapter, start: float) -> Image.Image:
    f, fb = proj.font(20), proj.font(22, bold=True)
    img = Image.new("RGB", (LW + N * (TW + GAP), 50 + len(ch.cuts) * (TH + GAP)), (25, 25, 25))
    d = ImageDraw.Draw(img)
    total = sum(c.dur for c in ch.cuts)
    d.text((10, 12), f"{ch.id} {ch.name}  -  {len(ch.cuts)} cuts, {proj.mmss(total)}", fill="white", font=fb)
    acc = start
    for i, c in enumerate(ch.cuts):
        y = 50 + i * (TH + GAP)
        d.text((10, y + 4), f"{c.key}  at {proj.mmss(acc)}", fill="yellow", font=fb)
        d.text((10, y + 32), f"{c.file[-15:]} {c.tin:.1f}-{c.tout:.1f}s ({c.dur:.1f}s)", fill=(200, 200, 200), font=f)
        for k, line in enumerate(wrap(c.what)[:3]):
            d.text((10, y + 58 + k * 22), line, fill="white", font=f)
        if c.zoom_text.strip().lower() != "none":
            d.text((10, y + 128), "zoom: " + c.zoom_text[:40], fill=(120, 200, 255), font=f)
        path = p.source(c.file)
        vf = f"scale={TW}:{TH}:force_original_aspect_ratio=decrease,pad={TW}:{TH}:(ow-iw)/2:(oh-ih)/2"
        for j in range(N):
            t = c.tin + (c.dur - 0.2) * j / (N - 1)
            img.paste(Image.open(io.BytesIO(proj.grab(path, t, vf))).convert("RGB"), (LW + j * (TW + GAP), y))
        acc += c.dur
    return img


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    ap.add_argument("--chapter")
    args = ap.parse_args()
    p = proj.Project(args.project)
    acc = 0.0
    for ch in p.cutlist():
        if not args.chapter or ch.id == args.chapter:
            out = p.out("analysis", f"storyboard_{ch.id}.jpg")
            board(p, ch, acc).save(out, quality=85)
            print(out)
        acc += sum(c.dur for c in ch.cuts)
    print(f"film without titles: {proj.mmss(acc)}")


if __name__ == "__main__":
    main()
