# 自动播放/自动翻页的坑与排查

症状：`.ppsx` 双击进放映后，**每页都要按一下空格才开始播**，翻页也要手动点。
用户报这个问题时，先别改参数，按下面的顺序查 XML。

## 1. 音频是"单击播放"而不是"自动播放"

打开 `ppt/slides/slideN.xml`，看 `<p:timing>` 里的媒体节点：

```xml
<!-- 坏：单击才播 -->
<p:cTn id="5" presetID="1" presetClass="mediacall" presetSubtype="0"
       fill="hold" nodeType="clickEffect">
  <p:stCondLst><p:cond delay="0"/></p:stCondLst>
...
<p:cMediaNode vol="80000" showWhenStopped="0">
  <p:cTn id="7" fill="hold" display="0">
    <p:stCondLst><p:cond delay="indefinite"/></p:stCondLst>
```

```xml
<!-- 好：进页即播（上一动画之后） -->
<p:cTn id="5" ... nodeType="afterEffect">
  <p:stCondLst><p:cond delay="0"/></p:stCondLst>
...
<p:cMediaNode ...><p:cTn id="7" ...>
  <p:stCondLst><p:cond delay="0"/></p:stCondLst>
```

关键：整页 `delay="indefinite"` 的个数应当为 **0**。每页通常剩 2 个（外层 click 组 + cMediaNode 内层）。

**为什么容易漏**：`Shape.AnimationSettings.PlaySettings.PlayOnEntry = True` 写完，
属性回读是 `-1`（看起来成功），但 XML 不变，放映时依旧单击播放。

它唯一的作用是**催生**那条 `mediacall` 动画节点：刚 `AddMediaObject2` 完，`TimeLine.MainSequence`
是空的，直接改 `TriggerType` 没有对象可改。完整三步是：

```
AddMediaObject2 → PlaySettings.PlayOnEntry = True（生成 clickEffect 节点）
                → 重新打开文件 → MainSequence.Item(k).Timing.TriggerType = 3
                → 把剩余 delay="indefinite" 改成 0
```

不重新打开就改 TriggerType，会"改了但 XML 没变"。

## 2. 整个文件忽略了排练计时

看 `ppt/presProps.xml`：

```xml
<p:showPr useTimings="0"> ... </p:showPr>   <!-- 坏：所有 advTm 失效 -->
<p:showPr> ... </p:showPr>                  <!-- 好：默认使用计时 -->
```

`useTimings="0"` 时，即使每页 `slideN.xml` 里写了
`<p:transition spd="med" advTm="17240"/>`，放映也不会自动翻页——这就是"必须手动点下一页"的原因，
而且这个开关和 `advTm` 是两个文件，很容易只查到后者。

修法：`Presentation.SlideShowSettings.AdvanceMode = 2` 后保存，PowerPoint 会把该属性去掉。

## 3. `.ppsx` 没真的存成 ppsx

`SaveAs(path, 39)` / `(path, 40)` 在本版 PowerPoint 上会"不报错也不写文件"。
用 `28`（ppSaveAsOpenXMLShow），并用 `[Content_Types].xml` 校验：

```text
application/vnd.openxmlformats-officedocument.presentationml.slideshow.main+xml
```

只改扩展名 `.pptx → .ppsx` 不行，内容类型还是 presentation，双击仍是编辑模式。

## 4. 媒体放在画布外可能不出声

`AddMediaObject2` 的 Left/Top 传负数（如 -500）虽然"看不到"，但存在画布外媒体不播放的风险。
稳妥做法：放在页面右下角 8×8 点（用 `PageSetup.SlideWidth/Height` 计算），
配合 `showWhenStopped="0"`（HideWhileNotPlaying）保持不可见。

## 5. 验证方式错了会得出"已修复"的错误结论

| 只查属性 | 结果 |
|---|---|
| `PlaySettings.PlayOnEntry` 回读 `-1` | 假象，XML 仍是 clickEffect |
| `SlideShowTransition.AdvanceTime = 17.24` | 只说明值写进去了，`useTimings=0` 时照样不生效 |

**唯一可信的验证**：真的跑一次放映、不做任何输入、轮询 `SlideShowWindows(1).View.CurrentShowPosition`，
看到 1 → 2 → 3 依次推进才算通过（见 `scripts/verify_show.py`）。

## 6. 快速对照实验

判断"是计时问题还是媒体问题"：

1. 删掉所有媒体、保留 advTm → 若还不翻页，就是 `useTimings` 的问题；
2. 新建 3 页空白 PPT、只设 `AdvanceTime = 3` → 若它能自动翻，说明本机 COM 放映链路正常，
   问题一定在目标文件里。

## 7. 交付前的审计清单

```
presProps : <p:showPr> 且无 useTimings="0"
slideN    : nodeType="afterEffect"，delay="indefinite" 计数为 0，advTm 与音频时长匹配
媒体      : 每页 1 条 wav，嵌入式（TargetMode="External" 计数为 0）
容器      : [Content_Types].xml 含 slideshow.main+xml
放映      : verify_show.py 至少观察到 2 次自动翻页
```
