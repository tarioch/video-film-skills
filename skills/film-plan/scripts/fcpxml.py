"""Build the timeline from cutlist.md as FCPXML 1.9, for DaVinci Resolve (File > Import > Timeline).

Usage: fcpxml.py --project <folder> [--name "<timeline name>"]
- Cuts back to back in chapter order at the project's size and frame rate, starting at tc_start.
- [upscale] cuts use the upscaled clip from upscaled/index.json when it exists, else the source.
- An empty slot for the opening and the closing title (if cutlist.md has them), cross-fades between chapters,
  from the opening title into the film and to black before the closing title. Hard cuts inside a chapter.
- A cross-fade needs spare footage beyond the cut: where a file has none, the cut's in/out moves (length kept).
- Markers: chapter name and title on each chapter's first clip, zoom note on every zoomed clip.
- music/music_bed.wav, if it exists, under the whole film.
Writes <name>.fcpxml and timeline.json (references/project-folder.md). Standard library only (plus ffprobe).
"""

import argparse
import re
from fractions import Fraction
from pathlib import Path
from xml.sax.saxutils import quoteattr

import project_plan as proj

DISSOLVE_UID = "FxPlug:4731E73A-8DAC-4113-9A30-AE85B1761265"  # FCP Cross Dissolve, Resolve maps it to its own
DEFAULTS = dict(title_sec=5, end_sec=6, xf_chapter=15, xf_in=15, xf_out=30)


def media_info(path: Path, fps: Fraction) -> dict:
    i = proj.probe(path)
    return dict(
        frames=int(i["duration"] * fps), w=i.get("width", 0), h=i.get("height", 0), arate=i["arate"], ach=i["achannels"]
    )


def pick_media(p: proj.Project, cut: proj.Cut, index: list[dict]) -> tuple[Path, float, bool]:
    """(file to use, source time of its t=0, upscaled?)"""
    if cut.upscale:
        for e in index:
            clip = p.dir / "upscaled" / e["clip"]
            if e["file"] == cut.file and e["start"] <= cut.tin and e["end"] >= cut.tout and clip.exists():
                return clip, e["start"], True
    return p.source(cut.file), 0.0, False


def layout(chapters: list[proj.Chapter], fps: Fraction, info, choose, cfg: dict) -> dict:
    """Place the cuts. info(path) -> media_info, choose(cut) -> pick_media. Pure apart from those two."""
    fr = lambda s: round(Fraction(s).limit_denominator(1000) * fps)  # noqa: E731
    opening = next((ch.opening for ch in chapters if ch.opening), None)
    closing = next((ch.closing for ch in chapters if ch.closing), None)
    gap = fr(cfg["title_sec"]) if opening else 0
    end_gap = fr(cfg["end_sec"]) if closing else 0
    pos, cuts, transitions, moved = gap, [], [], []
    chapters = [ch for ch in chapters if ch.cuts]
    for ci, ch in enumerate(chapters):
        for i, c in enumerate(ch.cuts):
            path, src_off, upscaled = choose(c)
            a = info(path)
            start = fr(c.tin - src_off)
            dur = min(fr(c.tout) - fr(c.tin), a["frames"] - start)
            first, last = i == 0, i == len(ch.cuts) - 1
            fade_in = (cfg["xf_in"] if ci == 0 else cfg["xf_chapter"]) if first and (ci > 0 or gap) else 0
            fade_out = 0
            if last and ci < len(chapters) - 1:
                fade_out = cfg["xf_chapter"]
            elif last and end_gap:
                fade_out = cfg["xf_out"]
            head = fade_in // 2 + 1 if fade_in else 0
            tail = fade_out // 2 + 1 if fade_out else 0
            if start < head:
                moved.append(f"{c.key} +{head - start}f")
                start = head
            if start + dur + tail > a["frames"]:
                d = start + dur + tail - a["frames"]
                moved.append(f"{c.key} -{d}f")
                start -= d
            if start < head:  # too short for both: shorten its end
                moved.append(f"{c.key} shortened {head - start}f")
                dur -= head - start
                start = head
            if fade_in:
                transitions.append([pos, fade_in])
            markers = []
            if first:
                markers.append((start, ch.name + (f" | Title: {ch.title}" if ch.title else "")))
            if c.zoom:
                markers.append((start + 1 if first else start, "zoom: " + c.zoom_text))
            cuts.append(
                dict(
                    cut=c.key,
                    chapter=f"{ch.id} {ch.name}",
                    file=c.file,
                    what=c.what,
                    media=str(path),
                    upscaled=upscaled,
                    media_in=start,
                    tin=round(float(start / fps) + src_off, 3),
                    offset=pos,
                    dur=dur,
                    markers=markers,
                    info=a,
                )
            )
            pos += dur
    film_end = pos
    if end_gap:
        transitions.append([film_end, cfg["xf_out"]])
    return dict(
        opening=opening,
        closing=closing,
        title_gap=gap,
        end_gap=end_gap,
        film_end=film_end,
        total=film_end + end_gap,
        cuts=cuts,
        transitions=transitions,
        moved=moved,
    )


