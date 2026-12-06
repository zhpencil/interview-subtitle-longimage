# -*- coding: utf-8 -*-
"""Render 750px-wide bilingual (zh-over-en) subtitle long-images.

Layout (finalized style): one still per speaker turn with the first line pair
overlaid at its bottom; every following line pair sits on a real photo slice
(bottom region of that line's own frame, sharp, not blurred) so the shot keeps
flowing under the subtitles. Speaker tag pill on each still; footer is one
source line.

Inputs:
  spec JSON:   {"meta": {"footer": "...", "enhance": {"D": {...}}},
                "speakers": {"D": "DONALD KNUTH"},
                "segments": [{"id", "num", "title_zh", "title_en", "timecode",
                              "out", "panels": [{"spk", "t", "en", "zh",
                                                 "photo" (optional)}]}]}
  picks JSON:  {segment id: [frame path per panel]}

Usage:
  python render_longimage.py spec.json --picks picks.json --outdir 长图
"""
import argparse
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter

PANEL_W = 750
HEADER_H = 108
FOOTER_H = 36
MAXW = 690
BG = (12, 12, 12)
NO_LINE_START = "，。、；：！？）】》”』…"

ZH_CANDIDATES = ["C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc",
                 "C:/Windows/Fonts/simhei.ttf"]
EN_CANDIDATES = ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf"]


def load_font(candidates, size, what):
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    raise FileNotFoundError(f"No {what} font found (tried {candidates}); pass --font-{'zh' if what == 'Chinese' else 'en'}")


def build_fonts(font_zh, font_en):
    zh_path = font_zh or ZH_CANDIDATES
    en_path = font_en or EN_CANDIDATES
    return {
        "zh": load_font([zh_path] if isinstance(zh_path, str) else zh_path, 26, "Chinese"),
        "en": load_font([en_path] if isinstance(en_path, str) else en_path, 18, "English"),
        "tag": ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 12)
        if os.path.exists("C:/Windows/Fonts/arialbd.ttf") else ImageFont.load_default(),
        "foot": load_font(["C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf"]
                          + (ZH_CANDIDATES), 13, "Chinese"),
        "num": ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 42)
        if os.path.exists("C:/Windows/Fonts/arialbd.ttf") else ImageFont.load_default(),
        "title": load_font([zh_path] if isinstance(zh_path, str) else zh_path, 29, "Chinese"),
        "sub": load_font([en_path] if isinstance(en_path, str) else en_path, 14, "English"),
        "time": load_font([en_path] if isinstance(en_path, str) else en_path, 12, "English"),
    }


def wrap_en(text, font, maxw):
    lines = []
    for part in text.split("|"):
        words, cur = part.split(), ""
        for w in words:
            t = (cur + " " + w).strip()
            if font.getlength(t) <= maxw or not cur:
                cur = t
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
    return lines


def wrap_cjk(text, font, maxw):
    lines = []
    for part in text.split("|"):
        cur = ""
        for ch in part:
            if ch in NO_LINE_START and cur:
                cur += ch
                continue
            if font.getlength(cur + ch) <= maxw or not cur:
                cur += ch
            else:
                lines.append(cur)
                cur = ch
        if cur:
            lines.append(cur)
    return lines


def tracked_w(draw, text, font, tr):
    return sum(draw.textlength(c, font=font) for c in text) + tr * (len(text) - 1)


def draw_tracked(draw, x, y, text, font, fill, tr):
    for c in text:
        draw.text((x, y), c, font=font, fill=fill)
        x += draw.textlength(c, font=font) + tr


def make_photo(path, spk, enhance, photo_h):
    im = Image.open(path).convert("RGB").resize((PANEL_W, photo_h), Image.LANCZOS)
    cfg = (enhance or {}).get(spk) or {}
    if cfg.get("brightness"):
        im = ImageEnhance.Brightness(im).enhance(cfg["brightness"])
    if cfg.get("contrast"):
        im = ImageEnhance.Contrast(im).enhance(cfg["contrast"])
    if cfg.get("color"):
        im = ImageEnhance.Color(im).enhance(cfg["color"])
    return im.filter(ImageFilter.UnsharpMask(radius=1.4, percent=70, threshold=2)).convert("RGBA")


