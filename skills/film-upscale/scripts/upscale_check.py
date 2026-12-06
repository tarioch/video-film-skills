# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow"]
# ///
"""Check the upscaled clips: are they in sync with the source, and does the zoomed window look better?

Usage: upscale_check.py --project <folder>
For each clip in upscaled/index.json: the frame offset against the source (0 is right; another value means the
clip is shifted and has to be made again), and analysis/upscale_check.jpg with the end-zoom window of the middle
frame, from the source (left) and from the upscaled clip (right).
"""

import argparse
import io

import numpy as np
import project_upscale as proj
from PIL import Image, ImageDraw


def frame(path, t: float, vf: str) -> Image.Image:
    return Image.open(io.BytesIO(proj.grab(path, t, vf))).convert("RGB")


def crop_filter(w: int, h: int, zoom: float, cx: float, cy: float) -> str:
    """ffmpeg filter for the zoom window around (cx, cy), scaled to 640x360."""
    k = 1 / zoom
    return f"crop={int(w * k)}:{int(h * k)}:{int(w * (cx - k / 2))}:{int(h * (cy - k / 2))},scale=640:360:flags=lanczos"


def best_offset(errors: dict[int, float]) -> int:
    return min(errors, key=errors.get)


def verdict(offset: int) -> str:
    if offset == 0:
        return ""
    if abs(offset) == 1:  # seeking in a variable frame rate phone file can land one frame apart
        return "  <- check by eye: play source and clip side by side"
    return "  <- out of sync, make it again"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    args = ap.parse_args()
    p = proj.Project(args.project)
    index = p.read_json("upscaled/index.json")
    zooms = {z["cut"]: z for z in p.read_json("zooms.json", default=[])}
    cuts = [c for c in p.cuts() if c.upscale]
    fd = float(1 / p.fps)
    rows, f = [], proj.font(22, bold=True)
    for c in cuts:
        e = next((e for e in index if e["file"] == c.file and e["start"] <= c.tin and e["end"] >= c.tout), None)
        if not e:
            print(f"{c.key}: not upscaled yet")
            continue
        clip, src = p.dir / "upscaled" / e["clip"], p.source(c.file)
        t = (c.tin + c.tout) / 2
        ref = np.asarray(frame(src, t, "scale=320:180"), np.float32)
        errors = {
            d: float(np.abs(np.asarray(frame(clip, t - e["start"] + d * fd, "scale=320:180"), np.float32) - ref).mean())
            for d in (-2, -1, 0, 1, 2)
        }
        off = best_offset(errors)
        print(f"{c.key} {e['clip']}: offset {off} frames{verdict(off)}")
        z = zooms.get(c.key)
        zz, cx, cy = (z["end_zoom"], z["cx"], z["cy"]) if z else (1.5, 0.5, 0.5)
        up_info = proj.probe(clip)
        rows.append(
            (
                c.key,
                frame(src, t, crop_filter(p.width, p.height, zz, cx, cy)),
                frame(clip, t - e["start"], crop_filter(up_info["width"], up_info["height"], zz, cx, cy)),
            )
        )
    if not rows:
        return
    out = Image.new("RGB", (1290, len(rows) * 370), (20, 20, 20))
    d = ImageDraw.Draw(out)
    for i, (key, before, after) in enumerate(rows):
        y = i * 370
        out.paste(before, (0, y))
        out.paste(after, (650, y))
        for x, label in ((0, f"{key} source"), (650, f"{key} upscaled")):
            d.rectangle([x, y, x + d.textlength(label, font=f) + 12, y + 30], fill=(0, 0, 0))
            d.text((x + 6, y + 3), label, fill="yellow", font=f)
    path = p.out("analysis", "upscale_check.jpg")
    out.save(path, quality=88)
    print(path)


if __name__ == "__main__":
    main()