def to_xml(lay: dict, p: proj.Project, name: str, bed: Path | None, bed_frames: int) -> str:
    fd = 1 / p.fps
    tc0 = proj.tc_frames(p.tc_start, p.fps)

    def t(frames: int) -> str:
        v = frames * fd
        return f"{v.numerator}/{v.denominator}s" if v.denominator != 1 else f"{v.numerator}s"

    formats = {(p.width, p.height): "f1"}

    def fmt(w, h):
        return formats.setdefault((w, h), f"f{len(formats) + 1}")

    assets = {}
    for c in lay["cuts"]:
        if c["media"] not in assets:
            a = c["info"]
            assets[c["media"]] = dict(id=f"a{len(assets) + 1}", fmt=fmt(a["w"], a["h"]), **a)
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<!DOCTYPE fcpxml>", '<fcpxml version="1.9">', " <resources>"]
    for (w, h), fid in formats.items():
        lines.append(f'  <format id="{fid}" frameDuration="{t(1)}" width="{w}" height="{h}"/>')
    for path, a in assets.items():
        aud = (
            f' hasAudio="1" audioSources="1" audioChannels="{a["ach"]}" audioRate="{a["arate"]}"'
            if a["arate"]
            else ' hasAudio="0"'
        )
        lines += [
            f'  <asset id="{a["id"]}" name={quoteattr(Path(path).stem)} start="0s" duration="{t(a["frames"])}" '
            f'hasVideo="1" format="{a["fmt"]}"{aud}>',
            f'   <media-rep kind="original-media" src={quoteattr(Path(path).resolve().as_uri())}/>',
            "  </asset>",
        ]
    lines.append(f'  <effect id="x1" name="Cross Dissolve" uid="{DISSOLVE_UID}"/>')
    if bed_frames:
        lines += [
            f'  <asset id="m1" name="music_bed" start="0s" duration="{t(bed_frames)}" hasAudio="1" '
            'audioSources="1" audioChannels="2" audioRate="48000">',
            f'   <media-rep kind="original-media" src={quoteattr(bed.resolve().as_uri())}/>',
            "  </asset>",
        ]
    title = p.cfg.get("title", name)
    lines += [
        " </resources>",
        " <library>",
        f"  <event name={quoteattr(title)}>",
        f"   <project name={quoteattr(name)}>",
        f'    <sequence format="f1" duration="{t(lay["total"])}" tcStart="{t(tc0)}" tcFormat="NDF" '
        'audioLayout="stereo" audioRate="48k">',
        "     <spine>",
    ]

    def bed_clip(offset):  # a connected clip: offset is in the parent's own time
        return (
            f'       <asset-clip ref="m1" name="music_bed" lane="-1" offset="{t(offset)}" start="0s" '
            f'duration="{t(min(bed_frames, lay["total"]))}" audioRole="music"/>'
        )

    if lay["title_gap"]:
        lines.append(
            f'      <gap name="Opening title" offset="{t(tc0)}" start="{t(tc0)}" duration="{t(lay["title_gap"])}">'
        )
        lines.append(
            f'       <marker start="{t(tc0)}" duration="{t(1)}" value={quoteattr("Opening title: " + lay["opening"])}/>'
        )
        if bed_frames:
            lines.append(bed_clip(tc0))
        lines.append("      </gap>")
    trans = {pos: n for pos, n in lay["transitions"]}

    def transition(pos):
        if pos in trans:
            lines.append(
                f'      <transition name="Cross Dissolve" offset="{t(tc0 + pos - trans[pos] // 2)}" '
                f'duration="{t(trans[pos])}"><filter-video ref="x1" name="Cross Dissolve"/></transition>'
            )

    for k, c in enumerate(lay["cuts"]):
        transition(c["offset"])
        a = assets[c["media"]]
        label = f"{c['cut']} {c['what']}"
        lines.append(
            f'      <asset-clip ref="{a["id"]}" name={quoteattr(label)} offset="{t(tc0 + c["offset"])}" '
            f'start="{t(c["media_in"])}" duration="{t(c["dur"])}" format="{a["fmt"]}" tcFormat="NDF">'
        )
        if k == 0 and bed_frames and not lay["title_gap"]:
            lines.append(bed_clip(c["media_in"]))
        for ms, val in c["markers"]:
            lines.append(f'       <marker start="{t(ms)}" duration="{t(1)}" value={quoteattr(val)}/>')
        lines.append("      </asset-clip>")
    if lay["end_gap"]:
        transition(lay["film_end"])
        lines.append(
            f'      <gap name="Closing title" offset="{t(tc0 + lay["film_end"])}" start="{t(tc0)}" '
            f'duration="{t(lay["end_gap"])}">'
        )
        lines.append(
            f'       <marker start="{t(tc0)}" duration="{t(1)}" value={quoteattr("Closing title: " + lay["closing"])}/>'
        )
        lines.append("      </gap>")
    lines += ["     </spine>", "    </sequence>", "   </project>", "  </event>", " </library>", "</fcpxml>"]
    return "\n".join(lines) + "\n"


