# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow"]
# ///
"""Render the titles of cutlist.md as transparent overlays: ProRes 4444 with alpha, faded in and out.

Usage: titles.py --project <folder>
Opening and closing title: large and centred, a small spaced line under a short rule. Chapter titles: lower left,
for the chapter's first clip. A soft shadow keeps them legible on bright footage. Fonts: project.json
titles.font (regular or semibold) and titles.font_light, else a system sans serif.
Writes titles/<name>.mov and .png, and analysis/titles_preview.jpg (each title over a frame of its clip).
"""

import argparse
import io

import project_edit as proj
from PIL import Image, ImageDraw, ImageFilter

FADE = 0.6


def spaced(d, xy, text, font, spacing, fill):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill)
        x += d.textlength(ch, font=font) + spacing


def spaced_len(d, text, font, spacing):
    return sum(d.textlength(ch, font=font) for ch in text) + spacing * max(len(text) - 1, 0)


def render(kind: str, text: str, w: int, h: int, fonts: dict) -> Image.Image:
    main, small = proj.split_title(text)
    s = h / 1080
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    white = (255, 255, 255, 255)
    if kind in ("opening", "closing"):
        f1 = proj.font(int(150 * s), path=fonts.get("font_light"))
        f2 = proj.font(int(58 * s), bold=True, path=fonts.get("font"))
        d.text(((w - d.textlength(main, font=f1)) / 2, 380 * s), main, font=f1, fill=white)
        if small:
            d.rectangle([(w - 80 * s) / 2, 585 * s, (w + 80 * s) / 2, 588 * s], fill=white)
            spaced(d, ((w - spaced_len(d, small, f2, 22 * s)) / 2, 615 * s), small, f2, 22 * s, white)
    else:
        f1 = proj.font(int(76 * s), bold=True, path=fonts.get("font"))
        f2 = proj.font(int(40 * s), path=fonts.get("font_light"))
        x, y = 110 * s, 850 * s
        d.rectangle([x, y - 22 * s, x + 60 * s, y - 18 * s], fill=white)
        d.text((x - 4 * s, y), main, font=f1, fill=white)
        if small:
            spaced(d, (x, y + 96 * s), small, f2, 3 * s, (255, 255, 255, 235))
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shadow.putalpha(img.split()[3].filter(ImageFilter.GaussianBlur(10 * s)).point(lambda v: int(v * 0.75)))
    return Image.alpha_composite(shadow, img)


def durations(p: proj.Project) -> dict[str, float]:
    t = p.cfg.get("timeline", {})
    return dict(opening=float(t.get("title_sec", 5)), closing=float(t.get("end_sec", 6)), title=4.0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    args = ap.parse_args()
    p = proj.Project(args.project)
    fonts = p.cfg.get("titles", {})
    chapters = p.cutlist()
    dur = durations(p)
    previews = []
    for kind, text, ch in proj.titles(chapters):
        name = proj.slug(proj.split_title(text)[0])
        png, mov = p.out("titles", f"{name}.png"), p.out("titles", f"{name}.mov")
        img = render(kind, text, p.width, p.height, fonts)
        img.save(png)
        d = dur[kind]
        proj.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-loop",
                "1",
                "-framerate",
                str(p.fps),
                "-i",
                str(png),
                "-t",
                f"{d}",
                "-vf",
                f"format=yuva444p10le,fade=in:st=0:d={FADE}:alpha=1,fade=out:st={d - FADE}:d={FADE}:alpha=1",
                "-c:v",
                "prores_ks",
                "-profile:v",
                "4444",
                "-pix_fmt",
                "yuva444p10le",
                str(mov),
            ]
        )
        if kind == "title" and ch.cuts:
            c = ch.cuts[0]
            bg = Image.open(io.BytesIO(proj.grab(p.source(c.file), c.tin + 1.5, f"scale={p.width}:{p.height}")))
            bg = bg.convert("RGBA")
        else:
            bg = Image.new("RGBA", (p.width, p.height), (0, 0, 0, 255))
        previews.append(Image.alpha_composite(bg, img).convert("RGB").resize((960, 540)))
        print(f"{mov.name} {d:g}s ({kind})", flush=True)
    if previews:
        sheet = Image.new("RGB", (1920, 540 * ((len(previews) + 1) // 2)), "black")
        for i, im in enumerate(previews):
            sheet.paste(im, ((i % 2) * 960, (i // 2) * 540))
        out = p.out("analysis", "titles_preview.jpg")
        sheet.save(out, quality=88)
        print(out)


if __name__ == "__main__":
    main()
