# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow"]
# ///
"""Zoom plan from the Zoom column of cutlist.md.

Usage: zooms.py --project <folder> --grid   frames (in, middle, out) of every cut with a zoom, with a 10 % grid,
                                            to pick the centre: analysis/zoomgrid_<n>.jpg
       zooms.py --project <folder>          zooms.json and analysis/zoom_check.jpg: the last frame with the end
                                            window drawn in, next to what the window shows
The centre is moved inside the frame where the end window would leave it.
"""

import argparse
import io

import project_plan as proj
from PIL import Image, ImageDraw


def clamp_centre(cx: float, cy: float, zoom: float) -> tuple[float, float]:
    """Keep the window (1/zoom of the frame) inside the frame."""
    h = 0.5 / zoom
    return round(min(max(cx, h), 1 - h), 3), round(min(max(cy, h), 1 - h), 3)


def zoomed(p: proj.Project) -> list[proj.Cut]:
    return [c for c in p.cuts() if c.zoom]


def plan(cuts: list[proj.Cut]) -> list[dict]:
    rows, missing = [], []
    for c in cuts:
        z = c.zoom
        if z.cx is None:
            missing.append(c.key)
            continue
        cx, cy = clamp_centre(z.cx, z.cy, max(z.start, z.end))
        rows.append(
            dict(
                cut=c.key,
                file=c.file,
                type=z.type,
                start_zoom=z.start,
                end_zoom=z.end,
                cx=cx,
                cy=cy,
                upscaled=c.upscale,
                note=z.note,
            )
        )
    if missing:
        raise SystemExit(f"no centre (@cx,cy) for {', '.join(missing)}: run with --grid and add it to cutlist.md")
    return rows


def grid_frame(path, t: float, w: int = 560, h: int = 315) -> Image.Image:
    im = Image.open(io.BytesIO(proj.grab(path, t, f"scale={w}:{h}"))).convert("RGB")
    d = ImageDraw.Draw(im)
    f = proj.font(18, bold=True)
    for k in range(1, 10):
        col = (255, 255, 0) if k == 5 else (255, 255, 255)
        d.line([(w * k / 10, 0), (w * k / 10, h)], fill=col)
        d.line([(0, h * k / 10), (w, h * k / 10)], fill=col)
        d.text((w * k / 10 + 2, 2), str(k), fill="cyan", font=f)
        d.text((2, h * k / 10 + 1), str(k), fill="cyan", font=f)
    return im


def grids(p: proj.Project, per_sheet: int = 8) -> None:
    cuts, w, h = zoomed(p), 560, 315
    f = proj.font(18, bold=True)
    for part in range(0, len(cuts), per_sheet):
        sub = cuts[part : part + per_sheet]
        out = Image.new("RGB", (3 * w + 20, len(sub) * (h + 30)), (20, 20, 20))
        d = ImageDraw.Draw(out)
        for i, c in enumerate(sub):
            y = i * (h + 30)
            d.text(
                (4, y + 4),
                f"{c.key}  {c.file[-15:]}  {c.tin:.0f}-{c.tout:.0f}s  {c.zoom_text[:90]}",
                fill="yellow",
                font=f,
            )
            for j, t in enumerate((c.tin + 0.1, (c.tin + c.tout) / 2, c.tout - 0.15)):
                out.paste(grid_frame(p.source(c.file), t, w, h), (j * (w + 10), y + 26))
        path = p.out("analysis", f"zoomgrid_{part // per_sheet + 1}.jpg")
        out.save(path, quality=85)
        print(path)
    print(len(cuts), "cuts with a zoom")


def check_sheet(p: proj.Project, rows: list[dict]) -> None:
    cuts = {c.key: c for c in p.cuts()}
    tw, th = 640, 360
    f = proj.font(20, bold=True)
    sheet = Image.new("RGB", (2 * tw + 10, max(1, len(rows)) * (th + 6)), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for i, r in enumerate(rows):
        c = cuts[r["cut"]]
        im = Image.open(io.BytesIO(proj.grab(p.source(c.file), c.tout - 0.2))).convert("RGB")
        w, h = im.size
        z = max(r["start_zoom"], r["end_zoom"])
        x0, y0 = (r["cx"] - 0.5 / z) * w, (r["cy"] - 0.5 / z) * h
        box = (x0, y0, x0 + w / z, y0 + h / z)
        crop = im.crop(tuple(int(v) for v in box)).resize((tw, th))
        ImageDraw.Draw(im).rectangle(box, outline=(0, 255, 0), width=8)
        y = i * (th + 6)
        sheet.paste(im.resize((tw, th)), (0, y))
        sheet.paste(crop, (tw + 10, y))
        label = f"{r['cut']} {r['type']} {r['start_zoom']}->{r['end_zoom']}  {r['note']}"
        d.rectangle([0, y, d.textlength(label, font=f) + 12, y + 28], fill=(0, 0, 0))
        d.text((6, y + 3), label, fill="yellow", font=f)
    out = p.out("analysis", "zoom_check.jpg")
    sheet.save(out, quality=85)
    print(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    ap.add_argument("--grid", action="store_true")
    args = ap.parse_args()
    p = proj.Project(args.project)
    if args.grid:
        grids(p)
        return
    rows = plan(zoomed(p))
    p.write_json("zooms.json", rows)
    check_sheet(p, rows)
    print(len(rows), "zooms written to zooms.json")


if __name__ == "__main__":
    main()
