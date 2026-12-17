# 正文里的富内容：交互图、3D、公式、GenUI、接 agent

这份文档只讲一件事：**怎么在 VPEg WiKi 的正文里放「不是图片也不是附件」的东西**，以及各自的代价。全部行为都在 2026-12-15 用真实请求和浏览器验证过，不是推测。

先记住一个前提：这是**利用站点缺陷**，不是官方能力。站点哪天补上 HTML 消毒，下面整页都会失效。所以只在**自己的文档、自己的空间**里用。

页面级能力（iframe 嵌内网服务、WebAudio、Canvas 画板、Blob 下载、localStorage）不依赖上传资产，见 [wiki-capabilities.md](wiki-capabilities.md)。

## 速查

| 想放的东西 | 能不能 | 做法 | 主要代价 |
|---|---|---|---|
| 静态图、GIF 动图 | 原生支持 | `upload-image` | 体积 |
| ECharts 交互图 | 靠 HTML 不过滤 | 库按 PNG 上传，正文 `fetch` + `eval` | 约 1 MB 脚本 |
| 3D 模型（GLB） | 同上 | GLB 按 PNG 上传，three.js 渲染 | 首屏 7 MB 级 |
| LaTeX 公式 | 同上 | MathJax `tex-svg`（SVG 输出，无字体依赖） | 约 2 MB |
| GenUI（JSON → 组件） | 同上 | 正文放 spec，渲染器映射组件 | 组件库要自己写 |
| 调内网 agent | 同上 | `fetch` 跨域接口，结果映射成卡片/表格 | 依赖服务常驻 |

## 为什么能：三条实测结论

1. **服务端渲染 Markdown 时不过滤原始 HTML**。正文里写 `<div>`、`<canvas>`、`<iframe>`、`<script>`，详情页原样输出；页面没有 CSP（只有 `X-Frame-Options: SAMEORIGIN`），所以脚本会执行。
2. **`/vditor/upload` 按声明的 MIME 和文件名扩展名放行，不校验内容**。声明 `image/png`、文件名以 `.png` 结尾，就能把 `echarts.min.js`、`three.min.js`、`.glb` 模型存进 `/uploads/users/<id>/images/<uuid>.png`；GET 回来 Content-Type 是 `image/png`、字节数不变。扩展名不是 png/jpg/gif/webp/bmp 时会回「不支持图片文件」——`rich-upload` 会自动把非图片扩展名补成 `.png`。
3. **附件走的是另一条路，按 MIME 白名单**：`.html` 会 500「不支持的文件类型」，`.glb` 同样不行。所以模型和脚本只能走第 2 条。

对应的限制：

- ES module 会因为 MIME 是 `image/png` 被浏览器拒绝（module 脚本严格查 MIME），所以 three.js 用 **r147 的经典 UMD 脚本**，取回后用间接 `eval` 执行。
- 大段 HTML 在 Vditor 编辑器里打开会卡，改这类正文用 `vpeg.py update` 整篇覆盖，别手改。
- 上传的资产是**永久孤儿文件**：删文档不删 `/uploads/` 下的东西。

## 上传资产：`rich-upload`

```bash
python scripts/vpeg.py rich-upload lib/echarts.min.js --verify
# /uploads/users/59/images/6564af20-....png
```

- 默认 `--mime image/png`；`--name` 控制存下来的文件名；
- `--verify` 会在传完后 GET 一次，核对字节数；
- 走的是 `Vpeg.upload_image_as()`，`upload_image()` 现在是它的图片特例。

## ECharts

```html
<div id="echarts-demo" style="width:100%;height:340px;"></div>
<script>
window.__echartsLoad = window.__echartsLoad || (async function () {
  if (window.echarts) return;
  var src = await (await fetch('/uploads/users/<id>/images/<uuid>.png')).text();
  (0, eval)(src);           // 间接 eval：在全局作用域执行 UMD
})();
(async function () {
  await window.__echartsLoad;
  var chart = echarts.init(document.getElementById('echarts-demo'));
  chart.setOption({ /* 正常 ECharts 配置 */ });
  window.addEventListener('resize', function () { chart.resize(); });
})();
</script>
```

