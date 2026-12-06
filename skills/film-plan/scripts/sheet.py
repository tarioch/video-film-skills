# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow"]
# ///
"""Frames of one stretch of a file, labelled with their source time: to place an in or out point exactly.

Usage: sheet.py --project <folder> --file <name> --from <m:ss> --to <m:ss> [--step 0.5] [--cols 6]
Writes analysis/sheet_<file>_<from>.jpg.
"""

import argparse
import io

import project_plan as proj
from PIL import Image, ImageDraw


def times(t0: float, t1: float, step: float) -> list[float]:
    out, t = [], t0
    while t < t1 - 1e-9:
        out.append(round(t, 3))
        t += step
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    ap.add_argument("--file", required=True)
    ap.add_argument("--from", dest="t0", required=True)
    ap.add_argument("--to", dest="t1", required=True)
    ap.add_argument("--step", type=float, default=0.5)
    ap.add_argument("--cols", type=int, default=6)
    args = ap.parse_args()
    p = proj.Project(args.project)
    path = p.source(args.file)
    ts = times(proj.sec(args.t0), proj.sec(args.t1), args.step)
    w, h = 300, 169
    label = proj.font(18, bold=True)
    sheet = Image.new("RGB", (args.cols * w, (len(ts) + args.cols - 1) // args.cols * h))
    for i, t in enumerate(ts):
        im = Image.open(io.BytesIO(proj.grab(path, t, f"scale={w}:{h}"))).convert("RGB")
        ImageDraw.Draw(im).text((4, 2), proj.mmss(t), fill="yellow", font=label)
        sheet.paste(im, ((i % args.cols) * w, (i // args.cols) * h))
    out = p.out("analysis", f"sheet_{path.stem}_{proj.sec(args.t0):.1f}.jpg")
    sheet.save(out, quality=85)
    print(out)


if __name__ == "__main__":
    main()
