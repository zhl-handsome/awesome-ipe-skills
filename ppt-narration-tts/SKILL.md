---
name: ppt-narration-tts
description: 给已有 PPT 配中文旁白，交付"自动播放 + 自动翻页"的 .ppsx。默认 edge-tts 的 zh-CN-YunyangNeural、语速 +5%。覆盖备注→口播稿清洗、逐页合成、整篇试听 mp3、嵌入音频与计时、真实放映验证。当用户要为汇报稿加配音/旁白、要口播稿、要"双击就能自己讲完"的 ppsx，或提到 PPT 配音、加旁白、带语音的 PPT、自动播放幻灯片时使用。
---

# PPT 旁白（edge-tts）

把一份**已有 PPT + 讲者备注**变成会自己讲的演示：逐页中文语音、进页即播、播完自动翻页，交付 `.ppsx`。

## 默认参数（用户没特别说就用这套）

| 项 | 默认值 |
|---|---|
| TTS | edge-tts（本地免费，`python -m edge_tts`） |
| 音色 | **`zh-CN-YunyangNeural`（云扬，男声）**，见下方可选清单 |
| 语速 | `+5%` |
| 音频 | 48 kHz / 16 bit / 单声道 WAV，逐页内嵌 |
| 留白 | 每页音频前 0.3 s、后 0.4 s 静音；翻页时间 = 音频时长 + 0.2 s |

## 可选音色（`--voice` 传短名即可，默认男声）

| 短名 | edge-tts 全名 | 说明 |
|---|---|---|
| `yunyang` | `zh-CN-YunyangNeural` | **云扬 · 男声 · 默认**，新闻播报腔，最正式 |
| `xiaoxiao` | `zh-CN-XiaoxiaoNeural` | 晓晓 · 女声，温和自然 |
| `yunxi` | `zh-CN-YunxiNeural` | 云希 · 男声，年轻亲和 |
| `yunjian` | `zh-CN-YunjianNeural` | 云健 · 男声，沉稳、讲述感 |

用户没指定就用 `yunyang`；只有明确说"女声/晓晓"才换 `xiaoxiao`。也可以直接传 edge-tts 全名。
查当前可用：`python scripts/tts_build.py --list-voices`。

## 时长换算（云扬 +5%，实测）

按含标点停顿的净语速 **5.1–5.9 字/秒** 估算：`字数 ÷ 5.5 ≈ 秒数`（云希与云扬差异 <5%）。

- 5 分钟 ≈ 1,500–1,600 字；10 分钟 ≈ 3,000 字
- 实测锚点：1,560 字 = 4:46；1,627 字 = 5:04

先定目标时长 → 反推每页字数，比写完再删快得多。每页 150–240 字比较舒服。

## 工作流

### 0. 前置检查

```bash
python -c "import edge_tts; print(edge_tts.__version__)"
ffprobe -version        # 取音频时长
ffmpeg -version         # 转码 / 拼接试听
```

装配与验证需要 **Windows + 本机 PowerPoint**（走 COM）。缺哪个先装，不要用替代方案硬凑。

### 1. 备注 → 口播稿.md（必须先给用户审）

备注 ≠ 可朗读文本。清洗规则：

- 删掉 `【约 1.5 分钟】`、`【要点】` 这类排期/结构提示
- 删掉「老师如果问…，回答是…」「可能被追问…」这类只给讲者看的旁白
- 数字用阿拉伯数字，单位写中文（`2.75 米每秒`、`5 兆帕`、`4.8 微秒`），不要写 `m/s`、`kg/m³`
- 不用括号、斜杠、箭头，避免读错
- 一页一段，段内用短句；公式/推导只留结论

每页给**字数 + 实测时长**两个数，用户才能判断节奏。格式见 `references/script-format.md`。

### 2. 合成

```bash
python scripts/tts_build.py --md 口播稿.md --out audio --merge-preview 口播稿-试听.mp3
```

产出 `audio/p01.wav…`、`audio/manifest.json`（页序/字数/时长），可选整篇试听 mp3。脚本同时核对时长 > 1 s、非静音、字/秒落在 3–8 之间，异常会点名。

### 3. 装配

```bash
python scripts/assemble.py --pptx 原稿.pptx --audio audio --ppsx 成品-配音版.ppsx --update-pptx
```

脚本按固定顺序执行（顺序不能改）：

1. 每页清空旧动画节点与旧媒体 → `AddMediaObject2` 嵌入 wav，放在页面右下角 8×8 点（**必须在画布内**）
2. `PlaySettings.PlayOnEntry = True` 催生媒体动画节点（单独用它不放音，但没有它就改不了触发方式）
3. `SlideShowTransition.AdvanceOnTime = True`，`AdvanceTime = 时长 + 0.2`
4. **重新打开一次**文件，把 `TimeLine.MainSequence.Item(k).Timing.TriggerType = 3`（上一动画之后）
5. `SlideShowSettings.AdvanceMode = 2`（使用排练计时）
6. 保存 → 直接改 XML，把残留的 `delay="indefinite"` 全部改成 `delay="0"`
7. 再次打开 → `SaveAs(ppsx, 28)` → 打印审计表（未修复页必须为"无"）

`--update-pptx` 会把修好的版本覆盖回原 pptx，让"可编辑版"和 `.ppsx` 行为一致。

### 4. 验证（不能省）

```bash
python scripts/verify_show.py --file 成品-配音版.ppsx --seconds 60 --min-advances 2
```

真的跑一次放映、**不做任何输入**、轮询当前页码。看到类似

```
t=  1.5s 第 1 页
t= 18.6s 第 2 页
t= 57.3s 第 3 页
```

才算通过。只看 `PlayOnEntry = -1`、`AdvanceTime` 这类属性值**不算验证**——它们可能是假象（见下）。

### 5. 交付整理

单独建当月文件夹（如 `202612/`），放：成品 `.ppsx`、可编辑 `.pptx`、`口播稿.md`、`口播稿-试听.mp3`、`说明.txt`、备份。`说明.txt` 写清音色/语速/节奏/总时长、改稿流程、放映注意事项（放映中不要点鼠标）。

## 三个必须记住的坑

1. **只设 `PlaySettings.PlayOnEntry` 不会自动播放**：属性回读是 `-1`（看着像成功），XML 却仍是 `nodeType="clickEffect"` + `delay="indefinite"`，放映要按一下才播。它的作用只是催生动画节点；真正改成自动必须再走 `TriggerType = 3` + XML 抹掉 `delay="indefinite"`，且**改 TriggerType 之前要重新打开一次文件**，否则节点还没生成。
2. **`presProps.xml` 的 `<p:showPr useTimings="0">` 会让所有 advTm 失效**：表现为"每页都得手动翻"。设 `AdvanceMode = 2` 后会变成 `<p:showPr>`（即使用计时）。
3. **`.ppsx` 必须 `SaveAs(path, 28)`**：39 / 40 在这版 PowerPoint 上是"看起来成功、其实没写文件"。存完检查 `[Content_Types].xml` 里有 `presentationml.slideshow.main+xml`。

排查步骤与 XML 证据见 `references/pitfalls.md`。