def timeline_json(lay: dict, p: proj.Project) -> dict:
    keep = ("cut", "chapter", "file", "what", "media", "upscaled", "media_in", "tin", "offset", "dur")
    return dict(
        fps=str(p.fps),
        tc_start=p.tc_start,
        title_gap=lay["title_gap"],
        end_gap=lay["end_gap"],
        total=lay["total"],
        transitions=lay["transitions"],
        cuts=[{k: c[k] for k in keep} for c in lay["cuts"]],
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    ap.add_argument("--name", help="timeline name (default: the project title)")
    args = ap.parse_args()
    p = proj.Project(args.project)
    cfg = {**DEFAULTS, **p.cfg.get("timeline", {})}
    index = p.read_json("upscaled/index.json", default=[])
    cache: dict[Path, dict] = {}

    def info(path):
        if path not in cache:
            cache[path] = media_info(path, p.fps)
        return cache[path]

    lay = layout(p.cutlist(), p.fps, info, lambda c: pick_media(p, c, index), cfg)
    bed = p.dir / "music" / "music_bed.wav"
    bed_frames = int(proj.probe(bed)["duration"] * p.fps) if bed.exists() else 0
    if bed_frames and abs(bed_frames - lay["total"]) > 1:
        print(f"WARNING: music bed is {bed_frames} frames, the timeline {lay['total']}: run musicbed.py again")
    name = args.name or p.cfg.get("title", "Film")
    out = p.dir / (re.sub(r"[^\w\- ]+", "_", name).strip() + ".fcpxml")
    out.write_text(to_xml(lay, p, name, bed, bed_frames), encoding="utf-8")
    p.write_json("timeline.json", timeline_json(lay, p))
    n_up = sum(c["upscaled"] for c in lay["cuts"])
    print(
        f"{out.name}: {len(lay['cuts'])} clips, {proj.mmss(p.seconds(lay['total']))}, ends at "
        f"{p.timecode(lay['total'])}, {n_up} upscaled clips, {len(lay['transitions'])} cross-fades"
    )
    if lay["moved"]:
        print("in/out moved to make room for a cross-fade (length kept):", ", ".join(lay["moved"]))


if __name__ == "__main__":
    main()
