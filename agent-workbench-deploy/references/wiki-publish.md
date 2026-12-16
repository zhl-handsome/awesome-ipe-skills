# wiki 发布：把工作台嵌成一个板块页面

目标：内网 wiki 上一个可被同事直接打开的页面，正文只有一段 `iframe`，指向已部署的节点服务；匿名可读、改版可刷新。

## 1. 发布前先确认三件事

1. **板块投稿配额**：站点常按"每人每板块 N 篇"限制，超了会在页面显示"投稿数已达上限"，POST 新建返回 200 但页面跳回列表、文档并未创建。先查（脚本里 `board_state` / 板块页的"禁止投稿"按钮）。
2. **slug 去重规则**：站点按标题全局生成 slug。"我的空间"里若已有一篇同名副本，板块新文档 slug 会自动变成 `<name>-2`。slug **不能改**，只能删掉重建；而**板块文档只有管理员能删**（`POST /wiki/<slug>/delete` 对普通账号返回 403）。想让 URL 干净：先删空间副本（空间页可删），再让管理员删板块页，然后重建。
3. **正文 HTML 是否被过滤**：多数自建 wiki 不过滤正文 HTML（`<iframe>` 可直接用）。发布后立刻用无头浏览器回读验证，不要只看编辑框。

## 2. 页面正文

```markdown
<iframe src="http://<node-ip>:<port>/?v=<版本号>" title="<应用名>"
        loading="lazy" referrerpolicy="no-referrer"
        style="width:100%;height:1220px;border:1px solid #d8dee7;border-radius:8px;background:#fff;display:block"></iframe>
```

- `?v=` 版本号用于穿透浏览器缓存；应用侧同时给 HTML/JS 发 `Cache-Control: no-store`，双保险
- 高度按应用首屏给（1000~1300 px），太矮会双层滚动
- 只想放说明 + 链接时，先发"我的空间"页当草稿（私有），验收完再发板块

## 3. 发布脚本模式

`scripts/publish_iframe.py`（本仓库）是模板：

1. 读账号配置（环境变量或工作区 `.vpeg.env`），登录
2. 若目标板块已有同名文档 → `update`（标题+正文）；否则 `create`
3. 新建后站点可能不回跳文档页 → 回列表按标题认领 slug
4. 打印最终 URL，并把 URL 写入 `.slug.txt` 供后续验收脚本读取

要点：

- **幂等**：重跑不应产生第二篇（先按标题查）
- **失败要显式**：配额不足、403 删除、登录失败都要打印站点返回，而不是"操作成功"
- 正文用**无 BOM UTF-8**写入；表单 POST 时 `title/content` 都要 urlencode

## 4. 验收（必须带登录 cookie 开真浏览器）

```python
# scripts/verify_embed.py 的核心断言
frame = [f for f in page.frames if f.url.startswith(iframe_src)]
frame.wait_for_function("window.__ready === true", timeout=120_000)
frame.wait_for_selector("#kpis .kpi")
assert frame.locator(".kpi-value").nth(2).inner_text()  # 具体数字，不是"页面存在"
```

- 断言 **iframe 内的应用初始化完成**（前端暴露 `window.__ready`），而不是仅断言 `<iframe>` 元素存在
- 采集 `page.on("pageerror")`，控制台有错即失败
- 截图留档：整页 + iframe 区域各一张
- 匿名可读性单独验证：不带 cookie `GET` 页面，正文里应含标题与 iframe `src`

## 5. 常见坑

| 现象 | 根因 | 解法 |
|---|---|---|
| 新建返回 200 但文档没出现 | 板块配额已满，服务端拒绝并跳回列表 | 先查配额；管理员提额后再发 |
| slug 带 `-2` | 标题全局去重，空间里同名副本先占了名字 | 删空间副本 + 管理员删板块页 → 重建 |
| iframe 空白，但直连节点正常 | 看页面的人访问不到节点网段 | 让目标网段做反向连通测试；或把服务挪到同网段 |
| 改了正文刷新没变化 | 浏览器缓存 | iframe `?v=` 递增 + 应用侧 `no-store` |
| 页面里的脚本报 `\ufeff` 相关错误 | `.env`/正文带 BOM | 无 BOM 写入 |
| 403 删除失败 | 板块文档仅管理员可删 | 让管理员删；脚本要显式报错，不可静默重试 |
