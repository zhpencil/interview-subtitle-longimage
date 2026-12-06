# 运行手册（interview-subtitle-longimage）

本文件是 SKILL.md 的展开版：字段、准则、修帧流程、版式常量、排错。

## 1. 环境

| 依赖 | 说明 |
|------|------|
| Python 3.10+ | Pillow、numpy |
| ffmpeg | PATH 中，或 `--ffmpeg C:\...\ffmpeg.exe` |
| 字体 | 中文 `C:/Windows/Fonts/msyhbd.ttc`（微软雅黑粗体），英文 `C:/Windows/Fonts/arial.ttf`；可用 `--font-zh/--font-en` 覆盖 |
| yt-dlp | 仅下载环节；自动字幕通常给 vtt，可 `--convert-subs srt` |

字体回退顺序：中文 `msyhbd.ttc → msyh.ttc → simhei.ttf`；英文 `arial.ttf → segoeui.ttf`。

## 2. spec.json 全字段

```json
{
  "meta": {
    "footer": "单行来源，如 Lex Fridman Podcast #62 · Donald Knuth",
    "video_url": "https://...", "video_label": "YouTube · ...",
    "intro": "对照稿开头的总述段（Markdown 纯文本）",
    "note": "对照稿里的版式说明（可选）",
    "closing": "对照稿结尾的版权/来源说明（可选）",
    "enhance": {"D": {"brightness": 1.07, "contrast": 1.06, "color": 1.04}}
  },
  "speakers": {"D": "DONALD KNUTH", "L": "LEX FRIDMAN"},
  "speakers_short": {"D": "Knuth", "L": "Lex"},
  "segments": [{
    "id": "01_08enough",          // 唯一 id，截图文件名前缀
    "num": 1,                    // 图左上角编号
    "title_zh": "程序分析人生：0.8 就够了",
    "title_en": "0.8 is enough — happiness by the numbers",
    "timecode": "00:12 – 09:21",
    "out": "01_程序分析人生_0.8就够了",   // 输出文件名；省略则 01_<title_zh>
    "blurb": "对照稿导读（可选）",
    "panels": [
      {"spk": "L", "t": "00:12", "en": "...", "zh": "...", "photo": "frames/x.jpg"}
    ]
  }]
}
```

- `t`：`mm:ss`、`hh:mm:ss`，均可带小数（如 `84:21.6` 只有"分钟:秒"形式在 >59min 时不要用于 ffmpeg，脚本内部会换算，**不会**把该格式直接喂给 ffmpeg）。
- `en`/`zh` 里的 `|` = 手动断行；渲染时拆成多行，导出文档时拆掉。
- `photo`：仅对 turn 首句有意义（强制定格帧）；其余句子的横带永远用自己的帧。
- `spk` 是 `speakers` 的键，可扩展第三人（`speakers` 里加一条即可）。

## 3. 选段与翻译准则（用户口味）

1. **不只金句**：每个精彩片段应围绕一个具体的人、事、物或论点展开（作品首演、疾病经历、排版细节、棋类悖论……），这样长图才"有内容"，不是语录墙。
2. 每段 5–15 句，8–14 段，按节目时间顺序；标题即主题（中文短句 + 英文副题）。
3. 同任务必换图：说话人切换即新 turn；不要为同一 turn 的每句话单独截图（用户明确否决过）。
4. 翻译要求自然、可朗读，术语保留通行译法；人名用通行中文译名。
5. 自动换行会拆散语义时用 `|` 手动断：中文每行 ≈ ≤ 24 字（26px 字体，690px 宽），英文 ≤ ~78 字符。

## 4. 截帧

```bash
python scripts/extract_frames.py spec.json --video ep.mp4 --refs refs.json --outdir frames
```

- 候选帧偏移默认 `0.2,1.2,2.2`（秒），每句 3 张：`frames/{id}_{序号:02d}_{a|b|c}.jpg`。
- 参考帧：`{"D": ["89:19"], "L": ["20:58"]}` → `frames/refs/D_1.jpg`。**每位说话人至少 2 个、且确认本人在镜头里**。
- 加 `--clear` 会先清空 frames/（重跑时用）。

## 5. 选帧与修复