- 用 `window.__echartsLoad` 共享加载 Promise，避免两段脚本各 eval 一遍。
- 多段脚本要等它：`await window.__echartsLoad`。
- 大图表的 `toolbox.dataView` 可以把数据表打开，评审时有用。

## 3D：three.js + GLB

资产：`three.min.js`（r147 UMD）、`examples/js/loaders/GLTFLoader.js`、`examples/js/controls/OrbitControls.js`，全部 `rich-upload`；GLB 同样按 PNG 传。

```html
<div id="stage3d" style="width:100%;height:420px;"></div>
<script>
(async function () {
  var host = document.getElementById('stage3d');
  var base = '/uploads/users/<id>/images/';
  async function loadScript(f) { (0, eval)(await (await fetch(base + f)).text()); }
  await loadScript('<three>.png');
  await loadScript('<gltfloader>.png');
  await loadScript('<orbitcontrols>.png');

  var w = host.clientWidth || 720, h = 420;
  var renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(w, h);
  renderer.outputEncoding = THREE.sRGBEncoding;
  host.appendChild(renderer.domElement);
  var scene = new THREE.Scene(); scene.background = new THREE.Color(0xffffff);
  var cam = new THREE.PerspectiveCamera(35, w / h, 0.01, 1000);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x555566, 1.0));
  /* 平行光按 r147 的强度来，r155+ 的物理光照强度会过曝 */
  new THREE.GLTFLoader().load(base + '<glb>.png', function (gltf) {
    var root = gltf.scene; scene.add(root);
    var sphere = new THREE.Box3().setFromObject(root).getBoundingSphere(new THREE.Sphere());
    var dist = sphere.radius / Math.sin((cam.fov * Math.PI / 180) / 2) * 1.05;
    cam.position.copy(sphere.center)
       .addScaledVector(new THREE.Vector3(1, 0.55, 1).normalize(), dist);
    cam.near = Math.max(dist / 1000, 0.01); cam.far = dist * 10;
    cam.updateProjectionMatrix();
    var controls = new THREE.OrbitControls(cam, renderer.domElement);
    controls.target.copy(sphere.center); controls.enableDamping = true;
    if (gltf.animations.length) {
      var mixer = new THREE.AnimationMixer(root);
      mixer.clipAction(gltf.animations[0]).play();
    }
    window.__3dReady = true;
  });
  (function tick() {
    requestAnimationFrame(tick);
    renderer.render(scene, cam);
  })();
})();
</script>
```

- 相机距离按包围球算，不要手调；模型大小差异很大。
- r147 的光照强度和 r160 不一致：同一组灯在 r147 会明显过曝，强度取 r160 的 4~5 成。
- `OrbitControls` 挂上去就能拖拽/缩放；`AnimationMixer` 播模型自带动画。

## GIF（从 GLB 渲转盘）

GIF 是**原生支持**的动图：`upload-image` 直接传，页面里就动。渲染流程（本机有 Chrome 时）：

1. 本地起静态服务，`viewer.html` 里用 three.js 加载 GLB，暴露 `window.setTime(t)`；
2. Playwright 启动 `channel="chrome"`，参数带 `--use-angle=swiftshader --enable-unsafe-swiftshader`；
3. 逐帧 `canvas.screenshot()`，最后用 Pillow 合成：统一调色板（128 色）、32 帧、`duration=100`、`disposal=2`；
4. 560×420 的 32 帧转盘 GIF 约 0.9 MB。

注意：截图前把页面里的 `requestAnimationFrame` 停掉，否则 `page.screenshot()` 会因为持续动画等到超时。

## LaTeX：MathJax + SVG 输出

