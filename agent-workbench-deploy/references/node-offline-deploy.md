# 节点部署：无外网、无 root、老系统

目标：把本地能跑的服务，装到一台 **CentOS 7 类老系统、只有普通账号、访问不了 pypi** 的节点上，常驻并开机自启。

## 1. 摸底（先做，两分钟）

```bash
for p in python3.12 python3.11 python3.10 python3 python; do
  command -v $p >/dev/null && echo "$p -> $($p -V 2>&1)"
done
ls -d /home/*/anaconda3 /opt/*python* 2>/dev/null
sudo -n true 2>/dev/null && echo SUDO_OK || echo NO_SUDO
for u in https://pypi.org/simple/ https://mirrors.aliyun.com/pypi/simple/; do
  echo "$u -> $(curl -sS -m 6 -o /dev/null -w '%{http_code}' $u)"
done
systemctl is-active firewalld 2>/dev/null; nproc; free -m | head -2; df -h /data1 /home
(exec 3<>/dev/tcp/127.0.0.1/<port>) 2>/dev/null && echo "port busy" || echo "port free"
```

判据：

- 有 Python ≥ 3.10 → 直接用它建 venv；只有 2.7 → 需要便携解释器
- 外网通 → 直接 pip；不通 → 离线 wheel 仓
- 有 sudo → 可以装 service；没有 → `nohup + ctl.sh + crontab`
- 端口 < 1024 且无 root → 换高位端口

## 2. 打 wheel 仓（联网机器上）

```powershell
.venv\Scripts\python.exe -m pip download -d wheels -r requirements.txt `
  --only-binary=:all: --platform manylinux2014_x86_64 --platform manylinux_2_17_x86_64 `
  --python-version 311 --implementation cp
```

- 平台标签按目标 glibc 选：CentOS 7（glibc 2.17）只能吃 `manylinux2014` / `manylinux1` / `manylinux2010`
- `uvicorn[standard]` 的 uvloop 带 `sys_platform != "win32"` 标记，在 Windows 上下载会被跳过 → 单独再下一份 uvloop
- 换镜像（清华/阿里）提速；若本机系统代理已失效，先 `set NO_PROXY=*` 再跑，否则会卡在 `getaddrinfo failed`

## 3. 目标机安装（用户态）

```bash
APP=/data1/<user>/<app>
tar xzf app-code.tar.gz -C "$APP"
tar xzf app-data.tar.gz -C "$APP/data"
~/anaconda3/bin/python -m venv --system-site-packages "$APP/.venv"
"$APP/.venv/bin/pip" install --no-index --find-links "$APP/wheels" -r "$APP/requirements.txt"
```

- **`--system-site-packages` 是省钱关键**：anaconda base 通常自带 numpy/pandas/scipy/matplotlib，继承即可；只把版本敏感的库（模型依赖的 sklearn 等）单独离线装进 venv
- 装完先自检：`python -c "import numpy, pandas, sklearn, ...; print(...)"`
- 复制/移动 venv 会失效（绝对路径写死）→ 换路径就重建，约 40 秒

## 4. 常驻与自启

`scripts/ctl.sh`（本仓库）就是模板：`start/stop/restart/status`，pid 文件 + 日志。

```bash
crontab -l | { cat; echo "@reboot /data1/<user>/<app>/ctl.sh start >/dev/null 2>&1"; } | crontab -
crontab -l | { cat; echo "*/5 * * * * /data1/<user>/<app>/ctl.sh start >/dev/null 2>&1"; } | crontab -
```

- `ctl.sh start` 必须**幂等**：pid 存活就直接返回，才敢挂到 `*/5`
- CentOS 7 可能没有 `ss`（iproute 未装）→ 端口探测用 `(exec 3<>/dev/tcp/127.0.0.1/$PORT)`
- Windows 前端机可再加 `scripts/watchdog.ps1`（HTTP 探活 + 拉起 + 90 秒防重入），计划任务每 5 分钟

## 5. 验收

```bash
curl -s http://127.0.0.1:<port>/health
(exec 3<>/dev/tcp/127.0.0.1/<port>) && echo ok
```

跨机验证（必须从另一台机器做，本机 curl 不过入站过滤）：

```powershell
Test-NetConnection <node-ip> -Port <port>
Invoke-WebRequest http://<node-ip>:<port>/health
```

再跑一次真实业务请求 + 无头浏览器加载页面，断言一个具体数字。

## 6. 常见坑

| 现象 | 根因 | 解法 |
|---|---|---|
| `pip install` 报找不到 uvloop | Windows 下载时平台标记被跳过 | 单独下载 uvloop 的 cpNNN manylinux wheel |
| 改了 `.env` 不生效 | PowerShell 写成 UTF-8 **带 BOM**，首行键名变成 `\ufeffKEY` | `tail -c +4 .env > tmp && mv tmp .env`，以后用无 BOM 保存 |
| `status` 显示 not listening 但服务在跑 | 没有 `ss` 命令 | 改用 `/dev/tcp` 探端口 |
| 模型反序列化报版本错 | 训练与运行 sklearn/numpy 主版本不一致 | 离线装同版本 wheel |
| 下载卡住、`getaddrinfo failed` | 系统代理指向已失效的本机端口 | 进程内 `NO_PROXY=*` 直连 |
| 防火墙放行后外部仍不通 | 两网段间无路由 | 先在目标网段做反向测试，必要时让网络侧加路由 |
