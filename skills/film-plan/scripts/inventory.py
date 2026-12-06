"""List the source footage: duration, size, orientation, frame rate, sound and recording time of every file.

Usage: inventory.py --project <folder> [--gap-days 2]
Writes analysis/inventory.md, sorted by recording time, with a break wherever more than --gap-days lie between two
files: a starting point for the chapters in project.json. Standard library only (plus ffprobe).
"""

import argparse
import re
from datetime import datetime, timedelta
from pathlib import Path

import project_plan as proj

NAME_TIME = re.compile(r"(20\d{2})[-_]?(\d{2})[-_]?(\d{2})[-_ T]?(\d{2})[-_.]?(\d{2})[-_.]?(\d{2})")


def recorded(path: Path, info: dict) -> datetime | None:
    """Recording time from the file name (phones write it there), else from the container's creation_time."""
    m = NAME_TIME.search(path.stem)
    if m:
        try:
            return datetime(*(int(x) for x in m.groups()))
        except ValueError:
            pass
    if info.get("created"):
        try:
            return datetime.fromisoformat(info["created"].replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            return None
    return None


def groups(rows: list[tuple[Path, dict, datetime | None]], gap_days: float) -> list[list]:
    out: list[list] = []
    last = None
    for row in rows:
        t = row[2]
        if not out or (t and last and t - last > timedelta(days=gap_days)):
            out.append([])
        out[-1].append(row)
        last = t or last
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    ap.add_argument("--gap-days", type=float, default=2.0)
    args = ap.parse_args()
    p = proj.Project(args.project)
    files = sorted(f for f in p.media.iterdir() if f.suffix.lower() == p.ext.lower())
    if not files:
        raise SystemExit(f"no {p.ext} files in {p.media}")
    rows = []
    for f in files:
        info = proj.probe(f)
        rows.append((f, info, recorded(f, info)))
    rows.sort(key=lambda r: (r[2] is None, r[2] or datetime.min, r[0].name))
    total = sum(r[1]["duration"] for r in rows)
    lines = [f"# Footage in {p.media.name}", "", f"{len(rows)} files, {proj.mmss(total)} in total.", ""]
    for k, grp in enumerate(groups(rows, args.gap_days), 1):
        first = grp[0][2]
        lines += [
            f"## Group {k}: {first:%d.%m.%Y}" if first else f"## Group {k}: unknown date",
            "",
            "| File | Recorded | Length | Size | fps | Sound |",
            "|---|---|---|---|---|---|",
        ]
        for f, info, t in grp:
            size = f"{info.get('width', '?')}x{info.get('height', '?')}"
            if info.get("height", 0) > info.get("width", 0):
                size += " portrait"
            lines.append(
                f"| {f.stem} | {t:%d.%m. %H:%M} | {proj.mmss(info['duration'])} | {size} | "
                f"{info.get('fps', 0):.2f} | {'yes' if info['audio'] else 'no'} |"
                if t
                else f"| {f.stem} | ? | {proj.mmss(info['duration'])} | {size} | {info.get('fps', 0):.2f} | "
                f"{'yes' if info['audio'] else 'no'} |"
            )
        lines.append("")
    out = p.out("analysis", "inventory.md")
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(rows)} files, {proj.mmss(total)}; wrote {out}")


if __name__ == "__main__":
    main()
