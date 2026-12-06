# interview-subtitle-longimage

一个 Qoder Skill：把访谈 / 播客 / 影视视频做成 **meme 式中英双语字幕长图**（750px 宽），并附一份逐句中英对照稿。

完整流水线一条龙：yt-dlp 下载视频与自动字幕 → 字幕去重 → 选段翻译 → NCC 说话人识别选帧 → 长图渲染 → 生成对照 Markdown。

## 效果示例

以下 3 张出自真实案例：[Lex Fridman Podcast #62 · Donald Knuth](https://www.youtube.com/watch?v=2BdBfsXbST8)（1 小时 46 分），共产出 13 张长图 + 一份对照稿。

<img src="docs/examples/browser-in-heaven.jpg" width="375" alt="13 天国的浏览器">

*短篇：一个人的连续发言 = 一张定格截图，后续每句压在同一镜头画面的真实切片上向下排。*

<img src="docs/examples/tex-and-typesetting.jpg" width="375" alt="06 TeX 与排版之美">

*中篇：换人换图，镜头随对话切换；左上角是说话人姓名胶囊。*

<details>
<summary>展开长篇示例（750×3206，点击查看原图）</summary>

<img src="docs/examples/08-is-enough.jpg" width="375" alt="01 程序分析人生：0.8 就够了">

</details>

## 版式规则

这是多轮打磨收敛的定稿版式：

- 图宽 750px。顶部标题头：两位编号、中文标题、英文副题、右上时间码。
- **同一个人连续说的一段话 = 一张人物定格 + 台词逐句向下排**。第一句压在定格底部；之后每一句各占一条横带，横带背景取自**该句时刻同一镜头画面底部的真实切片**（清晰照片，不模糊、不纯黑），让镜头像在字幕下持续延伸。
- 字幕统一：**中文在上**（微软雅黑粗体 26px），**英文在下**（Arial 18px），黑描边 + 轻投影，断行居中。
- 底部只保留一行来源（如 `Lex Fridman Podcast #62 · Donald Knuth`）。

## 安装

```bash
git clone https://github.com/zhpencil/interview-subtitle-longimage.git \
  ~/.qoder-cn/skills/interview-subtitle-longimage
```

Windows 默认路径为 `C:\Users\<你>\.qoder-cn\skills\interview-subtitle-longimage`。装好后在 Qoder 中即可通过 `/interview-subtitle-longimage` 或自然语言描述触发。

依赖：

| 依赖 | 用途 | 说明 |
| --- | --- | --- |
| Python 3.9+ | 全部脚本 | `pip install pillow numpy` |
| ffmpeg | 截帧 | 在 PATH 中，或用 `--ffmpeg` 指定 |
| yt-dlp | 下载视频与字幕 | 需要时配合代理 |
| 字体 | 渲染 | 默认微软雅黑 + Arial（Windows）；其他系统用 `--font-zh/--font-en` 覆盖 |

## 快速开始（手动运行）

```bash
# 0. 下载（代理按需）
yt-dlp --proxy socks5://127.0.0.1:1080 \
  -f "bv*[height<=720]+ba/b[height<=720]" \
  --write-auto-subs --sub-langs en --sub-format srt \
  --convert-subs srt -o episode.mp4 "https://www.youtube.com/watch?v=..."

# 1. 字幕去重（滚动重复的自动字幕 → 干净的逐行转写）
python scripts/subtitles_to_transcript.py episode.en.srt -o transcript

# 2. 阅读 transcript，挑选 8–14 段精彩内容，翻译成 spec.json（格式见下）

# 3. 截取候选帧（refs.json：每位说话人 2–5 个确定在镜头里的时间点）
python scripts/extract_frames.py spec.json --video episode.mp4 --refs refs.json --outdir frames

# 4. NCC 说话人匹配选帧（务必人工复核联络表）
python scripts/pick_frames.py spec.json --frames frames --out picks.json --sheetdir samples

# 5. 渲染长图
python scripts/render_longimage.py spec.json --picks picks.json --outdir 长图

# 6. 生成中英对照稿
python scripts/make_doc.py spec.json --images-dir 长图 --out 精彩片段_中英对照.md
```

### spec.json 核心结构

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
      "id": "01_08enough",
      "num": 1,
      "title_zh": "程序分析人生：0.8 就够了",
      "title_en": "0.8 is enough — happiness by the numbers",
      "timecode": "00:12 – 09:21",
      "out": "01_程序分析人生_0.8就够了",
      "panels": [
        {"spk": "L", "t": "00:12", "en": "...", "zh": "..."},
        {"spk": "D", "t": "02:41", "en": "...", "zh": "..."}
      ]
    }
  ]
}
```

要点：

- 每段 5–15 句，按节目时间顺序；既要有金句，也要有对具体人/事/物的讨论。
- 同一说话人连续句子归为一个 turn；换人才换图。
- `en` 用节目原话（修掉 ASR 的标点/大小写错误）；`zh` 用自然口语化翻译，不要字幕腔。
- 中文自动换行会拆散语义时，用 `|` 手动断行。

完整的字段说明、选段与翻译准则、修帧流程、版式常量见 [references/workflow.md](references/workflow.md)。

## 目录结构

```
interview-subtitle-longimage/
├── SKILL.md                         技能主体（Qoder 读取的入口）
├── scripts/
│   ├── subtitles_to_transcript.py   SRT/VTT 滚动字幕去重 → transcript
│   ├── extract_frames.py            按 spec 批量截候选帧 + 说话人参考帧
│   ├── pick_frames.py               NCC 说话人匹配选帧 + 联络表/红标复核
│   ├── render_longimage.py          长图渲染（750px 宽，核心版式）
│   └── make_doc.py                  生成配套中英对照 Markdown
├── references/
│   └── workflow.md                  完整运行手册
└── docs/examples/                   README 用效果示例
```

## 几个关键坑（完整清单在 workflow.md）

1. `ffmpeg -ss` 只认十进制秒：超过 59 分钟时 `"84:21.6"` 会报错，先换算成 `5062.6`。
2. YouTube 自动字幕是滚动重复的，去重要按"行级尾部重叠"合并。
3. 时间点会说谎：参考帧可能拍到的是切镜后的另一个人，**NCC 结果必须目检**（红色条目 = 未找到预期说话人）。
4. 横带背景取自"该句自己的帧"，不是复读第一帧；素材有剪辑切换时按镜头分组，不跨镜头取切片。
5. Windows 控制台 GBK 会把中文文件名打成乱码，文件本身没问题，用 `ls` 确认。

## 说明

- 示例截图版权归原作者（Lex Fridman Podcast）所有，仅作技能效果演示。
- 请只在尊重原视频版权与平台条款的前提下使用本工具产出的内容。

## License

未声明许可证。如需复用代码，请先联系仓库作者。
