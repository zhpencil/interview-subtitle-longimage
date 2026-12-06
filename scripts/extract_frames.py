# -*- coding: utf-8 -*-
"""Extract candidate frames for every panel, plus labeled speaker reference frames.

Spec JSON schema (only the fields used here):
{
  "segments": [
    {"id": "01_08enough",
     "panels": [
        {"spk": "D", "t": "03:42", "en": "...", "zh": "..."},
        ...]}
  ]
}
Refs config (JSON): times where each speaker is definitely on camera, e.g.
  {"D": ["89:19", "60:12"], "L": ["20:58", "16:04"]}

Time formats: "mm:ss", "hh:mm:ss", both may carry .fraction.

Usage:
  python extract_frames.py spec.json --video ep.mp4 --refs refs.json --outdir frames
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

WIN_FFMPEG = r"C:\Users\79825\AppData\Local\Programs\ffmpeg\bin\ffmpeg.exe"


def to_sec(t):
    parts = str(t).strip().split(":")
    if len(parts) == 2:
        m, s = parts
        return int(m) * 60 + float(s)
    if len(parts) == 3:
        h, m, s = parts
        return int(h) * 3600 + int(m) * 60 + float(s)
    return float(parts[0])


def find_ffmpeg(explicit):
    if explicit:
        return explicit
    if shutil.which("ffmpeg"):
        return "ffmpeg"
    if os.path.exists(WIN_FFMPEG):
        return WIN_FFMPEG
    raise FileNotFoundError("ffmpeg not found; pass --ffmpeg PATH")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("spec", help="spec JSON file")
    ap.add_argument("--video", required=True, help="video file")
    ap.add_argument("--refs", help="refs JSON: {speaker: [time, ...]}")
    ap.add_argument("--outdir", default="frames")
    ap.add_argument("--offsets", default="0.2,1.2,2.2",
                    help="candidate offsets in seconds, comma separated")
    ap.add_argument("--ffmpeg", default=None)
    ap.add_argument("--clear", action="store_true", help="delete outdir first")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    ff = find_ffmpeg(args.ffmpeg)
    spec = json.load(open(args.spec, encoding="utf-8"))
    if args.clear and os.path.isdir(args.outdir):
        shutil.rmtree(args.outdir)
    os.makedirs(os.path.join(args.outdir, "refs"), exist_ok=True)
    offsets = [float(x) for x in args.offsets.split(",") if x.strip()]

    jobs = []
    for seg in spec["segments"]:
        for i, p in enumerate(seg["panels"], 1):
            base = to_sec(p["t"])
            for tag, off in zip("abcdefgh", offsets):
                out = os.path.join(args.outdir, f"{seg['id']}_{i:02d}_{tag}.jpg")
                jobs.append((base + off, out))

    if args.refs and os.path.exists(args.refs):
        refs = json.load(open(args.refs, encoding="utf-8"))
        for spk, times in refs.items():
            for k, t in enumerate(times, 1):
                out = os.path.join(args.outdir, "refs", f"{spk}_{k}.jpg")
                jobs.append((to_sec(t), out))

    def grab(job):
        sec, out = job
        # NOTE: -ss before -i accepts only decimal seconds here; "84:21.6" fails.
        subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y",
                        "-ss", f"{sec:.2f}", "-i", args.video,
                        "-frames:v", "1", "-q:v", "2", out],
                       check=True, capture_output=True)
        return out

    failed = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        fut = [ex.submit(grab, j) for j in jobs]
        for f in fut:
            try:
                f.result()
            except Exception as e:
                failed.append(str(e)[:120])
    print(f"extracted {len(jobs) - len(failed)}/{len(jobs)} frames into {args.outdir}/")
    if failed:
        print(f"FAILED {len(failed)}:", file=sys.stderr)
        for e in failed[:5]:
            print(" ", e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
