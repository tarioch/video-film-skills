# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow"]
# ///
"""A colour correction per cut, as ASC-CDL (slope, offset, power per channel, and saturation).

Usage: grades.py --project <folder>
Measures three frames per cut (at 15, 50 and 85 % of it) and applies the rules in references/grading.md:
saturation for every clip, a warm indoor cast pulled 40 % towards neutral, dark clips brightened, flat clips given
contrast; cuts in project.json color.keep get the saturation only. Writes grades.json, analysis/color.md (what was
measured and why) and analysis/grade_check.jpg (before | after for every clip that gets more than saturation).
"""

import argparse
import io

import numpy as np
import project_color as proj
from PIL import Image, ImageDraw

LUMA = np.array([0.2126, 0.7152, 0.0722])
MID = 0.45


def measure(frames: list[np.ndarray]) -> dict:
    """Frames as float RGB 0..1. Cast in 8-bit chroma units like ffmpeg's signalstats (U/V - 128)."""
    px = np.concatenate([f.reshape(-1, 3) for f in frames])
    y = (px * LUMA).sum(1)
    cb = (px[:, 2] - y) / 1.8556
    cr = (px[:, 0] - y) / 1.5748
    p10, p90 = np.percentile(y, [10, 90])
    return dict(
        luma=float(y.mean()),
        low=float(p10),
        high=float(p90),
        u=float(cb.mean() * 224),
        v=float(cr.mean() * 224),
        mid_rgb=px[(y > 0.15) & (y < 0.85)].mean(0).tolist() if px.size else [0.5] * 3,
    )


def decide(m: dict, saturation: float, keep: bool) -> dict:
    g = dict(slope=np.ones(3), offset=np.zeros(3), power=np.ones(3), saturation=saturation, notes=[])
    if keep:
        g["notes"].append("look kept")
        return g
    if m["v"] > 8 and m["u"] < -4:  # warm/orange indoor light; green or blue "casts" are usually the scene
        mid = np.array(m["mid_rgb"])
        g["slope"] *= (mid.mean() / mid) ** 0.4
        g["notes"].append("cooler")
    if m["luma"] < 0.27:
        k = min(0.36 / max(m["luma"], 0.05), 1.35)
        g["slope"] *= k
        g["power"] *= 0.9
        g["notes"].append(f"brighter x{k:.2f}")
    if m["high"] - m["low"] < 0.5:
        g["offset"] += MID * (1 - 1.12)
        g["slope"] *= 1.12
        g["notes"].append("more contrast")
    return g


def apply(img: np.ndarray, g: dict) -> np.ndarray:
    x = np.clip(img * g["slope"] + g["offset"], 0, 1) ** g["power"]
    y = (x * LUMA).sum(-1, keepdims=True)
    return np.clip(y + (x - y) * g["saturation"], 0, 1)


def grab(path, t: float) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(proj.grab(path, t, "scale=480:-2"))).convert("RGB"), np.float32) / 255


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    args = ap.parse_args()
    p = proj.Project(args.project)
    cfg = p.cfg.get("color", {})
    sat, keep = float(cfg.get("saturation", 1.1)), cfg.get("keep", [])
    out, pairs = [], []
    lines = [
        "# Colour per cut",
        "",
        f"Saturation {sat:g} on every clip. Luma 0..1, cast in 8-bit chroma units.",
        "",
        "| Cut | What | Luma | Range | Cast U/V | Grade |",
        "|---|---|---|---|---|---|",
    ]
    for c in p.cuts():
        frames = [grab(p.source(c.file), c.tin + c.dur * k) for k in (0.15, 0.5, 0.85)]
        m = measure(frames)
        g = decide(m, sat, c.key in keep or c.chapter in keep)
        notes = ", ".join(g["notes"]) or "saturation only"
        out.append(
            dict(
                cut=c.key,
                file=c.file,
                slope=" ".join(f"{v:.3f}" for v in g["slope"]),
                offset=" ".join(f"{v:.3f}" for v in g["offset"]),
                power=" ".join(f"{v:.3f}" for v in g["power"]),
                saturation=g["saturation"],
                notes=notes,
            )
        )
        lines.append(
            f"| {c.key} | {c.what[:40]} | {m['luma']:.2f} | {m['low']:.2f}-{m['high']:.2f} | "
            f"{m['u']:+.0f}/{m['v']:+.0f} | {notes} |"
        )
        if g["notes"] and "look kept" not in g["notes"]:
            pairs.append((c, g, frames[1]))
        print(c.key, notes, flush=True)
    p.write_json("grades.json", out)
    p.out("analysis", "color.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    tw, th, cols = 400, 225, 2
    f = proj.font(16, bold=True)
    sheet = Image.new("RGB", (cols * (2 * tw + 30), max(1, (len(pairs) + cols - 1) // cols) * (th + 30)), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for i, (c, g, frame) in enumerate(pairs):
        x, y = (i % cols) * (2 * tw + 30), (i // cols) * (th + 30)
        for j, im in enumerate((frame, apply(frame, g))):
            sheet.paste(Image.fromarray((im * 255).astype(np.uint8)).resize((tw, th)), (x + j * (tw + 4), y + 26))
        d.text(
            (x + 4, y + 4), f"{c.key} {c.what[:30]} | before / after: {', '.join(g['notes'])}", fill="yellow", font=f
        )
    sheet.save(p.out("analysis", "grade_check.jpg"), quality=88)
    print(f"wrote grades.json; {len(pairs)} clips with more than saturation, see analysis/grade_check.jpg")


if __name__ == "__main__":
    main()