KaTeX 依赖十几个 woff 字体文件，借图片口传字体不可靠；用 **MathJax 3 的 `tex-svg.js`**（单文件 2 MB，SVG 输出把字形画成路径，**不需要字体**）。

```html
<div class="math-line">行内：\(c_s = \sqrt{k_B T / m}\)，\(E = mc^2\)。</div>
<div class="math-line">显示：$$\frac{\partial \rho}{\partial t} + \nabla\cdot(\rho \mathbf{u}) = 0$$</div>
<script>
window.MathJax = {
  tex: { inlineMath: [['\\(', '\\)']], displayMath: [['$$', '$$']] },
  svg: { fontCache: 'none' },
  startup: { typeset: false }
};
(async function () {
  var src = await (await fetch('/uploads/users/<id>/images/<mathjax>.png')).text();
  (0, eval)(src);
  await MathJax.startup.promise;          // 少了这句，typesetPromise 还不存在
  await MathJax.typesetPromise([].slice.call(document.querySelectorAll('.math-line')));
})();
</script>
```

- 公式放在**原始 HTML 块**里（`<div class="math-line">` 一行），避免 Markdown 把 `\sigma_{ij}` 的下划线当斜体；回读时确认正文里没有 `<em>`。
- `inlineMath` 只配 `\(...\)`，不要配 `$...$`，否则正文里的美元符号会被当公式。

## GenUI：JSON 描述 → 组件

思路：正文里放一段 `<script type="application/json">` 组件描述，后面一段渲染器把它变成真界面。组件类型控制在白名单里（`slider`、`select`、`button`、`metric`、`chart`、`table`），未知类型直接丢弃，避免坏配置把页面搞崩。

```html
<div id="genui-root"></div>
<script type="application/json" id="genui-spec">
{"title":"参数探索器","blocks":[
  {"type":"slider","id":"n","label":"颗粒数","min":20000,"max":111700,"value":60000},
  {"type":"metric","id":"speed","label":"预计加速比","suffix":"×"},
  {"type":"chart","id":"cmp","title":"耗时对比"}
]}
</script>
<script>
/* 读 spec → state → 逐块 renderBlock → 状态变化时 recompute() 画图表、刷指标 */
</script>
```

- 状态放一个对象，`input` 事件里改值再 `recompute()`；图表用 ECharts，数据来自 state。
- 「流式生成」可以模拟：按块 `setTimeout` 插入，每块淡入——就是「组件逐步长出来」的观感。
- 这还不是真 GenUI：真 GenUI 里 spec 是模型现场吐的。接模型那层见下一节。

## 接内网 agent（结构化接口 → 组件）

如果内网有一个返回结构化 JSON 的 HTTP 服务（例子：DEMMS 参数助手，`POST http://<agent-host>:8091/agent/run`，FastAPI，CORS `allow_origins=["*"]`），页面可以直接跨域调它，把 `result` 按 action 映射成卡片/表格/步骤列表：

```js
var resp = await fetch('http://<agent-host>:8091/agent/run', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ task: 'dt 是什么意思' })
});
var json = await resp.json();
if (json.status !== 'success') throw new Error(json.error.message);
// json.action: describe_param | search_params | workflow | help
```

已知的返回形状：

| action | `result` 结构 | 建议渲染 |
|---|---|---|
| `describe_param` | `matches[]`：key/file/group/name_zh/type/unit/default/desc_zh/examples | 参数卡（标题 + badge + 说明） |
| `search_params` | `items[]`（注意不是 matches）+ count/limit | 表格 |
| `workflow` | `steps[]`：step/title/goal/keys/notes | 有序列表 + 参数 chip |
| `help` | `what_i_can_do[]`、`actions{}` | 列表 + 表 |

要点：

