# 接 agent 与大模型：把 wiki 当成前端

这篇是 [rich-content.md](rich-content.md) 的延伸：正文能跑脚本之后，把「活的后端」接进来——一个自己部署的 HTTP agent，需要时再由它调用大模型。所有内容都在 2026-12 用真实服务验证过；部署和调用方式与具体业务无关，换领域也能照抄。

## 什么时候值得接

- 页面上的交互需要**数据之外的东西**：查知识库、算一个值、调外部服务；
- 问题说法很多，规则匹配覆盖不了，需要**大模型做意图解析**；
- 你希望知识/逻辑留在服务端，页面只负责展示。

形态固定是：**浏览器 fetch → 你的 agent → 知识库 / 大模型 → 结构化结果 → 页面渲染成组件**。

## 一、部署一个 agent

最小可用形态（FastAPI）：`GET /health` 自检、`POST /agent/run` 统一入口、CORS 放行、配置全走环境变量。

```python
# app.py —— 骨架，按需替换 _do_* 的实现
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"],  # 生产改成 wiki 的域名
                   allow_methods=["*"], allow_headers=["*"])

class Ask(BaseModel):
    task: str | None = None

@app.get("/agent/health")
def health():
    return {"status": "ok", "llm": bool(os.environ.get("LLM_BASE"))}

@app.post("/agent/run")
def run(body: Ask):
    return {"status": "success", "action": "help",
            "result": {"what_i_can_do": ["示例"]}, "meta": {"elapsed_ms": 1}}
```

启动与常驻（Windows）：

- 手动：`run.bat` 里 `python app.py`，只适合临时用；
- **计划任务**：登录时运行 `run.bat`，不开窗口，最省事；
- **NSSM 服务**：开机自启、崩了自动重启，适合长期给人用。

判断常驻是否成功，只看一条：`curl http://<agent-host>:<port>/agent/health` 返回 200。**从目标网段测**——在你本机能通不代表同事能通。

配置项一律放 `.env`（并确认 `.gitignore` 里有它）：

```ini
AGENT_HOST=0.0.0.0
AGENT_PORT=8091
LLM_BASE=http://<gateway>:3000/v1
LLM_MODEL=<instruct-model>
LLM_API_KEY=***            # 只写这里，别写进页面、别进仓库
LLM_TIMEOUT=15
```

## 二、页面侧怎么接

```js
var resp = await fetch('http://<agent-host>:8091/agent/run', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ task: question })
});
var json = await resp.json();
if (json.status !== 'success') throw new Error(json.error?.message || '接口错误');
```

- 拿不到结构化结果就显示**可操作的错误**（「agent 没起 / 网段不通 / CORS」），不要只写「失败」；
- 渲染一律 `textContent`，不要拼 `innerHTML`；
- 注意混合内容：https 页面调 http 接口会被浏览器直接拦掉，两边协议要一致。

### 嵌入别人的工作台

如果对方是一个完整的单页应用（不是只给 API），可以直接用 iframe 整页收进来，比在页面里重建界面省事：

```html
<iframe src="http://<service-host>:<port>/" loading="lazy"
        style="width:100%;max-width:900px;height:620px;border:1px solid #dee2e6;border-radius:8px;"></iframe>
```

- 先 `curl -I` 看响应头：有 `X-Frame-Options` 或 CSP `frame-ancestors` 就嵌不了；
- 会加载对方全部资源，重应用给 `loading="lazy"` 并提前说明首屏时间；
- 两种方式可以并用：iframe 给人操作，`fetch` 只取几个关键数字渲染成 KPI 卡。

## 三、用大模型做意图解析

规则优先，解析不了再问模型，模型也不行就兜底当关键词搜索：

```
明确问法 → 规则（快、确定）
         → 大模型（自由问法）
         → 关键词搜索（兜底，别直接报错）
```

返回里带 `meta.intent_source`（`rule` / `llm` / `fallback`），页面显示出来，排查时一眼看出是谁解析的。

