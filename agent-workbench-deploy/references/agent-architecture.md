# 生成：单页 Web + FastAPI 的科研工作台

目标形态：一条 `python run.py` 起服务，浏览器打开就是完整界面；后端内存里常驻数据与模型，接口按"页面当前状态"返回图表 option 与三维模型。

## 1. 目录骨架

```
project/
├── run.py                 # uvicorn.run(app, host, port)，读 .env
├── <pkg>/                 # 后端包（可拆为 config / dataset / charts / figures / api）
│   ├── config.py          # 所有路径、端口、密钥都走环境变量，给出 Windows/Unix 双默认
│   ├── dataset.py         # 数据加载 + 查询/插值/聚合
│   ├── charts.py          # 只产出 ECharts option（纯 dict，可序列化）
│   ├── figures.py         # matplotlib 静态图（导出 PNG / wiki 底图）
│   └── server.py          # FastAPI 路由：/health、/api/...、/static
├── web/                   # 单页前端（index.html + app.js + 本地 echarts/three）
└── .env.example           # 配置模板，真实 .env 不入库
```

要点：

- **配置全部走环境变量**：`<APP>_DATA_CSV`、`<APP>_CACHE_DIR`、`<APP>_MODEL_PATH`、`<APP>_LLM_BASE`…。部署到不同机器只改 `.env`，不改代码。
- **`/health` 要有诊断价值**：返回每个关键路径是否存在、样本数、模型是否加载、LLM 是否可用、启动耗时。排障时第一眼就够。
- **前端库本地化**：echarts / echarts-gl / three.js 下载到 `web/`，由 FastAPI 的 `StaticFiles` 提供。内网部署不能依赖 CDN。

## 2. 前端写法（单页，无打包）

- `index.html` 只放结构 + CSS；逻辑放 `web/app.js`，用 `<script src="/static/app.js">` 引入。**不要把几百行 JS 内联在 HTML 里**：改一次前端就要动大盘文件，且容易误删。
- 页面状态集中一个对象（`S.params`），所有图表由 `render*()` 从接口返回值重绘；接口用"当前状态"整体查询（`POST /api/dashboard` 返回全部区块），避免前后端状态不同步。
- ECharts option 在服务端生成，通过 `JSONResponse` 下发；`formatter` 这类函数字段用字符串下发，前端用 `revive()` 还原为函数。
- 页面与 `app.js` 返回 `Cache-Control: no-store`（大库仍可缓存），否则改完刷新看不到效果。
- 中文单位、上下标：HTML 用 `<sub>`，ECharts 轴名用富文本 `{s|下标}` + `nameTextStyle.rich`（2D 与 echarts-gl 的 3D 轴名都支持）。

## 3. 数据与模型

| 问题 | 做法 |
|---|---|
| 数据量大、启动慢 | 启动时一次性加载进内存，并把派生结构（插值器、缓存）pickle 到 `data/cache/`，命中则跳过重建 |
| 需要"任意连续工况" | 在离散样本上做多维插值（如 B 样条），节点值必须等于原样本，便于解释 |
| 需要三维场 | 服务端把网格裁成多边形/点云，导出 GLB（二进制），前端 `GLTFLoader` 直接加载；按"算例 + 高度"做缓存 |
| 需要预测 | 本地训练轻量模型（sklearn）落盘 pkl；**pkl 与目标机 sklearn 主版本必须一致** |
| 需要优化 | PSO/MOPSO 直接在后端跑，返回收敛曲线与帕累托前沿；候选解要能一键写回参数 |

## 4. 接大模型（可选）

- 走 OpenAI 兼容网关（`/v1/chat/completions`），工具用 JSON Schema 描述，后端实现 `run_tool(name, args)` 闭环。
- 必须设**工具调用轮数上限**，末轮强制 `tool_choice: "none"` 让模型出文字答案，否则会无限调工具。
- 网关不可用时降级：用规则/关键词做意图解析 + 模板化解读，保证"没有大模型也能用"。
- **内部信息不外露**：喂给模型的工具结果里删掉算例目录名、文件路径；回复再过一层 `scrub()`（正则替换算例名/模型实现名）兜底。

## 5. 自检清单（本地）

```bash
python run.py &
curl -s localhost:<port>/health | head -c 400
curl -s -X POST localhost:<port>/api/<main> -H 'Content-Type: application/json' -d '{...}'
```

- [ ] `/health` 中数据路径全部 `exists: true`
- [ ] 主接口 < 1 s（大图另计）
- [ ] 无头浏览器打开页面无 console error
- [ ] 前端改动能即时生效（`no-store`）