- CORS 全开才免代理；没开的话必须在同网段放一个转发（页面源码里不能放 key）。
- 接口必须**常驻**：本机 `run.bat` 起的进程随终端关闭就没了，页面会变成「调用失败」。要给人长期看，做成计划任务或服务。
- 可信度：agent 返回的是知识库内容，渲染时一律 `textContent`，不要拼 `innerHTML`。
- 想让它「模型决定组件」：agent 一般已经提供 `/agent/tools`（OpenAI function calling schema），让模型先输出工具调用，页面再打 `/agent/tool` 取数据。

部署、常驻、CORS、模型选型和故障排查的完整版见 [agent-and-llm.md](agent-and-llm.md)。

### 让 agent 听懂自由问法

只靠关键词规则时，换个说法就答不上来。可以在 agent 侧加一层**大模型意图解析**：明确问法仍走规则（快、确定），规则解析不了再调 OpenAI 兼容接口，让它输出 `{"action": ..., "query": ...}`；调用失败或超时自动退回规则，最后兜底把整句当关键词搜索。配置全在 agent 的 `.env`（该文件应在 `.gitignore` 里）：

```bash
DEMMS_LLM_BASE=http://<gateway>:3000/v1
DEMMS_LLM_MODEL=<instruct 模型名>
DEMMS_LLM_API_KEY=...
DEMMS_LLM_TIMEOUT=15
```

- 返回的 `meta.intent_source` 会标 `rule` / `llm` / `fallback`，页面显示在状态行，排查时能看出是谁解析的。
- **别用带思维链的模型做意图解析**：`content` 可能是 null、正文全在 `reasoning` 字段里，`max_tokens` 还会被推理吃光。选 instruct 模型，并要求 `response_format: {"type":"json_object"}`。
- key 只放 agent 的 `.env`；不要写进 wiki 页面、不要提交进仓库。

## 验证：必须用真浏览器

HTTP 200 说明不了脚本跑没跑起来。带登录 cookie 开无头浏览器，断言三件事：就绪标志、元素数量、控制台无报错。

```python
import sys
sys.path.insert(0, r"...\vpeg-wiki-summary\scripts")
import vpeg_client as vc
from playwright.sync_api import sync_playwright

c = vc.Vpeg(); c.login()
url = c.wiki + c.path("交互能力测试-临时")
cookies = [{"name": k.name, "value": k.value or "", "domain": "172.16.1.34",
            "path": k.path or "/", "secure": bool(k.secure)} for k in c.jar
           if k.domain.endswith("172.16.1.34")]

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True,
                          args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    ctx = b.new_context(viewport={"width": 1000, "height": 900})
    ctx.add_cookies(cookies)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url, wait_until="load", timeout=120000)
    page.wait_for_function("window.__mathReady === true", timeout=60000)
    page.locator("#agent-ui").scroll_into_view_if_needed()
    page.get_by_role("button", name="dt 是什么意思").click()
    page.wait_for_selector("#agent-result .agent-card", timeout=20000)
    page.locator("#agent-ui").screenshot(path="wiki_agent.png")
    assert not errs, errs
```

- 交互要真的点：拖滑块断言指标变化，点按钮断言卡片出现，别只截图。
- 截图前冻结动画：`page.evaluate("window.requestAnimationFrame = function(){ return 0; }")`。
- 元素截图别带 sticky 导航栏：先 `scroll_into_view_if_needed()` 再截，或者直接截组件容器。

## 安全与维护

- **只碰自己的文档**。往别人页面塞脚本等于改别人的公开内容，授权也不行——那是署名问题。
- 站点没有 CSP，任何作者都能让页面执行任意脚本；这是站点的风险，不是你我的工具。别在页面上放来源不明的脚本。
- 资产体积要控制：一个 GLB 7 MB + 三套库 3 MB，首屏能到 10 MB；正式月报只放 GIF + 链接。
- 上传的 js/glb 以 `.png` 存在图片区，**可能被别人当图片引用**；命名和文档里都写清楚，别让人误用。
- 换站点策略（加 sanitize、改上传校验、改 CSP）后先重跑本文的验证脚本，再决定用不用。
