# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy"]
# ///
"""What is in a clip's sound, second by second: level, note onsets, the strongest pitch classes, how tonal it is.

Usage: clipsound.py --project <folder> --file <name> [--from <m:ss>] [--to <m:ss>]
Read it to decide where a cut should start or end, e.g.
- playing an instrument: many onsets, changing pitch classes, a clear tonal peak;
- tuning: few onsets, the same one or two pitch classes over and over, pauses between;
- speech: level up and down with syllables (3-6 onsets a second), low tonal peak, pitch classes all over;
- wind or handling noise: high level, almost no tonal peak, few onsets.
"""

import argparse
import subprocess

import numpy as np
import project_sound as proj

SR, N, HOP = 16000, 2048, 400  # 25 ms hop
NAMES = "A A# B C C# D D# E F F# G G#".split()


def analyse(a: np.ndarray) -> list[dict]:
    if len(a) < SR:
        return []
    win = np.hanning(N)
    spec = np.array([np.abs(np.fft.rfft(a[i : i + N] * win)) for i in range(0, len(a) - N, HOP)])
    freqs = np.fft.rfftfreq(N, 1 / SR)
    band = (freqs > 70) & (freqs < 1200)
    mag = np.log1p(spec[:, band] * 10)
    flux = np.r_[0, np.maximum(np.diff(mag, axis=0), 0).sum(1)]
    pc = (np.round(12 * np.log2(freqs[band] / 440)) % 12).astype(int)
    secs = len(a) // SR
    rms = 20 * np.log10(np.sqrt((a[: secs * SR].reshape(-1, SR) ** 2).mean(1)) + 1e-9)
    per = SR // HOP
    threshold = np.median(flux) + 2 * flux.std()
    out = []
    for s in range(secs):
        f = flux[s * per : (s + 1) * per]
        onsets = int(((f[1:-1] > threshold) & (f[1:-1] >= f[:-2]) & (f[1:-1] >= f[2:])).sum()) if len(f) > 2 else 0
        chroma = np.bincount(pc, weights=spec[s * per : (s + 1) * per][:, band].sum(0), minlength=12)
        top = np.argsort(chroma)[::-1][:3]
        out.append(
            dict(
                second=s,
                db=round(float(rms[s]), 1),
                onsets=onsets,
                pitch=[NAMES[i] for i in top],
                tonal=round(float(chroma.max() / max(chroma.sum(), 1e-9)), 2),
            )
        )
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True)
    ap.add_argument("--file", required=True)
    ap.add_argument("--from", dest="t0", default="0:00")
    ap.add_argument("--to", dest="t1")
    args = ap.parse_args()
    p = proj.Project(args.project)
    t0 = proj.sec(args.t0)
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{t0}", "-i", str(p.source(args.file))]
    cmd += (["-t", f"{proj.sec(args.t1) - t0}"] if args.t1 else []) + ["-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    a = np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.float32)
    rows = analyse(a)
    if not rows:
        raise SystemExit("no sound (or less than a second)")
    for r in rows:
        print(
            f"{proj.mmss(t0 + r['second'])}  {r['db']:6.1f} dB  onsets {r['onsets']:2d}  "
            f"pitch {'/'.join(r['pitch']):10s} tonal {r['tonal']:.2f}"
        )


if __name__ == "__main__":
    main()
