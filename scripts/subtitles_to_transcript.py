# -*- coding: utf-8 -*-
"""Convert SRT/VTT captions (including YouTube auto-captions) into a clean transcript.

Auto-captions are "rolling": every cue repeats the tail of the previous cue.
This script keeps only the new lines. Outputs <out>.json and <out>.txt with
[mm:ss] timestamps (total minutes, can exceed 59).

Usage:
  python subtitles_to_transcript.py episode.en.srt -o transcript
  python subtitles_to_transcript.py episode.en.vtt -o transcript
"""
import argparse
import json
import re
import sys

TS = re.compile(
    r"(\d{1,2}):(\d{2}):(\d{2})[.,](\d{1,3})\s*-->\s*"  # start
    r"(\d{1,2}):(\d{2}):(\d{2})[.,](\d{1,3})"           # end
)
TAG = re.compile(r"<[^>]*>")  # <c>, <00:00:01.500>, <i> ... rendered markup


def parse_time(h, m, s, ms):
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000.0


def read_cues(path):
    """Return [{start, lines}] from an SRT or WebVTT file."""
    cues = []
    cur = None
    in_note = False
    with open(path, encoding="utf-8-sig") as f:
        for raw in f:
            line = raw.rstrip("\r\n")
            stripped = line.strip()
            if stripped.startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
                in_note = stripped.startswith("NOTE")
                continue
            if in_note:
                if not stripped:
                    in_note = False
                continue
            m = TS.match(stripped)
            if m:
                g = m.groups()
                cur = {"start": parse_time(*g[:4]), "lines": []}
                cues.append(cur)
                continue
            if not stripped or stripped.isdigit():
                continue
            if cur is not None:
                text = TAG.sub("", stripped)
                text = re.sub(r"\s+", " ", text).strip()
                if text:
                    cur["lines"].append(text)
    return cues


def dedup_rolling(cues):
    """Append only the lines of each cue that are not already the transcript tail."""
    out = []  # [{t, text}], one entry per subtitle line in order
    for c in cues:
        lines = c["lines"]
        if not lines:
            continue
        new = lines
        if out:
            tail = [o["text"] for o in out[-4:]]
            for k in range(min(len(lines), len(tail)), 0, -1):
                if lines[:k] == tail[-k:]:
                    new = lines[k:]
                    break
        for nl in new:
            out.append({"t": c["start"], "text": nl})
    clean = []
    for o in out:
        if clean and clean[-1]["text"] == o["text"]:
            continue
        clean.append(o)
    return clean


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", help="SRT or VTT caption file")
    ap.add_argument("-o", "--out", default="transcript",
                    help="output prefix (writes <out>.json and <out>.txt)")
    args = ap.parse_args()

    cues = read_cues(args.input)
    if not cues:
        print("ERROR: no cues found; is this an SRT/VTT file?", file=sys.stderr)
        return 1
    clean = dedup_rolling(cues)
    if not clean:
        print("ERROR: transcript is empty after dedup", file=sys.stderr)
        return 1

    with open(args.out + ".json", "w", encoding="utf-8") as f:
        json.dump(clean, f, ensure_ascii=False, indent=1)
    with open(args.out + ".txt", "w", encoding="utf-8") as f:
        for o in clean:
            f.write(f"[{int(o['t']) // 60:02d}:{int(o['t']) % 60:02d}] {o['text']}\n")

    print(f"{len(clean)} lines, duration {clean[-1]['t'] / 60:.1f} min -> {args.out}.txt/.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
