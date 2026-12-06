# -*- coding: utf-8 -*-
"""Generate the companion markdown (bilingual transcript + image links) from spec.json.

Usage:
  python make_doc.py spec.json --images-dir 长图 --out 精彩片段_中英对照.md

Reads from spec: meta.title / meta.intro / meta.video_url / meta.note,
segments[].{num, title_zh, title_en, timecode, blurb, out, panels[]},
speakers (long names) and optional speakers_short for table cells.
"""
import argparse
import json
import sys


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("spec")
    ap.add_argument("--images-dir", default="长图")
    ap.add_argument("--out", default="精彩片段_中英对照.md")
    args = ap.parse_args()

    spec = json.load(open(args.spec, encoding="utf-8"))
    meta = spec.get("meta", {})
    names = spec.get("speakers", {})
    short = spec.get("speakers_short", {})
    segs = spec["segments"]

    out = []
    title = meta.get("title", "精彩片段 · 中英对照")
    out += [f"# {title}", ""]
    intro = meta.get("intro")
    if intro:
        out += [intro, ""]
    if meta.get("video_url"):
        out += [f"视频：[{meta.get('video_label', '来源')}]({meta['video_url']})", ""]
    out += [meta.get("note", "每组配一张 750px 宽的中英字幕长图：同一个人连续说的一段话"
                 "只截一张图，台词一句句排在下方；换人时才换图。"),
            "", "---", ""]

    for num, seg in enumerate(segs, 1):
        n = seg.get("num", num)
        t = seg["title_zh"]
        out += [f"## {n:02d} · {t}", ""]
        out += [f"**{seg.get('timecode', '')}** ｜ {seg['title_en']}", ""]
        if seg.get("blurb"):
            out += [seg["blurb"], ""]
        fname = seg.get("out") or f"{n:02d}_{t}"
        out += [f"[![{t}]({args.images_dir}/{fname}.jpg)]({args.images_dir}/{fname}.jpg)", ""]
        out += ["| # | 时间 | 说话人 | English | 中文 |",
                "|---|------|--------|---------|------|"]
        for i, p in enumerate(seg["panels"], 1):
            who = short.get(p["spk"], names.get(p["spk"], p["spk"]))
            en = p["en"].replace("|", " ")
            zh = p["zh"].replace("|", "")
            out += [f"| {i} | {p['t']} | {who} | {en} | {zh} |"]
        out += [""]

    out += ["---", "", meta.get("closing", "图片与文字均由节目公开字幕整理、翻译；时间码为节目内时间。"), ""]
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(f"saved {args.out} ({len(segs)} sections)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
