"""Upscale every [upscale] cut of cutlist.md with Real-ESRGAN (ncnn-vulkan, any Vulkan GPU).

Usage: upscale.py --project <folder> [--esrgan <executable>] [--model realesrgan-x4plus] [--dry-run]
One cut at a time: extract the frames (with --handle seconds of spare footage on each side, for cross-fades and
trimming) at half the timeline size, upscale them 4x (twice the timeline size: room for a 2x zoom), encode
H.264 with the source's sound, delete the frames. Writes upscaled/<file>_<start>.mp4 and upscaled/index.json.
Skips clips that exist, so it can be run again after an interruption. Standard library only (plus ffmpeg).
"""

import argparse
import json
import shutil
import time
from pathlib import Path

import project_upscale as proj

SECONDS_PER_FRAME = 1.4  # Real-ESRGAN x4plus at 960x540 on a mid-range GPU; for the estimate only


def todo(p: proj.Project, handle: float) -> list[dict]:
    jobs, seen = [], set()
    for c in p.cuts():
        if not c.upscale:
            continue
        src = p.source(c.file)
        start = round(max(0.0, c.tin - handle), 1)
        end = min(proj.probe(src)["duration"], c.tout + handle)
        clip = f"{Path(c.file).stem}_{start:.1f}.mp4"
        if clip not in seen:
            seen.add(clip)
            jobs.append(dict(cut=c.key, file=c.file, src=src, start=start, end=end, clip=clip))
    return jobs


def replace_when_free(tmp: Path, out: Path, tries: int = 30) -> None:
    """Antivirus or the search indexer may hold a fresh file for a moment."""
    for _ in range(tries):
        try:
            tmp.replace(out)
            return
        except PermissionError:
            time.sleep(2)
    raise RuntimeError(f"could not rename {tmp.name}: the file stays locked")


def upscale(p: proj.Project, job: dict, esrgan: str, model: str, work: Path) -> int:
    fps = str(p.fps)
    vin, vout = work / "in", work / "out"
    shutil.rmtree(work, ignore_errors=True)
    vin.mkdir(parents=True)
    vout.mkdir()
    w, h = p.width // 2, p.height // 2
    proj.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            f"{job['start']:.3f}",
            "-i",
            str(job["src"]),
            "-t",
            f"{job['end'] - job['start']:.3f}",
            "-vf",
            f"fps={fps},scale={w}:{h}:flags=lanczos:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2",
            str(vin / "%05d.png"),
        ]
    )
    n = len(list(vin.glob("*.png")))
    print(f"  {n} frames, upscaling (about {n * SECONDS_PER_FRAME / 60:.0f} min)...", flush=True)
    proj.run([esrgan, "-i", str(vin), "-o", str(vout), "-n", model, "-f", "png"])
    out = p.out("upscaled", job["clip"])
    tmp = out.with_suffix(".part.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", fps, "-i", str(vout / "%05d.png")]
    if proj.probe(job["src"])["audio"]:
        cmd += [
            "-ss",
            f"{job['start']:.3f}",
            "-i",
            str(job["src"]),
            "-t",
            f"{job['end'] - job['start']:.3f}",
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
        ]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p", "-r", fps, "-shortest", str(tmp)]
    proj.run(cmd)
    replace_when_free(tmp, out)
    shutil.rmtree(work, ignore_errors=True)
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    ap.add_argument("--esrgan", help="realesrgan-ncnn-vulkan executable (default: project.json upscale.esrgan)")
    ap.add_argument("--model", help="default: project.json upscale.model or realesrgan-x4plus")
    ap.add_argument("--handle", type=float, default=1.0, help="spare seconds on each side of the cut")
    ap.add_argument("--work", help="folder for the frames (default: upscaled/work), needs a few GB per cut")
    ap.add_argument("--dry-run", action="store_true", help="only list what would be upscaled")
    args = ap.parse_args()
    p = proj.Project(args.project)
    cfg = p.cfg.get("upscale", {})
    esrgan = args.esrgan or cfg.get("esrgan")
    model = args.model or cfg.get("model", "realesrgan-x4plus")
    jobs = todo(p, args.handle)
    index_path = p.out("upscaled", "index.json")
    index = json.loads(index_path.read_text()) if index_path.exists() else []
    frames = sum(int((j["end"] - j["start"]) * p.fps) for j in jobs if not (index_path.parent / j["clip"]).exists())
    print(f"{len(jobs)} cuts to upscale, {frames} frames still to do, about {frames * SECONDS_PER_FRAME / 60:.0f} min")
    if args.dry_run:
        for j in jobs:
            print(f"  {j['cut']} {j['file']} {j['start']:.1f}-{j['end']:.1f}s -> {j['clip']}")
        return
    if not esrgan or not Path(esrgan).exists():
        raise SystemExit(f"Real-ESRGAN executable not found ({esrgan}): see references/install.md")
    work = Path(args.work) if args.work else p.dir / "upscaled" / "work"
    for k, j in enumerate(jobs, 1):
        out = index_path.parent / j["clip"]
        if out.exists():
            print(f"[{k}/{len(jobs)}] {j['clip']} exists, skipped", flush=True)
            continue
        t0 = time.time()
        print(f"[{k}/{len(jobs)}] {j['cut']} {j['file']} {j['start']:.1f}-{j['end']:.1f}s", flush=True)
        n = upscale(p, j, esrgan, model, work)
        index = [e for e in index if e["clip"] != j["clip"]]
        index.append(dict(file=j["file"], start=j["start"], end=round(j["end"], 3), frames=n, clip=j["clip"]))
        index_path.write_text(json.dumps(index, indent=1) + "\n")
        print(f"[{k}/{len(jobs)}] done in {(time.time() - t0) / 60:.1f} min", flush=True)
    print("all done")


if __name__ == "__main__":
    main()
