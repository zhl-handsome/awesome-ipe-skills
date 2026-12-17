# wiki 页面能力清单（实测）

站点把 Markdown 当 HTML 原样输出，所以一页 wiki 基本等于「一张静态网页 + 登录/评论/附件」。下面这些都在 2026-12 用无头 Chrome 在真实页面上点过、断言过，不是猜的。

## 能力总表

| 能力 | 实测 | 前提 / 备注 |
|---|---|---|
| 内嵌 iframe（别的内网服务） | ✅ | 对方不能有 `X-Frame-Options` 或 CSP `frame-ancestors`；156 的 8091/8092 都可以 |
| WebAudio 合成音效 | ✅ | 不需要音频文件；必须在用户手势（点击）里创建 `AudioContext` |
| Canvas 画板 + 导出 PNG | ✅ | `canvas.toDataURL()` → `<a download>`，实测能下 |
| Blob 生成并下载文件 | ✅ | CSV 加 `\ufeff` BOM，Excel 打开不乱码；用完 `revokeObjectURL` |
| localStorage | ✅ | 只在当前浏览器/域名下有效，换人换机就没了 |
| SVG 动画 / SMIL / CSS 动画 | ✅ | 纯前端，不需要任何库 |
| ECharts / three.js / MathJax / GenUI | ✅ | 见 [rich-content.md](rich-content.md) |
| fetch 跨域调内网 agent | ✅ | 对方 `Access-Control-Allow-Origin` 要覆盖 wiki 源；预检要放行 `content-type` |
| WebGL（three.js） | ✅ | 无头 Chrome 用 SwiftShader 也能渲染 |
| 拖拽文件进页面（File API） | 预期可用 | 没单独压测；`dragover` + `FileReader` 即可 |
| `navigator.clipboard` 复制 | ❌ | wiki 是 http，不是安全上下文；用 `document.execCommand('copy')` 兜底 |
| Service Worker / Notification / 摄像头 | ❌ | 都需要 https 或 localhost，http 页面拿不到 |
| 多人共享的持久状态 | ❌ | 没有后端；要共享就接一个常驻 agent（见 [agent-and-llm.md](agent-and-llm.md)） |

## iframe：把别的服务嵌进来

```html
<iframe src="http://<service-host>:<port>/"
        style="width:100%;max-width:900px;height:620px;border:1px solid #dee2e6;border-radius:8px;"
        loading="lazy" title="工作台"></iframe>
```

- 先 `curl -I` 看对方响应头：有 `X-Frame-Options: SAMEORIGIN/DENY` 就嵌不了；CSP 里的 `frame-ancestors` 同理。
- 嵌入等于把对方整页资源拉进 wiki，首屏体积按对方算；重应用给 `loading="lazy"` 并提醒「首次打开要等」。
- 一个文档可以拼多个 iframe，当组内服务门户。
- 混合内容：wiki 本身是 http，嵌 http 没问题；哪天 wiki 上 https，http iframe 会被浏览器拦。

## 页面内文件操作

```js
// 导出 CSV（Excel 不乱码）
var blob = new Blob(['\ufeff' + rows.join('\r\n')], {type: 'text/csv;charset=utf-8'});
var a = document.createElement('a');
a.href = URL.createObjectURL(blob);
a.download = 'table.csv';
a.click();
setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);

// 导出 PNG
var img = document.createElement('a');
img.href = canvas.toDataURL('image/png');
img.download = 'canvas.png';
img.click();
```

- 同一条路可以导 JSON、Markdown、SVG 字符串；PDF 要额外引库（可以走 rich-upload）。
- 下载是浏览器行为，页面不需要任何服务端支持。

## 状态与边界

- `localStorage` 可以记住阅读偏好、折叠状态、上次查询的工况；但**换人换机就没有**。
- 想要「所有人看到同一份状态」，必须接 agent；页面自己存不了。
- 社区版 Chrome 对 http 页面禁用 `navigator.clipboard.writeText`；复制按钮用 `execCommand`，并在失败时提示手动复制。

## 验收方式

和富内容一样，不能只看 HTTP 200：

- 无头浏览器带登录 cookie 打开页面；
- iframe：断言 `page.frames` 里出现目标 URL；
- 音频：点击后断言页面里设置的就绪标志 / 无异常；
- 画板与下载：模拟拖拽后比较 `toDataURL` 长度，用 `expect_download` 收文件；
- localStorage：点击 → `reload()` → 断言状态还在；
- 全程收集 `pageerror`，要求为空。

## 案例：把别人的工作台收进来

一个内网工作台（FastAPI + 单页应用）可以两种方式并存：

1. **iframe 整页嵌**——保留它全部交互；
2. **页面里 fetch 它的 API**——只取自己关心的数字，渲染成 KPI 卡 / 表格，轻量。

两种都要求：服务常驻、CORS 放行、读者网段可达。先 `GET /agent/health` 探活，再 `POST` 业务接口；返回字段名以对方文档为准（例如列表类接口可能叫 `items` 而不是 `matches`）。
