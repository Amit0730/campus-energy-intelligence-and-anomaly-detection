<#
.SYNOPSIS
    Starts CAMPUS NEXUS locally on Windows (FastAPI Backend :8000 + Next.js Frontend :3000).
.PARAMETER WithStreamlit
    Also launches the preserved GitHub_WebApp Streamlit academic benchmark app on :8501.
.PARAMETER ProductionFrontend
    Uses 'npm run start' instead of 'npm run dev' (requires prior 'npm run build').
#>
param(
    [switch]$WithStreamlit,
    [switch]$ProductionFrontend,
    [switch]$OpenBrowser,
    [switch]$KeepRunning
)

$ErrorActionPreference = "Stop"
$env:MLFLOW_DISABLE_TELEMETRY = "true"
$env:NEXT_TELEMETRY_DISABLED = "1"
$env:STREAMLIT_BROWSER_GATHER_USAGE_STATS = "false"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

$VenvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    Write-Error "Root .venv not found at $VenvPy"
}

$LogDir = Join-Path $RepoRoot ".local\launcher"
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
$RunId = Get-Date -Format "yyyyMMdd-HHmmss-fff"
$FrontendDir = Join-Path $RepoRoot "frontend"
$Node = (Get-Command node.exe -ErrorAction Stop).Source

function Test-Page($Url, $Expected, [int]$TimeoutMs = 10000) {
    $reply = $null
    $reader = $null
    try {
        $request = [Net.HttpWebRequest]::Create($Url)
        $request.Proxy = $null
        $request.Timeout = $TimeoutMs
        $request.ReadWriteTimeout = $TimeoutMs
        $reply = $request.GetResponse()
        $reader = [IO.StreamReader]::new($reply.GetResponseStream())
        return ($reply.StatusCode -eq 200 -and $reader.ReadToEnd() -match $Expected)
    } catch { return $false }
    finally {
        if ($reader) { $reader.Dispose() }
        if ($reply) { $reply.Dispose() }
    }
}

function Select-LocalEndpoint($Ports, $CheckPath, $Expected) {
    foreach ($port in $Ports) {
        $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $port)
        try {
            $listener.ExclusiveAddressUse = $true
            $listener.Start()
            return @{ Port = $port; Start = $true }
        } catch [Net.Sockets.SocketException] {
            if (Test-Page "http://127.0.0.1:$port$CheckPath" $Expected 5000) {
                return @{ Port = $port; Start = $false }
            }
            Write-Host "Port $port is unavailable. Checking the next local port."
        } finally { $listener.Stop() }
    }
    throw "No available or healthy Campus Nexus endpoint on ports $($Ports -join ', ')."
}

function Wait-ForPage($Url, $Expected, $Process, $ErrorLog) {
    $deadline = (Get-Date).AddMinutes(3)
    do {
        if ($Process -and $Process.HasExited) {
            throw "Service exited before serving $Url. See $ErrorLog"
        }
        if (Test-Page $Url $Expected) { return }
        Start-Sleep -Seconds 1
    } while ((Get-Date) -lt $deadline)
    throw "Timed out waiting for $Url. Check port availability and logs in $LogDir"
}

$BackendProc = $null
$FrontendProc = $null
$BackendError = Join-Path $LogDir "$RunId-api.err.log"
$FrontendError = Join-Path $LogDir "$RunId-web.err.log"
$apiPorts = if ($ProductionFrontend) { @(8000) } else { @(8000, 18000, 18001) }
$apiEndpoint = Select-LocalEndpoint $apiPorts '/openapi.json' 'CAMPUS NEXUS API'
$apiPort = $apiEndpoint.Port
$Api = "http://127.0.0.1:$apiPort"
# A production build already contains its API rewrite. Dev builds can use a fallback port.
$env:NEXT_PUBLIC_NEXUS_API_PORT = "$apiPort"
$overviewPath = '/api/v1/analytics/overview?dataset=synthetic&days=30'
if ($apiEndpoint.Start) {
    Write-Host "Starting Campus Nexus API..."
    $BackendProc = Start-Process -WindowStyle Hidden -FilePath $VenvPy -ArgumentList "-m uvicorn backend.main:app --host 127.0.0.1 --port $apiPort" -WorkingDirectory $RepoRoot -RedirectStandardOutput (Join-Path $LogDir "$RunId-api.log") -RedirectStandardError $BackendError -PassThru
}
Wait-ForPage "$Api/openapi.json" 'CAMPUS NEXUS API' $BackendProc $BackendError
$webEndpoint = Select-LocalEndpoint @(3000, 13000, 13001) $overviewPath '"data_origin_label"'
$webPort = $webEndpoint.Port
$Dashboard = "http://127.0.0.1:$webPort"
if ($webEndpoint.Start) {
    $FrontendCmd = if ($ProductionFrontend) { "start" } else { "dev" }
    Write-Host "Starting Campus Nexus dashboard..."
    $FrontendProc = Start-Process -WindowStyle Hidden -FilePath $Node -ArgumentList "node_modules/next/dist/bin/next $FrontendCmd -H 127.0.0.1 -p $webPort" -WorkingDirectory $FrontendDir -RedirectStandardOutput (Join-Path $LogDir "$RunId-web.log") -RedirectStandardError $FrontendError -PassThru
}
Write-Host "Waiting for the API and dashboard. First startup can take a few minutes."
Wait-ForPage "$Dashboard/" 'CAMPUS NEXUS' $FrontendProc $FrontendError
Wait-ForPage "$Dashboard$overviewPath" '"data_origin_label"' $FrontendProc $FrontendError
Wait-ForPage "$Dashboard/digital-twin" 'CAMPUS NEXUS' $FrontendProc $FrontendError
Wait-ForPage "$Dashboard/api/v1/digital-twin/snapshot?mode=live" '"buildings"' $FrontendProc $FrontendError

$StreamlitProc = $null
if ($WithStreamlit) {
    $LegacyPy = Join-Path $RepoRoot "GitHub_WebApp\.venv\Scripts\python.exe"
    if (-not (Test-Path $LegacyPy)) { $LegacyPy = $VenvPy }
    Write-Host "Starting Preserved Academic Streamlit UI on http://127.0.0.1:8501 ..." -ForegroundColor Yellow
    $StreamlitProc = Start-Process -WindowStyle Hidden -FilePath $LegacyPy -ArgumentList "-m", "streamlit", "run", "app.py", "--server.port", "8501", "--server.headless", "true" -WorkingDirectory (Join-Path $RepoRoot "GitHub_WebApp") -PassThru
}

Write-Host ""
Write-Host "CAMPUS NEXUS is ready." -ForegroundColor Green
Write-Host "  - Web Command Center : $Dashboard"
Write-Host "  - FastAPI OpenAPI    : $Api/docs"
if ($StreamlitProc) { Write-Host "  - Academic Streamlit : http://127.0.0.1:8501" }
if ($OpenBrowser) {
    $edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
    if (Test-Path -LiteralPath $edge) { Start-Process -FilePath $edge -ArgumentList $Dashboard }
    else { Start-Process $Dashboard }
}
if ($KeepRunning) {
    Write-Host "Keep this window open while using Campus Nexus."
    while ($true) {
        Start-Sleep -Seconds 15
        Wait-ForPage "$Dashboard$overviewPath" '"data_origin_label"' $FrontendProc $FrontendError
        if ($BackendProc -and $BackendProc.HasExited) { throw "API stopped. See $BackendError" }
    }
}
