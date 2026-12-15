# 带录音的月报 PPT（ppsx）

组会月报常要「双击就能自己讲完」的稿子。这类附件不是普通 pptx，是**内嵌旁白 + 自动翻页**的 `.ppsx`。生成规则不在本技能里，走 **`ppt-narration-tts`** 技能；这里只记它和 VPEg WiKi 的接缝。

## 什么时候需要

- 用户说「月报要带录音」「要能自己放」「老师点开就能听」
- 现有附件是 `.pps`/`.pptx` 且没有音频，而评价区有人问「怎么没有声音」

普通汇报 pptx 也能传，但别把没配好的 pptx 冒充成配音版——放映时不出声比没有更尴尬。

## 生成流程（照 ppt-narration-tts 走）

1. **备注 → 口播稿.md**：清掉 `【约 1.5 分钟】`、`【要点】`、「老师如果问…」这类只给讲者看的字；数字写阿拉伯数字、单位写中文（`2.75 米每秒`、`4.8 微秒`）。**先给用户审一版**再合成
2. **合成**：`python scripts/tts_build.py --md 口播稿.md --out audio --merge-preview 口播稿-试听.mp3`
3. **装配**：`python scripts/assemble.py --pptx 原稿.pptx --audio audio --ppsx 成品-配音版.ppsx --update-pptx`
4. **验证**：`python scripts/verify_show.py --file 成品-配音版.ppsx --seconds 60 --min-advances 2`，看到逐页推进的时间戳才算过
5. **传**：`python vpeg.py upload <slug> 成品-配音版.ppsx`

默认音色 `zh-CN-YunyangNeural`（云扬，男声）、语速 `+5%`；用户没说要女声就别换。每页 150–240 字，按 5.5 字/秒估时长。

## 接到 wiki 上的四条规矩

1. **音频必须内嵌**，不能外链。别人在 wiki 里点「放映」是用 `ms-powerpoint:` 协议打开服务器上的文件，外链音频必然丢
2. **只传 `.ppsx`**：`.ppsx` 双击即放映，符合「自己讲完」的用法；同时把可编辑 `.pptx` 也传一份，方便别人改
3. **文件名跟板块里的习惯一致**：`姓名-月份总结.ppsx`（现有附件都是这个格式），别用 `最终版-v3-真的最终` 这类名字
4. **大小**：整篇控制在几十 MB；页数多就先压图，不要靠降音质——旁白糊了等于没做

传完在文档页点一次「放映」按钮验证：能起、能翻页、有声音。只看附件列表里文件名对不对不算验证。

## 三个必须记住的坑（来自 ppt-narration-tts）

1. 只设 `PlaySettings.PlayOnEntry` **不会自动播放**：属性回读是 `-1` 像成功，XML 里仍是 `clickEffect` + `delay="indefinite"`。要再走 `TriggerType = 3`、改之前**重开一次文件**、最后把 XML 里的 `delay="indefinite"` 全改成 `delay="0"`
2. `presProps.xml` 里 `<p:showPr useTimings="0">` 会让所有翻页计时失效，表现为每页都要手点；设 `AdvanceMode = 2` 才会变成 `<p:showPr>`
3. `.ppsx` 必须 `SaveAs(path, 28)`；用 39/40 会「看起来成功、其实没写文件」，存完查 `[Content_Types].xml` 有没有 `presentationml.slideshow.main+xml`

装配和验证都要 **Windows + 本机 PowerPoint**（COM）。缺就先把环境弄好，不要用别的库凑一个看起来像的 ppsx。

## 交付目录

```
202612/
  张浩磊-12月总结.ppsx      成品，传 wiki
  张浩磊-12月总结.pptx      可编辑版，也传
  口播稿.md                 每页字数 + 实测时长
  口播稿-试听.mp3           整篇试听，给用户过一遍
  说明.txt                  音色/语速/总时长/改稿流程
```

没有音频播放环境的人只能看 `说明.txt`，所以总时长、音色、每页节奏要写清楚。
