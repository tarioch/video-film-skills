"""Everything to set in Resolve, clip by clip, with timecodes: volume, zoom keyframes, grade, titles, music bed.

Usage: edit_sheet.py --project <folder> [--keyframe-inset 8]
Reads timeline.json (film-plan) and, where they exist, audio.json (film-sound), zooms.json (film-plan),
grades.json (film-color) and titles/ (titles.py). Writes edit_sheet.md. Zooms are given as Resolve Inspector
values (Zoom, Position X/Y in timeline pixels) at two keyframes, --keyframe-inset frames inside the clip (so a
cross-fade does not show the jump). Standard library only.
"""

import argparse
from fractions import Fraction

import project_edit as proj


def position(cx: float, cy: float, zoom: float, width: int, height: int) -> tuple[float, float]:
    """Resolve Position X/Y that puts (cx, cy) (fractions, y from the top) in the centre at this zoom.

    The window is kept inside the frame. Positive Y moves the picture up.
    """
    h = 0.5 / zoom
    cx, cy = min(max(cx, h), 1 - h), min(max(cy, h), 1 - h)
    return round((0.5 - cx) * width * zoom, 2) + 0.0, round((cy - 0.5) * height * zoom, 2) + 0.0  # no -0.0


def zoom_keys(z: dict, dur: int, inset: int, width: int, height: int) -> list[tuple[int, float, float, float]]:
    """[(frame in the clip, zoom, x, y)]: one entry for a punch, start and end keyframes for a push."""
    if z["type"] == "punch" or z["start_zoom"] == z["end_zoom"]:
        return [(0, z["end_zoom"], *position(z["cx"], z["cy"], z["end_zoom"], width, height))]
    inset = min(inset, dur // 4)
    return [
        (inset, z["start_zoom"], *position(z["cx"], z["cy"], z["start_zoom"], width, height)),
        (dur - inset, z["end_zoom"], *position(z["cx"], z["cy"], z["end_zoom"], width, height)),
    ]


def volume(a: dict | None) -> str:
    if not a:
        return "?"
    if a["mode"] == "clip":
        return f"{a['gain_db']:+.1f} dB"
    return "mute" if a["mode"] == "mute" else "no sound"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    ap.add_argument("--keyframe-inset", type=int, default=8)
    args = ap.parse_args()
    p = proj.Project(args.project)
    tl = p.read_json("timeline.json")
    fps = Fraction(tl["fps"])
    audio = p.read_json("audio.json", default={})
    zooms = {z["cut"]: z for z in p.read_json("zooms.json", default=[])}
    grades = {g["cut"]: g for g in p.read_json("grades.json", default=[])}
    chapters = {ch.id: ch for ch in p.cutlist()}
    tc = p.timecode
    lines = [
        f"# Edit sheet: {p.cfg.get('title', '')}",
        "",
        f"Timeline {p.width}x{p.height} at {float(fps):.3f} fps, {tc(0)} to {tc(tl['total'])} "
        f"({proj.mmss(float(tl['total'] / fps))}). Timecodes are record timecodes; enter them in the timecode "
        "field above the timeline to jump there.",
        "",
        "## Tracks",
        "",
        "- V1: the clips (imported from the FCPXML). A1: their sound, volume per clip below.",
        f"- A2: `music/music_bed.wav` at {tc(0)}, volume 0 dB (levels and ducking are in the file).",
        "- V2: the titles below, each at its timecode.",
        "",
    ]
    title_list = proj.titles(list(chapters.values()))
    if title_list:
        first_of = {}
        for c in tl["cuts"]:
            first_of.setdefault(c["cut"].split(".")[0], c)
        lines += ["## Titles", "", "Rendered by titles.py into titles/; place each on V2 at its timecode.", ""]
        for kind, text, ch in title_list:
            at = {"opening": 0, "closing": tl["total"] - tl["end_gap"]}.get(kind)
            if at is None:
                at = first_of[ch.id]["offset"] + round(fps / 2) if ch.id in first_of else 0
            name = proj.slug(proj.split_title(text)[0])
            have = "" if (p.dir / "titles" / f"{name}.mov").exists() else " (not rendered yet)"
            lines.append(f"- {tc(at)}: {kind} `{text}`: titles/{name}.mov{have}")
        lines.append("")
    lines += [
        "## Clips",
        "",
        "| Cut | Start | End | What | Volume | Zoom (frame: zoom, X, Y) | Grade |",
        "|---|---|---|---|---|---|---|",
    ]
    for c in tl["cuts"]:
        z = zooms.get(c["cut"])
        zoom = "-"
        if z:
            keys = zoom_keys(z, c["dur"], args.keyframe_inset, p.width, p.height)
            zoom = "; ".join(
                f"{'@' + str(f) + ': ' if len(keys) > 1 else ''}{zz:g}, {x:g}, {y:g}" for f, zz, x, y in keys
            )
        g = grades.get(c["cut"])
        grade = (
            "-"
            if not g
            else (
                f"sat {g['saturation']:g}"
                if g["notes"] == "saturation only"
                else f"{g['notes']}: slope {g['slope']}, offset {g['offset']}, power {g['power']}, "
                f"sat {g['saturation']:g}"
            )
        )
        what = c["what"][:36] + (" (upscaled)" if c.get("upscaled") else "")
        lines.append(
            f"| {c['cut']} | {tc(c['offset'])} | {tc(c['offset'] + c['dur'])} | {what} | "
            f"{volume(audio.get(c['cut']))} | {zoom} | {grade} |"
        )
    if tl.get("transitions"):
        lines += [
            "",
            "## Cross-fades",
            "",
            "Centred on the cut: " + ", ".join(f"{tc(t)} ({n} fr)" for t, n in tl["transitions"]),
        ]
    out = p.dir / "edit_sheet.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}: {len(tl['cuts'])} clips, {len(zooms)} zooms, {len(grades)} grades")


if __name__ == "__main__":
    main()
