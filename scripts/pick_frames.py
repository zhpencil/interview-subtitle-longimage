# -*- coding: utf-8 -*-
"""Pick, per panel, the candidate frame where the expected speaker is on camera.

Method: 96x54 grayscale normalized cross-correlation (dot product) against the
mean vector of labeled reference frames (frames/refs/<SPK>_*.jpg). Reference
frames are labeled by filename, but TIMESTAMPS CAN LIE: a cutaway may show the
other person. Always eyeball refs_sheet.jpg and delete wrong reference files.

Also writes picks contact sheets so cutaway/mismatch panels can be repaired.

Usage:
  python pick_frames.py spec.json --frames frames --out picks.json --sheetdir samples
"""
import argparse
import glob
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

TAGS = "abcdefgh"


def font(size):
    for name in ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf"):
        if os.path.exists(name):
            return ImageFont.truetype(name, size)
    return ImageFont.load_default()


def vec(path, size=(96, 54)):
    im = Image.open(path).convert("L").resize(size, Image.BILINEAR)
    a = np.asarray(im, dtype=np.float32)
    a -= a.mean()
    return a / (np.linalg.norm(a) + 1e-6)


def load_ref_means(refs_dir):
    means, counts = {}, {}
    refs = {}
    for path in glob.glob(os.path.join(refs_dir, "*.jpg")):
        spk = os.path.basename(path).split("_")[0]
        refs.setdefault(spk, []).append(path)
    for spk, paths in refs.items():
        vs = np.stack([vec(p) for p in paths])
        m = vs.mean(axis=0)
        means[spk] = m / (np.linalg.norm(m) + 1e-6)
        counts[spk] = len(paths)
    return means, counts, refs


def refs_sheet(refs, out_path):
    paths = sorted(p for group in refs.values() for p in group)
    if not paths:
        return
    cols, tw, th, pad = 3, 300, 169, 8
    rows = math.ceil(len(paths) / cols)
    sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + 24 + pad) + pad), (24, 24, 24))
    d = ImageDraw.Draw(sheet)
    f = font(11)
    for k, p in enumerate(paths):
        im = Image.open(p).resize((tw, th), Image.LANCZOS)
        x, y = pad + (k % cols) * (tw + pad), pad + (k // cols) * (th + 24 + pad)
        sheet.paste(im, (x, y))
        d.text((x + 2, y + th + 3), os.path.basename(p), font=f, fill=(230, 230, 230))
    sheet.save(out_path, quality=88)
    print("saved", out_path)


def pick_cells_sheet(cells, out_path, cols=4, tw=180, th=101):
    cw, ch = tw + 6, th + 23
    rows = math.ceil(len(cells) / cols)
    sheet = Image.new("RGB", (cols * cw, rows * ch), (26, 26, 26))
    d = ImageDraw.Draw(sheet)
    f = font(10)
    for k, (label, path, bad) in enumerate(cells):
        im = Image.open(path).resize((tw, th), Image.LANCZOS)
        x, y = (k % cols) * cw + 3, (k // cols) * ch + 3
        sheet.paste(im, (x, y))
        d.text((x + 1, y + th + 2), label, font=f,
               fill=(255, 120, 120) if bad else (235, 235, 235))
    sheet.save(out_path, quality=88)
    print("saved", out_path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("spec")
    ap.add_argument("--frames", default="frames")
    ap.add_argument("--out", default="picks.json")
    ap.add_argument("--sheetdir", default="samples")
    ap.add_argument("--no-sheet", action="store_true")
    args = ap.parse_args()

    spec = json.load(open(args.spec, encoding="utf-8"))
    refs_dir = os.path.join(args.frames, "refs")
    means, counts, refs = load_ref_means(refs_dir)
    if len(means) < 2:
        print("ERROR: need reference frames for >=2 speakers in frames/refs/<SPK>_N.jpg",
              file=sys.stderr)
        return 1
    print("refs:", {k: counts[k] for k in means})

    os.makedirs(args.sheetdir, exist_ok=True)
    if not args.no_sheet:
        refs_sheet(refs, os.path.join(args.sheetdir, "refs_sheet.jpg"))

    picks, cells, mismatches = {}, [], []
    for seg in spec["segments"]:
        seg_paths = []
        for i, p in enumerate(seg["panels"], 1):
            expected = p["spk"]
            best_ok = None   # (own_score, tag, path)
            best_any = None  # (margin, own_score, tag, path, winner)
            for tag in TAGS:
                path = os.path.join(args.frames, f"{seg['id']}_{i:02d}_{tag}.jpg")
                if not os.path.exists(path):
                    continue
                v = vec(path)
                scores = {spk: float((v * m).sum()) for spk, m in means.items()}
                winner = max(scores, key=scores.get)
                own = scores.get(expected, -1.0)
                other = max((s for spk, s in scores.items() if spk != expected), default=0.0)
                if winner == expected and (best_ok is None or own > best_ok[0]):
                    best_ok = (own, tag, path)
                margin = own - other
                if best_any is None or margin > best_any[0]:
                    best_any = (margin, own, tag, path, winner)
            if best_ok:
                _, tag, path = best_ok
                seg_paths.append(path)
                cells.append((f"{seg['id']}-{i:02d} {expected} {tag}", path, False))
            elif best_any:
                margin, own, tag, path, winner = best_any
                seg_paths.append(path)
                cells.append((f"{seg['id']}-{i:02d} {expected}! {winner} {tag} m={margin:.2f}",
                              path, True))
                mismatches.append((seg["id"], i, expected, tag, winner, round(margin, 3)))
            else:
                print(f"ERROR: no candidate frames for {seg['id']}-{i:02d}", file=sys.stderr)
                return 1
        picks[seg["id"]] = seg_paths

    json.dump(picks, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open("pick_report.txt", "w", encoding="utf-8") as f:
        for m in mismatches:
            f.write(str(m) + "\n")

    if not args.no_sheet:
        per = 20
        for s in range(0, len(cells), per):
            pick_cells_sheet(cells[s:s + per],
                             os.path.join(args.sheetdir, f"picks_{s // per + 1}.jpg"))

    print(f"{args.out} written; panels {len(cells)}, expected-speaker misses {len(mismatches)}")
    if mismatches:
        print("mismatches (repair these moments with a timeline scan):")
        for m in mismatches[:15]:
            print(" ", m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