### 网关与协议

常见两类，先用 `GET <base>/v1/models` 看模型清单再选：

| 网关 | 端点 | 备注 |
|---|---|---|
| OpenAI 兼容（New API / vLLM / Ollama） | `POST /v1/chat/completions` | 最省事，`response_format: {"type":"json_object"}` 直接可用 |
| Anthropic 兼容 | `POST /v1/messages` | 请求体/鉴权头不同，需要单独适配 |

### 选模型

- **用 instruct 模型**（qwen 系的非 thinking 版本之类）。带思维链的模型会把 JSON 埋在 `reasoning` 字段里、`content` 为 `null`，`max_tokens` 还会被推理吃光——解析必失败。
- 参数：`temperature: 0`、`max_tokens: 200`、`response_format: {"type":"json_object"}`、超时 8–15 s。
- 实测本地网关一次解析 300–800 ms，可以接受；高频场景加缓存。

### 提示词与校验

```text
你是 <领域> 助手的意图解析器，只输出 JSON。
可选 action：describe_param（query=参数名）/ search_params（query=关键词，可含空格）/
             workflow（流程）/ help（能做什么）
判断不了就输出 {"action":"none"}。
```

服务端必须做校验：JSON 解析失败、`action` 不在白名单、`query` 为空 → 一律返回 `None`，交给规则兜底。**不要把模型输出直接塞进执行器。**

### 调用示例（httpx）

```python
import httpx, json, os

def parse(task: str):
    if not (os.environ.get("LLM_BASE") and os.environ.get("LLM_MODEL")):
        return None
    try:
        resp = httpx.post(
            os.environ["LLM_BASE"].rstrip("/") + "/chat/completions",
            headers={"Authorization": "Bearer " + os.environ.get("LLM_API_KEY", "")},
            json={"model": os.environ["LLM_MODEL"], "temperature": 0,
                  "max_tokens": 200, "response_format": {"type": "json_object"},
                  "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                               {"role": "user", "content": task}]},
            timeout=httpx.Timeout(connect=3, read=15, write=5, pool=3))
        data = json.loads(resp.json()["choices"][0]["message"]["content"])
    except Exception:
        return None
    if data.get("action") not in {"describe_param", "search_params", "workflow", "help"}:
        return None
    return data
```

## 四、安全边界

- key 只存在于 agent 的 `.env`；页面源码是公开的，key 写进页面等于泄露；
- `allow_origins: ["*"]` + 无鉴权 = 同一内网谁都能扫。只读知识库风险可控，**凡是写操作都必须加鉴权**；
- agent 绑 `0.0.0.0` 时注意防火墙，别让它出现在不该到的地方；
- 页面渲染 agent 返回的内容一律当文本，不拼 HTML。

## 五、故障排查

| 现象 | 先查什么 |
|---|---|
| 页面「调用失败」 | agent 是否在跑、端口、读者网段能否访问、CORS 预检 |
| 401 | key 过期/没配；网关侧配额 |
| 404 model not found | 模型名不对，先 `GET /v1/models` |
| 返回 `content: null` | 用了 reasoning 模型；换 instruct，或提高 `max_tokens` |
| 第一次特别慢 | 网关冷启动/排队；加 loading 与超时 |
| 浏览器控制台 CORS 报错 | `Access-Control-Allow-Origin` 没覆盖 wiki 域名 |
| https 页面调不动 | 混合内容被拦，改用 https 或同源代理 |

## 六、上线检查清单

- [ ] `/health` 返回 200，含知识库/模型配置状态
- [ ] 从目标网段 `curl` 通（不是只在本机测）
- [ ] 进程常驻（计划任务或服务），重启机器后自动起来
- [ ] `.env` 在 `.gitignore`，仓库和页面里搜不到 key
- [ ] 页面失败时给人看得懂的提示
- [ ] 模型输出经过白名单校验，未知 action 直接丢弃
