param(
  [string]$Requirements = 'requirements.txt',
  [string]$OutDir = 'wheels',
  [string]$Platform = 'manylinux2014_x86_64',
  [string]$PythonVersion = '311',
  [string]$Index = 'https://pypi.tuna.tsinghua.edu.cn/simple'
)
# 在联网机器上给目标 Linux 节点打离线 wheel 仓。
# 注意：pip 默认按本机平台解析，必须显式指定 --platform，否则会漏 uvloop、多拉 pywin32。
$env:NO_PROXY = '*'
$env:no_proxy = '*'

New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
python -m pip download -d $OutDir -r $Requirements `
  --only-binary=:all: `
  --platform $Platform --platform manylinux_2_17_x86_64 `
  --python-version $PythonVersion --implementation cp `
  --index-url $Index --timeout 30 --no-cache-dir

# uvicorn[standard] 的 uvloop 在 Windows 上会被平台标记跳过，单独补
python -m pip download -d $OutDir uvloop `
  --only-binary=:all: --platform $Platform `
  --python-version $PythonVersion --implementation cp `
  --index-url $Index --timeout 30 --no-cache-dir

Get-ChildItem $OutDir -Filter *.whl |
  Select-Object Name, @{n = 'MB'; e = { [math]::Round($_.Length / 1MB, 1) } } |
  Format-Table -AutoSize
