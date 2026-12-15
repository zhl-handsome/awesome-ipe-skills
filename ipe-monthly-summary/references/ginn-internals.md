# ginn 内部协议

系统是 2018 年写的老 PHP：Apache 2.2 + PHP 5.3，页面声明 `charset=gbk`，没有 API、没有 CSRF token，全靠表单。下面的行为都是用真实请求验证过的；改脚本前先读这一页。

## 页面地图

| 路径 | 作用 |
|---|---|
| `/ginn/index.php` | 框架页（frameset），左侧菜单 + 主区 |
| `/ginn/login.php` | 登录表单；登录成功回「登陆成功，正转入主窗口」 |
| `/ginn/left_menu.php` | 左侧菜单。**常返回 HTTP 500 但正文完整**，忽略状态码 |
| `/ginn/yueduzongjie_list.php` | 月度总结列表：年月 / 姓名 / 评价状态 / 操作 |
| `/ginn/yueduzongjie.php?serial=N` | 编辑页。`serial=-1` 为当月新建，`N>0` 为已有记录 |
| `/ginn/yueduzongjie_detail.php?serial=N` | 记录详情，发表后给人看的那一页 |
| `/ginn/yueduzongjie_detail_more.php` | 最近三个月汇总 |
| `/ginn/ueditor/php/controller.php?action=...` | UEditor 后端：`config` 取配置，`uploadimage` 传图 |

## 登录

```
GET  /ginn/login.php                       -> Set-Cookie: PHPSESSID=...
POST /ginn/login.php                       Content-Type: application/x-www-form-urlencoded
     js_autodetect_results=0
     user_id=<账号>
     password=<密码>
     login=登  录          # 按钮值，两个空格；GBK 编码后 percent-encode
```

- 所有中文字段一律 **GBK** 编码再 percent-encode；UTF-8 会变成乱码账号。
- 成功判定：响应正文含「登陆成功」；失败会回到登录页。
- 同一会话（PHPSESSID）随后访问所有页面都有效；`user_id` 从会话取，不在表单里传。
- 登录页 `login.php` 里那个 `js_autodetect_results` 是 Weblogic 时代的遗留，固定传 0。

## 月度总结：新建与更新

列表页每行一个月，`操作` 列给链接：

- 已有记录：`yueduzongjie.php?serial=9317`（真实 serial）
- 当月未填：`yueduzongjie.php?serial=-1`

`serial` 取值决定行为：

| serial | 编辑页 | 保存时 |
|---|---|---|
| `-1` | 空白表单，标题是当月 | 插入一条新记录 |
| `>0` | 载入该记录内容 | 更新该记录 |
| `0` | 返回「不能编辑非本人的总结」 | — |

**新建后要回列表页再取一次真实 serial**，否则第二次保存又会插一条重复记录。

编辑页表单字段：

| 字段 | 说明 |
|---|---|
| `key_work` | 研究方向/分工，前端校验 5–40 字（只校验长度，不校验内容） |
| `year_month` | 隐藏域，形如 `2026-12` |
| `serial` | 隐藏域，-1 或真实 serial |
| `save` | 按钮值「保存」，服务端只看这个键是否存在 |
| `month_summary` | 月度工作总结，UEditor 富文本，收原始 HTML |
| `next_month_plan` | 下月工作计划及意见建议，同样收 HTML |

提交：

```
POST /ginn/yueduzongjie.php?serial=<serial>     # query 里的 serial 和表单里的一致
Content-Type: application/x-www-form-urlencoded
```

**成功判定**：响应 200，正文是「提示信息」跳转页（`location='yueduzongjie_list.php'`）。保存失败时它会把空白编辑页重新渲染一遍，HTTP 也是 200，所以只能按正文判定，不能看状态码。

## 图片

UEditor 接口，配置在 `controller.php?action=config`：

```
POST /ginn/ueditor/php/controller.php?action=uploadimage
     multipart/form-data，文件字段名 upfile
->   {"state":"SUCCESS","url":"/ginn/upload/image/202612/1514252852.png",
     "title":"...","original":"...","type":".png","size":274122}
```

- 允许 png/jpg/gif/bmp/tif，上限 20 MB。
- **服务端不做压缩**：配置里写着 `imageCompressBorder: 600`，但实测原图 3.9 MB 会原样存下来，所以本地先压到 1100 px，否则读者打开月报要等十几秒。
- 返回的 `url` 是站点绝对路径（`/ginn/upload/...`），页面在 `/ginn/` 下，`src` 直接用它即可。
- 图片存在磁盘上，不是数据库；换记录、改文字不会动已上传的图。

## 详情页核验

提交后用 `yueduzongjie_detail.php?serial=N` 回读：

- `<img` 数量应等于本次上传的图数（详情页本身没有其他图片）；
- `key_work` 文本应能在页面里找到；
- 标题形如 `[ 姓名 ] 月度总结（2026-12）`；
- 列表页该月应只有一行（重复提交会多行，靠 `serial` 判断）。

## 踩过的坑

1. **`&` 被吞**：某些环境（PowerShell 里拼字符串、部分 shell 包装层）会把表单体里的 `&` 变成空格，服务端收到一个超长字段名，`$_POST` 为空，保存静默失败、页面原样重渲染。表单体只在 Python 里拼，或用文件 + `--data-binary @file`（先确认文件里有 0x26）。
2. **不要用 shell 拼中文**：命令行的编码转换会把 GBK 字符串改坏。所有中文都在脚本里处理。
3. **HTTP 500 不等于失败**：`left_menu.php` 稳定 500；部分页面 500 但正文正常。按正文判断。
4. **GBK 字符集窄**：`⁻ ³ ² ⅓ ℃ ✓ ✗` 都没有；`× ± ° ≤ → 、。「」` 有。写之前先想好替代写法（`^3`、`℃` 换成 `K`）。
5. **页面重渲染示例**：保存失败时编辑页会把 `value=''` 重新给出来，看起来像「点了没反应」。看到空白表单就是没存上。
6. **不要并发提交**：没有事务，同一个月并发提交会出两条记录，且没有删除入口（按钮被注释掉了），只能改。
