---
name: interview-subtitle-longimage
description: 从访谈/播客视频制作中英双语字幕长图（meme 式台词拼图）。完整流水线：yt-dlp 下载视频与自动字幕 → 转写去重 → 挑选精彩片段并翻译成中上英下字幕 → NCC 说话人识别选帧 → 渲染 750px 宽长图（人物定格 + 同镜头真实画面切片承接台词）→ 生成配套中英对照 Markdown。Use when the user asks for 字幕长图、台词拼图、影视/访谈字幕截图、中英双语长图、电影台词长图、把视频精彩片段做成图片集，或提供视频链接要求提取亮点并翻译排版。
when_to_use: 制作访谈/影视字幕长图、中英双语台词拼图、视频亮点截图集时使用。
---

# 访谈中英字幕长图

## 概览

把一段访谈/播客/影视视频做成 N 张 750px 宽的中英字幕长图 + 一份逐字对照稿。定稿版式（不可随意改动，这是多轮用户反馈收敛的结果）：

- 图宽 750px。每段一张长图，顶部标题头：编号（两位数字）、中文标题、英文副题、右上时间码，底部一条细分隔线。
- **同一个人连续说的一段话 = 一张定格截图 + 台词逐句向下排**。第一句压在截图底部；之后每一句各占一条横带，横带背景取自**该句时刻同一镜头画面底部 126px 的真实切片**（清晰照片，不要模糊、不要纯黑、不要拉伸纹理），让镜头像在字幕下持续延伸。
- 字幕统一：**中文在上**（微软雅黑粗体 26px），**英文在下**（Arial 18px，颜色 235），黑描边 + 轻投影；断行后居中。
- 每张定格左上角是说话人姓名胶囊（12px 加粗、字距 1.8）。
- 底部只保留一行来源（如 `Lex Fridman Podcast #62 · Donald Knuth`），不写"中英字幕长图"之类的说明。

## 目录

```
scripts/subtitles_to_transcript.py  SRT/VTT（含 YouTube 自动字幕）→ 去重 transcript
scripts/extract_frames.py           按 spec 批量截取候选帧 + 说话人参考帧
scripts/pick_frames.py              NCC 说话人匹配选帧 + 参考帧/结果联络表
scripts/render_longimage.py         渲染长图（本技能的核心版式）
scripts/make_doc.py                 生成配套中英对照 Markdown
references/workflow.md              完整运行手册、spec 全字段、调参与排错
```

## 流水线

### 0. 准备

- Windows + Python 3（Pillow、numpy）；ffmpeg（PATH 中，或 `--ffmpeg` 指定）；中文字体默认取 `C:/Windows/Fonts/msyhbd.ttc`、英文 `arial.ttf`，其他系统用 `--font-zh/--font-en` 覆盖。
- 下载（代理按需）：

```bash
yt-dlp --proxy socks5://127.0.0.1:1080 \
  -f "bv*[height<=720]+ba/b[height<=720]" \
  --write-auto-subs --sub-langs en --sub-format srt \
  --convert-subs srt -o episode.mp4 "URL"
```

### 1. 字幕转写

```bash
python scripts/subtitles_to_transcript.py episode.en.srt -o transcript
```

滚动字幕会整句重复，脚本按"行级尾部重叠"只保留新增行，输出 `transcript.txt`（`[mm:ss] 文本`）和 `.json`。先读 transcript 确认内容与时长。

### 2. 选段 + 翻译 → spec.json

手写（或让模型生成）`spec.json`，结构见下。要求：

- 8–14 段，按节目时间顺序；每段 5–15 句。既要有金句，也要有**对具体人/事/物的讨论**（作品、经历、技术细节），这是用户明确要求。
- 同一说话人连续句子归为一个 turn；换人才换图。不要一句话一张图。
- `en` 用节目原话（修掉 ASR 的错误标点/大小写）；`zh` 用自然口语化翻译，不要字幕腔。
- 断行：英文按词自动换行；中文自动避头点。当自动换行会拆散语义时，用 `|` 手动断。
- `t` 用该句开始的时间（mm:ss 或 hh:mm:ss）。

