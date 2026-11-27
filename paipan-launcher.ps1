<#
  四柱排盘台 · 一键启动器
  放在项目根目录，配合「启动排盘台.cmd」「停止排盘台.cmd」使用。
  服务来自 07_排盘程序\web\server.py，默认地址 http://127.0.0.1:8765/
#>
param(
    [int]$Port = 8765,
    [switch]$Stop,
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'

$root    = Split-Path -Parent $PSCommandPath
$appDir  = Join-Path $root '07_排盘程序'
$server  = Join-Path $appDir 'web\server.py'
$python  = 'D:\Caches\ziping-paipan\venv\Scripts\python.exe'
$url     = "http://127.0.0.1:$Port/"
$pidFile = Join-Path $env:TEMP ("ziping-paipan-server-$Port.pid")

function Show-Title {
    param([string]$Text)
    Write-Host ''
    Write-Host ('-' * 58) -ForegroundColor DarkGray
    Write-Host ('  ' + $Text) -ForegroundColor Cyan
    Write-Host ('-' * 58) -ForegroundColor DarkGray
}

function Test-Serving {
    try {
        $resp = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
        return ($resp.StatusCode -eq 200)
    } catch {
        return $false
    }
}

function Find-ServerProcess {
    $found = @()
    $procs = @(Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" -ErrorAction SilentlyContinue)
    foreach ($p in $procs) {
        if ($p.CommandLine -and ($p.CommandLine -match 'web[\\/]+server\.py')) {
            $found += $p
        }
    }
    return $found
}

# ---------- 停止 ----------
if ($Stop) {
    Show-Title '停止排盘台'

    $ids = @()
    if (Test-Path -LiteralPath $pidFile) {
        $raw = ''
        try { $raw = (Get-Content -LiteralPath $pidFile -Raw).Trim() } catch { }
        if ($raw -match '^\d+$') { $ids += [int]$raw }
    }
    foreach ($p in @(Find-ServerProcess)) { $ids += [int]$p.ProcessId }
    $ids = @($ids | Sort-Object -Unique)

    $stopped = @()
    foreach ($id in $ids) {
        $pr = Get-Process -Id $id -ErrorAction SilentlyContinue
        if ($pr -and $pr.ProcessName -like 'python*') {
            Stop-Process -Id $id -Force -ErrorAction SilentlyContinue
            $stopped += $id
        }
    }

    if (Test-Path -LiteralPath $pidFile) { Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Milliseconds 400

    if ($stopped.Count -gt 0) {
        Write-Host ('  已停止（PID ' + ($stopped -join ', ') + '）') -ForegroundColor Green
    } elseif (Test-Serving) {
        Write-Host '  页面还打得开，可能有别的进程占着这个端口。' -ForegroundColor Yellow
    } else {
        Write-Host '  没有发现正在运行的服务，可能本来就没启动。' -ForegroundColor Yellow
    }
    Write-Host ''
    exit 0
}

# ---------- 启动 ----------
Show-Title '启动排盘台'

if (-not (Test-Path -LiteralPath $python)) {
    Write-Host ('  找不到虚拟环境：' + $python) -ForegroundColor Red
    Write-Host '  按 07_排盘程序\README.md 里的「重建环境」先建一次：'
    Write-Host '    python -m venv "D:/Caches/ziping-paipan/venv"'
    Write-Host '    "D:/Caches/ziping-paipan/venv/Scripts/python.exe" -m pip install -r requirements.txt'
    Write-Host ''
    exit 1
}

if (-not (Test-Path -LiteralPath $server)) {
    Write-Host ('  找不到服务脚本：' + $server) -ForegroundColor Red
    Write-Host ''
    exit 1
}

if (Test-Serving) {
    $existing = @(Find-ServerProcess)
    Write-Host ('  服务已经在运行：' + $url) -ForegroundColor Green
    if ($existing.Count -gt 0) {
        $allIds = @($existing | ForEach-Object { [int]$_.ProcessId })
        $rootIds = @($existing | Where-Object { $allIds -notcontains [int]$_.ParentProcessId } | ForEach-Object { $_.ProcessId })
        if ($rootIds.Count -eq 0) { $rootIds = $allIds }
        Write-Host ('  进程 PID：' + ($rootIds -join ', '))
    }
    if (-not $NoBrowser) { Start-Process $url }
    Write-Host ''
    Write-Host '  要重启（比如刚改过代码）：先双击「停止排盘台.cmd」，再启动。'
    Write-Host ''
    exit 0
}

$busy = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
if ($busy.Count -gt 0) {
    $ownerPid = $busy[0].OwningProcess
    $owner = Get-Process -Id $ownerPid -ErrorAction SilentlyContinue
    $ownerName = '未知程序'
    if ($owner) { $ownerName = $owner.ProcessName }
    Write-Host ("  端口 $Port 已被 $ownerName（PID $ownerPid）占用。") -ForegroundColor Red
    Write-Host '  换个端口：powershell -File paipan-launcher.ps1 -Port 9000'
    Write-Host ''
    exit 1
}

$logDir = Join-Path $appDir 'logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$stamp  = Get-Date -Format 'yyyyMMdd'
$outLog = Join-Path $logDir "server-$stamp.out.log"
$errLog = Join-Path $logDir "server-$stamp.err.log"

$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'

Write-Host '  正在启动（首次要建检索索引，可能要十几秒）...' -ForegroundColor DarkGray
$proc = Start-Process -FilePath $python `
    -ArgumentList @('web/server.py', '--port', "$Port", '--no-browser') `
    -WorkingDirectory $appDir `
    -RedirectStandardOutput $outLog -RedirectStandardError $errLog `
    -WindowStyle Hidden -PassThru

Set-Content -LiteralPath $pidFile -Value $proc.Id -Encoding ascii

$ready = $false
$deadline = (Get-Date).AddSeconds(60)
while ((Get-Date) -lt $deadline) {
    Start-Sleep -Milliseconds 500
    if ($proc.HasExited) { break }
    if (Test-Serving) { $ready = $true; break }
}

if ($ready) {
    if (-not $NoBrowser) { Start-Process $url }
    $hasIndex = Test-Path -LiteralPath (Join-Path $root '08_检索库')
    Write-Host ''
    Write-Host ('  界面地址：' + $url) -ForegroundColor Green
    Write-Host ('  服务进程：PID ' + $proc.Id + '（后台运行，关掉窗口也不会停）')
    Write-Host ('  运行日志：' + $logDir)
    if ($hasIndex) {
        Write-Host '  检索库：已连接（08_检索库）'
    } else {
        Write-Host '  检索库：未找到 08_检索库，网页「查原文」会返回 503' -ForegroundColor Yellow
    }
    Write-Host ''
    Write-Host '  停止服务：双击「停止排盘台.cmd」'
    Write-Host '  改了代码要重启：先停止，再启动（索引在进程内构建）'
    Write-Host ''
    exit 0
}

if ($proc -and -not $proc.HasExited) { Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue }
if (Test-Path -LiteralPath $pidFile) { Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue }

Write-Host '  启动失败，最近日志：' -ForegroundColor Red
if (Test-Path -LiteralPath $errLog) {
    Get-Content -LiteralPath $errLog -Tail 20 -Encoding UTF8 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host ('    ' + $_) }
}
if (Test-Path -LiteralPath $outLog) {
    Get-Content -LiteralPath $outLog -Tail 10 -Encoding UTF8 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host ('    ' + $_) }
}
Write-Host ''
exit 1