def draw_rows(d, zh_lines, en_lines, y, fonts, photo_h):
    """Centered zh-above-en rows; identical typography on stills and bands."""
    zh, en = fonts["zh"], fonts["en"]
    for ln in zh_lines:
        x = (PANEL_W - zh.getlength(ln)) / 2
        d.text((x + 1.5, y + 2.5), ln, font=zh, fill=(0, 0, 0, 180))
        d.text((x, y), ln, font=zh, fill=(255, 255, 255, 255),
               stroke_width=3, stroke_fill=(0, 0, 0, 235))
        y += 36
    y += 5
    for ln in en_lines:
        x = (PANEL_W - en.getlength(ln)) / 2
        d.text((x + 1.5, y + 2.0), ln, font=en, fill=(0, 0, 0, 185))
        d.text((x, y), ln, font=en, fill=(235, 235, 235, 255),
               stroke_width=2, stroke_fill=(0, 0, 0, 220))
        y += 25
    return y


def draw_still(photo, p, spk, names, fonts, photo_h):
    """First line pair of a turn, overlaid at the bottom of the still."""
    base = photo.copy()
    grad = Image.new("RGBA", (PANEL_W, photo_h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    gh = 210
    for i in range(min(gh, photo_h)):
        a = int(150 * (i / gh) ** 1.4)
        gd.line((0, photo_h - gh + i, PANEL_W, photo_h - gh + i), fill=(0, 0, 0, a))
    base = Image.alpha_composite(base, grad)

    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    zh_lines = wrap_cjk(p["zh"], fonts["zh"], MAXW)
    en_lines = wrap_en(p["en"], fonts["en"], MAXW)
    total = 36 * len(zh_lines) + 5 + 25 * len(en_lines)
    draw_rows(d, zh_lines, en_lines, photo_h - 22 - total, fonts, photo_h)

    tag = names.get(spk, spk)
    tr = 1.8
    tw = tracked_w(d, tag, fonts["tag"], tr)
    pad_x, pad_y = 11, 5
    pill = (16, 14, 16 + tw + pad_x * 2, 14 + 12 + pad_y * 2 + 2)
    d.rounded_rectangle(pill, radius=11, fill=(0, 0, 0, 120))
    draw_tracked(d, pill[0] + pad_x, pill[1] + pad_y + 1, tag, fonts["tag"],
                 (255, 255, 255, 225), tr)

    return Image.alpha_composite(base, layer).convert("RGB")


def render_band(p, path, spk, enhance, fonts, photo_h):
    """One following line pair on a sharp bottom slice of that moment's own frame."""
    zh_lines = wrap_cjk(p["zh"], fonts["zh"], MAXW)
    en_lines = wrap_en(p["en"], fonts["en"], MAXW)
    th = 36 * len(zh_lines) + 5 + 25 * len(en_lines)
    pad_t, pad_b = 24, 26
    h = pad_t + th + pad_b

    photo = make_photo(path, spk, enhance, photo_h)
    strip = photo.crop((0, photo_h - 126, PANEL_W, photo_h)).resize((PANEL_W, h), Image.LANCZOS)

    ov = Image.new("RGBA", (PANEL_W, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for i in range(h):
        a = 52
        if i < 30:
            a += int(104 * (1 - i / 30))
        if i > h - 13:
            a += int(44 * ((i - (h - 13)) / 12))
        od.line((0, i, PANEL_W, i), fill=(0, 0, 0, a))
    band = Image.alpha_composite(strip.convert("RGBA"), ov).convert("RGB")

    d = ImageDraw.Draw(band)
    draw_rows(d, zh_lines, en_lines, pad_t, fonts, photo_h)
    return band


def render_header(seg, num, fonts):
    hdr = Image.new("RGB", (PANEL_W, HEADER_H), BG)
    d = ImageDraw.Draw(hdr)
    d.text((28, 38), f"{num:02d}", font=fonts["num"], fill=(140, 140, 140))
    d.text((104, 24), seg["title_zh"], font=fonts["title"], fill=(245, 245, 245))
    d.text((104, 68), seg["title_en"], font=fonts["sub"], fill=(155, 155, 155))
    tc = seg.get("timecode", "")
    tw = fonts["time"].getlength(tc)
    d.text((PANEL_W - 28 - tw, 30), tc, font=fonts["time"], fill=(125, 125, 125))
    d.line((0, HEADER_H - 1, PANEL_W, HEADER_H - 1), fill=(42, 42, 42), width=1)
    d.line((28, HEADER_H - 1, 108, HEADER_H - 1), fill=(228, 228, 228), width=2)
    return hdr


def group_turns(seg):
    turns = []
    for idx, p in enumerate(seg["panels"]):
        if turns and turns[-1]["spk"] == p["spk"]:
            turns[-1]["panels"].append(p)
            turns[-1]["indices"].append(idx)
        else:
            turns.append({"spk": p["spk"], "panels": [p], "indices": [idx]})
    return turns


def render_segment(seg, num, picks, names, enhance, fonts, outdir, photo_h, quality, footer=""):
    parts = [render_header(seg, num, fonts)]
    seg_picks = picks.get(seg["id"], [])
    for turn in group_turns(seg):
        idx0 = turn["indices"][0]
        first = turn["panels"][0]
        path = first.get("photo") or (seg_picks[idx0] if idx0 < len(seg_picks) else None)
        if not path:
            raise FileNotFoundError(f"no picked frame for {seg['id']} panel {idx0 + 1}")
        still = draw_still(make_photo(path, turn["spk"], enhance, photo_h),
                           first, turn["spk"], names, fonts, photo_h)
        parts.append(still)
        for i in turn["indices"][1:]:
            p = seg["panels"][i]
            ppath = p.get("photo") or (seg_picks[i] if i < len(seg_picks) else None)
            if not ppath:
                raise FileNotFoundError(f"no picked frame for {seg['id']} panel {i + 1}")
            parts.append(render_band(p, ppath, turn["spk"], enhance, fonts, photo_h))

    foot_h = FOOTER_H if footer else 0
    H = sum(p.height for p in parts) + foot_h
    canvas = Image.new("RGB", (PANEL_W, H), BG)
    y = 0
    for p in parts:
        canvas.paste(p, (0, y))
        y += p.height
    if footer:
        d = ImageDraw.Draw(canvas)
        d.line((0, y + 1, PANEL_W, y + 1), fill=(48, 48, 48), width=1)
        fw = fonts["foot"].getlength(footer)
        d.text(((PANEL_W - fw) / 2, y + 10), footer, font=fonts["foot"], fill=(150, 150, 150))
    out = os.path.join(outdir, (seg.get("out") or f"{num:02d}_{seg['title_zh']}") + ".jpg")
    canvas.save(out, quality=quality, subsampling=1)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("spec")
    ap.add_argument("--picks", default="picks.json")
    ap.add_argument("--outdir", default="长图")
    ap.add_argument("--font-zh", default=None)
    ap.add_argument("--font-en", default=None)
    ap.add_argument("--photo-h", type=int, default=422, help="still height for 750px width (16:9: 422)")
    ap.add_argument("--quality", type=int, default=93)
    ap.add_argument("--only", default=None, help="comma separated segment ids")
    args = ap.parse_args()

    spec = json.load(open(args.spec, encoding="utf-8"))
    picks = json.load(open(args.picks, encoding="utf-8"))
    fonts = build_fonts(args.font_zh, args.font_en)
    os.makedirs(args.outdir, exist_ok=True)

    meta = spec.get("meta", {})
    names = spec.get("speakers", {})
    enhance = meta.get("enhance", {})
    only = set(args.only.split(",")) if args.only else None

    count = 0
    footer = meta.get("footer", "")
    for num, seg in enumerate(spec["segments"], 1):
        if only and seg["id"] not in only:
            continue
        render_segment(seg, seg.get("num", num), picks, names, enhance, fonts,
                       args.outdir, args.photo_h, args.quality, footer)
        count += 1
        print(f"saved segment {num:02d} ({seg['id']})")
    print(f"{count} images -> {args.outdir}/")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # LLM-friendly failure output
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