```json
{
  "meta": {
    "footer": "Lex Fridman Podcast #62 · Donald Knuth",
    "video_url": "https://www.youtube.com/watch?v=...",
    "enhance": {"D": {"brightness": 1.07, "contrast": 1.06, "color": 1.04}}
  },
  "speakers": {"D": "DONALD KNUTH", "L": "LEX FRIDMAN"},
  "speakers_short": {"D": "Knuth", "L": "Lex"},
  "segments": [
    {
      "id": "01_08enough", "num": 1,
      "title_zh": "程序分析人生：0.8 就够了",
      "title_en": "0.8 is enough — happiness by the numbers",
      "timecode": "00:12 – 09:21",
      "out": "01_程序分析人生_0.8就够了",
      "blurb": "对照稿里的导读段（可选）",
      "panels": [
        {"spk": "L", "t": "00:12", "en": "...", "zh": "..."},
        {"spk": "D", "t": "02:41", "en": "...", "zh": "...", "photo": "frames/try_x.jpg"}
      ]
    }
  ]
}
```

`photo` 可选，强制该句（turn 首句即定格）使用指定帧。

### 3. 截帧

写 `refs.json`（每位说话人 2–5 个"确定在镜头里"的时间点）：

```json
{"D": ["89:19", "60:12"], "L": ["20:58", "16:04"]}
```

```bash
python scripts/extract_frames.py spec.json --video episode.mp4 --refs refs.json --outdir frames
```

每句生成 `frames/{id}_{i:02d}_{a,b,c}.jpg`（t+0.2/1.2/2.2），参考帧 `frames/refs/D_1.jpg` 等。

### 4. 选帧（必须人工复核）

```bash
python scripts/pick_frames.py spec.json --frames frames --out picks.json --sheetdir samples
```

1. 先看 `samples/refs_sheet.jpg`：**时间点会说谎**——切镜头时参考帧可能拍到的是另一个人。删掉不对的参考帧文件，重跑。
2. 看 `samples/picks_*.jpg`：红色条目 = 该句没有出现预期说话人的候选帧。逐条修：在时间码附近 ±10s、0.25–0.5s 步长扫描，找到预期说话人在画面里的瞬间，存成 `frames/` 下的帧并替换 `picks.json` 里对应路径（或在该 panel 写 `photo`）。
3. 定格帧额外检查：不要闭眼/半眨眼/低头翻页的帧；换到同句后 1–2s 的睁眼帧。

### 5. 渲染

```bash
python scripts/render_longimage.py spec.json --picks picks.json --outdir 长图
```

输出名为 `seg["out"].jpg`。版式参数（750 宽、126px 切片、渐变强度）已按定稿调好，改动前先对照 `references/workflow.md`。

### 6. 配套对照稿

```bash
python scripts/make_doc.py spec.json --images-dir 长图 --out 精彩片段_中英对照.md
```

## 质量检查

- 生成缩略图纵览（宽 300px）逐张看：turn 结构、中文在上、英文在下、底部来源行。
- 按原尺寸抽查 1–2 处横带区域：文字在真实照片上是否可读、相邻切片是否自然衔接、有没有切到人脸残片。
- 用视觉确认，不臆测；宁可多截几张再挑。

## 常见坑

1. `ffmpeg -ss` 只认十进制秒：超过 59 分钟时写 `"84:21.6"` 会报错，先换算成 `5062.6`。
2. Windows 控制台 GBK 会把中文文件名打成乱码，文件本身没问题——用 `ls` 确认，不要重建文件。
3. 不要把自己的脚本命名成 `inspect.py`：会遮蔽 Python 标准库，`import numpy` 直接崩。
4. 自动字幕是滚动重复的，去重要按"行级尾部重叠"合并，不能只整段去重。
5. NCC 选帧只是辅助：参考帧和候选帧都要目检；低对比度（暗光、相似构图）时 NCC 会失手。
6. 横带背景来自"该句自己的帧"，不是复读第一帧；这样切片间的微动态才自然。若素材有剪辑切换（机位变化），按镜头分组，不要跨镜头取切片。
7. 字幕中英文都不加句末多余空格；`|` 只用于手动断行，输出前会被拆掉。

## Resources

- `scripts/` —— 上表五个脚本，全部接受 `--help`。
- `references/workflow.md` —— 完整运行手册：spec 全字段、翻译/选段准则、修帧流程、版式常量与调参、排错。
