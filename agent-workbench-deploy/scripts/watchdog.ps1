param(
  [string]$AppRoot = (Split-Path -Parent $PSScriptRoot),
  [int]$Port = 8092,
  [string]$HealthPath = '/health'
)
# Windows 侧保活：HTTP 探活，失败则拉起 ctl.sh 等价逻辑。
# 用法：schtasks /create /tn "<App>-Watchdog" /tr "powershell -NoProfile -ExecutionPolicy Bypass -File <本文件>" /sc minute /mo 5 /f

$logDir = Join-Path $AppRoot 'logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$log = Join-Path $logDir 'watchdog.log'

function Write-Log([string]$msg) {
  Add-Content -Path $log -Value ('{0} {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg) -Encoding utf8
}

$healthy = $false
try {
  $resp = Invoke-WebRequest -Uri "http://127.0.0.1:$Port$HealthPath" -TimeoutSec 6 -UseBasicParsing
  $healthy = ($resp.StatusCode -eq 200)
} catch { $healthy = $false }

if ($healthy) { Write-Log 'ok'; exit 0 }

$lock = Join-Path $logDir 'watchdog.lock'
if (Test-Path $lock) {
  $age = (Get-Date) - (Get-Item $lock).LastWriteTime
  if ($age.TotalSeconds -lt 90) { Write-Log "down, restart attempted $([int]$age.TotalSeconds)s ago; skip"; exit 0 }
}
Set-Content -Path $lock -Value (Get-Date) -Encoding utf8
Write-Log 'down -> starting'

$python = Join-Path $AppRoot '.venv\Scripts\python.exe'
Start-Process -FilePath $python -ArgumentList '-u', 'run.py' -WorkingDirectory $AppRoot -WindowStyle Hidden

for ($i = 0; $i -lt 12; $i++) {
  Start-Sleep -Seconds 5
  try {
    $resp = Invoke-WebRequest -Uri "http://127.0.0.1:$Port$HealthPath" -TimeoutSec 6 -UseBasicParsing
    if ($resp.StatusCode -eq 200) { Write-Log 'restarted ok'; exit 0 }
  } catch { }
}
Write-Log 'restart attempted but health still failing'
exit 1
