#!/bin/bash
# 用户态启停脚本模板（无 root / 无 systemd）
# 用法：./ctl.sh start|stop|restart|status
# 覆盖：APP=/path ./ctl.sh start   或   PORT=9000 ./ctl.sh status
APP="${APP:-$(cd "$(dirname "$0")" && pwd)}"
PIDFILE="$APP/logs/service.pid"
LOG="$APP/logs/service.log"
PORT="${PORT:-8092}"
PY="$APP/.venv/bin/python"

start() {
  mkdir -p "$APP/logs"
  if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    echo "already running, pid=$(cat "$PIDFILE")"
    return 0
  fi
  cd "$APP" || exit 1
  PYTHONIOENCODING=utf-8 nohup "$PY" -u run.py >> "$LOG" 2>&1 &
  echo $! > "$PIDFILE"
  sleep 6
  if kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    echo "started, pid=$(cat "$PIDFILE"), log=$LOG"
  else
    echo "start failed, see $LOG"; tail -30 "$LOG"; return 1
  fi
}

stop() {
  if [ -f "$PIDFILE" ]; then
    pid=$(cat "$PIDFILE")
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid"; sleep 2
      kill -0 "$pid" 2>/dev/null && kill -9 "$pid"
      echo "stopped pid=$pid"
    else
      echo "not running (stale pid file)"
    fi
    rm -f "$PIDFILE"
  else
    echo "no pid file"
  fi
}

status() {
  if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    echo "running, pid=$(cat "$PIDFILE")"
  else
    echo "not running"
  fi
  echo "--- port check ---"
  if (exec 3<>/dev/tcp/127.0.0.1/$PORT) 2>/dev/null; then
    echo "  $PORT: listening"; exec 3<&-; exec 3>&-
  else
    echo "  $PORT: not listening"
  fi
  echo "--- health ---"
  curl -s -m 5 "http://127.0.0.1:$PORT/health" || echo "health check failed"
  echo
}

case "$1" in
  start) start ;;
  stop) stop ;;
  restart) stop; start ;;
  status) status ;;
  *) echo "usage: $0 {start|stop|restart|status}"; exit 1 ;;
esac