```bash
python scripts/pick_frames.py spec.json --frames frames --out picks.json --sheetdir samples
```

流程：

1. 看 `samples/refs_sheet.jpg`。时间点可能落在切镜头上（拍到另一个人）。删除错的参考帧，重跑。
2. 看 `samples/picks_*.jpg`，红色 = 预期说话人不在任何候选帧里（切走镜头）。
3. 修复一条：在句子时间前后 ±10s、0.25–0.5s 步长扫帧，找预期说话人在画面的瞬间：

```python
# 例：扫 03:42 附近
for t in [135.0 + 0.25 * k for k in range(80)]:
    grab(t, f"frames/scan_{t:.2f}.jpg")
```

拼联络表目检（把候选按顺序贴成 4 列大图，标注时间），选中后：

- 放进 `frames/`，把 `picks.json` 对应数组元素改成该路径；或
- 更稳的做法：在该 panel 写 `"photo": "frames/选中帧.jpg"`，重渲染后同步改回 picks 便于追溯。

4. 定格帧检查睁眼/正脸/嘴部自然；横带帧允许侧脸、低头，但不要全黑或大幅运动模糊。

## 6. 渲染细节（定稿常量）

`scripts/render_longimage.py`：

| 常量 | 值 | 说明 |
|------|----|------|
| PANEL_W | 750 | 图宽 |
| PHOTO_H | 422 | 定格高（16:9），`--photo-h` 可改 |
| HEADER_H | 108 | 标题头高 |
| FOOTER_H | 36 | 仅当 meta.footer 非空 |
| 字幕 | 中文 msyhbd 26 / 英文 arial 18 | 中上英下，英文色 235 |
| 行高 | 中 36 / 英 25，间距 5 | 段内 |
| 定格渐变 | 底部 210px，alpha 150·(i/210)^1.4 | 保证压字可读 |
| 横带切片 | 帧底部 126px → 拉伸到带高 | 清晰、不模糊 |
| 横带压暗 | 基础 alpha 52；顶部 30px 加 104→0；底部 12px 加 44 | 柔和接缝 |
| 横带内边距 | 上 24 / 下 26 | |
| 姓名胶囊 | x=16,y=14，arialbd 12，字距 1.8，黑 alpha 120 | 只在定格 |
| 输出 | JPG quality 93, subsampling=1 | |

改版式前必须先用 1–2 段试渲染并按原尺寸目检。

## 7. 质检清单

- 缩略纵览：`im.resize((300, ...))` 逐张看 turn 结构与顺序。
- 原尺寸抽查：横带区域可读性；相邻横带之间有没有"切脸"残片（切片从帧底部 126px 取，正常不会带到眼睛）。
- 顺序检查：picks.json 与 panels 一一对应，数量相等。
- 图片底部来源行、页脚线正常；无多余文字。
- 对照稿：每段图片链接文件名与 `out` 一致；表格句数与图内字幕一致。

## 8. 排错

| 症状 | 原因/处理 |
|------|-----------|
| `Invalid duration for option ss: 84:21.6` | ffmpeg 不支持 mm:ss 形式 → 换算成秒（5061.6） |
| 控制台中文乱码 | Windows GBK 控制台打印问题；文件本身是 UTF-8，用 ls 验证 |
| `import numpy` 崩、报 FileNotFoundError 指向标准库 | 目录里有 `inspect.py` 之类遮蔽标准库的文件，改名 |
| 参考帧 NCC 全错 | refs 时间点拍的是别人 → 目检 refs_sheet 后删错重跑 |
| 某句总选到另一个人 | 该时刻镜头切走 → 扫时间轴找预期说话人在画面的时刻，替换 picks |
| 定格闭眼 | 换同句后 1–2s 的帧；横带不受影响可不换 |
| 文本溢出/孤字 | 用 `|` 手动断行；中文避头点已内置 |
| 字体缺失（macOS/Linux） | 传 `--font-zh`/`--font-en` 指向本机字体（建议思源黑体 Bold + Arial 或 Helvetica） |

## 9. 交付

- 图放 `长图/`（或 `--outdir`）；对照稿 `.md` 与图同目录。
- 回复用户时给出文件夹链接 + 2–3 个代表图链接 + 一句话说明改动点。
