"""The project folder the film skills share: project.json, cutlist.md and the files the steps write.

The format is described in references/project-folder.md. Every film skill has an identical copy of this file under
its own name (project_plan.py, project_upscale.py, ...), as each skill is installed on its own; a test keeps them
identical. Standard library only, Pillow is imported only by font().
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

UPSCALE_TAG = "[upscale]"
ZOOM_RE = re.compile(
    r"^(?P<type>punch|push)\s+(?P<z0>\d+(?:\.\d+)?)(?:\s*(?:->|→|>)\s*(?P<z1>\d+(?:\.\d+)?))?"
    r"(?:\s*@\s*(?P<cx>\d?\.\d+|[01])\s*,\s*(?P<cy>\d?\.\d+|[01]))?\s*(?P<note>.*)$"
)
TITLE_RE = re.compile(r"^Title(?: \((?P<kind>opening|closing)\))?:\s*(?P<text>.+)$")


def sec(text: str) -> float:
    """'1:05.5' or '65.5' -> seconds."""
    text = text.strip()
    if ":" in text:
        m, s = text.split(":")
        return int(m) * 60 + float(s)
    return float(text)


def mmss(seconds: float) -> str:
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


@dataclass
class Zoom:
    type: str  # punch (static) or push (start -> end over the whole cut)
    start: float
    end: float
    cx: float | None  # centre of the end window, fractions of the frame, x from left, y from top
    cy: float | None
    note: str = ""


def parse_zoom(text: str) -> Zoom | None:
    """'push 1.0->1.35 @0.58,0.37 singer' / 'punch 1.2 @0.45,0.55' / 'none'; the [upscale] tag is ignored here."""
    text = text.replace(UPSCALE_TAG, "").strip()
    if not text or text.lower() == "none":
        return None
    m = ZOOM_RE.match(text)
    if not m:
        raise ValueError(f"zoom {text!r}: expected 'none', 'punch <z> @cx,cy' or 'push <z0>-><z1> @cx,cy'")
    z0 = float(m["z0"])
    z1 = float(m["z1"]) if m["z1"] else z0
    if m["type"] == "push" and not m["z1"]:
        raise ValueError(f"zoom {text!r}: a push needs start and end, e.g. push 1.0->1.3")
    cx = float(m["cx"]) if m["cx"] else None
    cy = float(m["cy"]) if m["cy"] else None
    return Zoom(m["type"], z0, z1, cx, cy, m["note"].strip())


@dataclass
class Cut:
    chapter: str  # chapter id, the first word of its heading, e.g. "03"
    n: int  # position in the chapter, from 1
    file: str
    tin: float  # source seconds
    tout: float
    what: str
    zoom_text: str

    @property
    def key(self) -> str:
        return f"{self.chapter}.{self.n}"

    @property
    def dur(self) -> float:
        return self.tout - self.tin

    @property
    def upscale(self) -> bool:
        return UPSCALE_TAG in self.zoom_text

    @property
    def zoom(self) -> Zoom | None:
        return parse_zoom(self.zoom_text)


@dataclass
class Chapter:
    id: str
    name: str  # heading without the id and without a trailing "(...)"
    title: str | None = None  # "main | small"
    opening: str | None = None
    closing: str | None = None
    cuts: list[Cut] = field(default_factory=list)


def parse_cutlist(text: str) -> list[Chapter]:
    chapters: list[Chapter] = []
    cur = None
    for line in text.splitlines():
        if line.startswith("## "):
            head = re.sub(r"\s*\(.*\)\s*$", "", line[3:]).strip()
            cid, _, name = head.partition(" ")
            cur = Chapter(cid, name.strip() or cid)
            chapters.append(cur)
            continue
        if cur is None:
            continue
        m = TITLE_RE.match(line.strip())
        if m:
            setattr(cur, m["kind"] or "title", m["text"].strip())
            continue
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) >= 7 and c[0].isdigit():
            cut = Cut(cur.id, int(c[0]), c[1], sec(c[2]), sec(c[3]), c[5], c[6])
            if cut.tout <= cut.tin:
                raise ValueError(f"cut {cut.key}: out {c[3]} is not after in {c[2]}")
            cut.zoom  # noqa: B018 - fail early on a zoom that does not parse
            cur.cuts.append(cut)
    return chapters


def slug(text: str) -> str:
    """A file name for a title: lower case ASCII, umlauts spelled out."""
    text = text.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_") or "title"


def titles(chapters: list[Chapter]) -> list[tuple[str, str, Chapter]]:
    """(kind, text, chapter) in film order: opening, chapter titles, closing."""
    out = [("opening", ch.opening, ch) for ch in chapters if ch.opening][:1]
    out += [("title", ch.title, ch) for ch in chapters if ch.title]
    return out + [("closing", ch.closing, ch) for ch in chapters if ch.closing][:1]


def split_title(text: str) -> tuple[str, str]:
    main, _, small = text.partition("|")
    return main.strip(), small.strip()


class Project:
    """A project folder: project.json, cutlist.md, and what the steps write next to them."""

    def __init__(self, folder: str | Path):
        self.dir = Path(folder).resolve()
        cfg_path = self.dir / "project.json"
        if not cfg_path.exists():
            raise SystemExit(f"{cfg_path} missing: see references/project-folder.md")
        self.cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        media = Path(self.cfg["media"])
        self.media = media if media.is_absolute() else (self.dir / media).resolve()
        self.ext = self.cfg.get("ext", ".mp4")
        self.fps = Fraction(self.cfg.get("fps", "30000/1001"))
        self.width = int(self.cfg.get("width", 1920))
        self.height = int(self.cfg.get("height", 1080))
        self.tc_start = self.cfg.get("tc_start", "01:00:00:00")

    def source(self, name: str) -> Path:
        p = Path(name)
        return self.media / (name if p.suffix else name + self.ext)

    def out(self, *parts: str) -> Path:
        """A folder or file the steps write (upscaled/, music/, titles/, analysis/), created on demand."""
        p = self.dir.joinpath(*parts)
        (p if not p.suffix else p.parent).mkdir(parents=True, exist_ok=True)
        return p

    def chapters_cfg(self) -> dict[str, list[str]]:
        return self.cfg.get("chapters", {})

    def cutlist(self) -> list[Chapter]:
        path = self.dir / "cutlist.md"
        if not path.exists():
            raise SystemExit(f"{path} missing: write it with the film-plan skill first")
        return parse_cutlist(path.read_text(encoding="utf-8"))

    def cuts(self) -> list[Cut]:
        return [c for ch in self.cutlist() for c in ch.cuts]

    def read_json(self, name: str, default=None):
        p = self.dir / name
        if not p.exists():
            if default is not None:
                return default
            raise SystemExit(f"{p} missing: run the step that writes it first (references/project-folder.md)")
        return json.loads(p.read_text(encoding="utf-8"))

    def write_json(self, name: str, data) -> Path:
        p = self.dir / name
        p.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        return p

    def frames(self, seconds: float) -> int:
        return round(Fraction(seconds).limit_denominator(1000) * self.fps)

    def seconds(self, frames: int) -> float:
        return float(frames / self.fps)

    def timecode(self, frames: int) -> str:
        """Non-drop-frame timecode of a timeline frame (0 = tc_start)."""
        return timecode(frames + tc_frames(self.tc_start, self.fps), self.fps)


def nominal(fps: Fraction) -> int:
    return round(fps)


def tc_frames(tc: str, fps: Fraction) -> int:
    h, m, s, f = (int(x) for x in re.split(r"[:;]", tc))
    return ((h * 60 + m) * 60 + s) * nominal(fps) + f


def timecode(frames: int, fps: Fraction) -> str:
    n = nominal(fps)
    f = frames % n
    s = frames // n
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}:{f:02d}"


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        raise RuntimeError(f"{cmd[0]} failed ({r.returncode}): {r.stderr[-800:]}")
    return r


def probe(path: Path) -> dict:
    """Duration, display size (rotation applied), frame rate and audio of a media file."""
    d = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]).stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    out = dict(
        duration=float(d["format"].get("duration", 0)),
        audio=a is not None,
        arate=int(a["sample_rate"]) if a else 0,
        achannels=int(a["channels"]) if a else 0,
        created=d["format"].get("tags", {}).get("creation_time"),
    )
    if v:
        rot = 0
        for sd in v.get("side_data_list", []):
            rot = int(sd.get("rotation", rot))
        w, h = int(v["width"]), int(v["height"])
        if abs(rot) in (90, 270):
            w, h = h, w
        num, den = (int(x) for x in v["r_frame_rate"].split("/"))
        out.update(width=w, height=h, fps=num / den if den else 0.0)
    return out


def grab(path: Path, t: float, vf: str | None = None) -> bytes:
    """One frame as PNG bytes, clamped to the file (a cut's out point may be rounded past the end)."""
    t = max(0.0, min(t, probe(path)["duration"] - 0.25))
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1"]
    cmd += (["-vf", vf] if vf else []) + ["-f", "image2pipe", "-vcodec", "png", "-"]
    return subprocess.run(cmd, capture_output=True, check=True).stdout


FONT_FILES = {
    False: ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf", "Helvetica.ttc", "LiberationSans-Regular.ttf"],
    True: ["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"],
}
FONT_DIRS = [
    "C:/Windows/Fonts",
    "/usr/share/fonts/truetype/dejavu",
    "/usr/share/fonts/truetype/liberation",
    "/Library/Fonts",
    "/System/Library/Fonts",
    "/System/Library/Fonts/Supplemental",
]


def font(size: int, bold: bool = False, path: str | None = None):
    """A TrueType font for labels: the given file, else a common system font, else Pillow's own."""
    from PIL import ImageFont

    for candidate in ([path] if path else []) + [f"{d}/{f}" for f in FONT_FILES[bold] for d in FONT_DIRS]:
        if candidate and Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default(size)
