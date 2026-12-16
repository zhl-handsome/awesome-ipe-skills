#!/bin/bash
# 目标机离线安装模板：解包 → venv → 离线装依赖 → 自检 → 启动
# 用法：APP=/data1/$USER/app ./install-offline.sh
set -e

APP="${APP:-/data1/$USER/app}"
UP="${UP:-$APP/upload}"
PY_BASE="${PY_BASE:-$HOME/anaconda3/bin/python}"
PORT="${PORT:-8092}"
EXTRA_WHEELS="${EXTRA_WHEELS:-}"   # 可指向另一台已部署服务的 wheels 目录，复用公共依赖

echo "== 1. 解包 =="
mkdir -p "$APP/data" "$APP/logs" "$APP/wheels"
[ -f "$UP/app-code.tar.gz" ] && tar xzf "$UP/app-code.tar.gz" -C "$APP"
[ -f "$UP/app-data.tar.gz" ] && tar xzf "$UP/app-data.tar.gz" -C "$APP/data"
[ -f "$UP/requirements.txt" ] && cp -f "$UP/requirements.txt" "$APP/requirements.txt"
[ -f "$UP/ctl.sh" ] && cp -f "$UP/ctl.sh" "$APP/ctl.sh" && chmod +x "$APP/ctl.sh"
[ -f "$UP/.env" ] && cp -f "$UP/.env" "$APP/.env"

echo "== 2. venv（复用 base 的 numpy/pandas/matplotlib） =="
if [ ! -x "$APP/.venv/bin/python" ]; then
  "$PY_BASE" -m venv --system-site-packages "$APP/.venv"
fi
"$APP/.venv/bin/python" -V

echo "== 3. 离线安装 =="
LINKS="--find-links $APP/wheels"
[ -n "$EXTRA_WHEELS" ] && LINKS="$LINKS --find-links $EXTRA_WHEELS"
"$APP/.venv/bin/pip" install --no-index $LINKS -r "$APP/requirements.txt" 2>&1 | tail -5

echo "== 4. 依赖自检 =="
cd "$APP"
PYTHONIOENCODING=utf-8 "$APP/.venv/bin/python" - <<'EOF'
import importlib, sys
missing = []
for m in ("fastapi", "uvicorn", "httpx", "pydantic", "numpy", "pandas"):
    try:
        mod = importlib.import_module(m)
        print(m, getattr(mod, "__version__", "?"))
    except Exception:
        missing.append(m)
sys.exit(1 if missing else 0)
EOF

echo "== 5. 启动 =="
APP="$APP" PORT="$PORT" "$APP/ctl.sh" start
sleep 6
APP="$APP" PORT="$PORT" "$APP/ctl.sh" status || true

echo "== 6. 开机自启（幂等） =="
( crontab -l 2>/dev/null | grep -v "$APP/ctl.sh start"
  echo "@reboot $APP/ctl.sh start >/dev/null 2>&1"
  echo "*/5 * * * * $APP/ctl.sh start >/dev/null 2>&1"
) | crontab -
crontab -l | tail -3
