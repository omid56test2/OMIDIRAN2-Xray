param(
    [int]$Port = 8000,
    [switch]$Stop
)
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$MainFile = Join-Path $RepoRoot "main.py"
$DataDir = Join-Path $RepoRoot "data-local"
$EnvFile = Join-Path $RepoRoot ".env.local"
$VenvDir = Join-Path $RepoRoot ".venv-local"
$RuntimeDir = Join-Path $RepoRoot ".local-run"
$PidFile = Join-Path $RuntimeDir "server.pid"
$StdOutLog = Join-Path $RuntimeDir "server.out.log"
$StdErrLog = Join-Path $RuntimeDir "server.err.log"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

function Get-VerifiedLocalProcess([int]$ProcessId) {
    try {
        $Info = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction Stop
        if ($Info -and $Info.CommandLine -and $Info.CommandLine.IndexOf($MainFile, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
            return $Info
        }
    } catch {
        Write-Warning "Could not verify process $ProcessId through Windows process metadata."
    }
    return $null
}

if ($Stop) {
    if (-not (Test-Path $PidFile)) {
        Write-Host "No local panel PID file was found." -ForegroundColor Yellow
        exit 0
    }
    $SavedPid = 0
    [void][int]::TryParse((Get-Content $PidFile -Raw).Trim(), [ref]$SavedPid)
    $Info = if ($SavedPid -gt 0) { Get-VerifiedLocalProcess -ProcessId $SavedPid } else { $null }
    if ($Info) {
        Stop-Process -Id $SavedPid -Force
        Write-Host "Stopped local panel process $SavedPid." -ForegroundColor Yellow
    } else {
        Write-Host "The saved PID is no longer the OMIDIRAN2 local panel; no other process was stopped." -ForegroundColor Yellow
    }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    Write-Host "Local data and credentials were kept."
    exit 0
}

if (-not (Test-Path $MainFile)) { throw "main.py was not found. Run this script from the repository checkout." }
if ($Port -lt 1 -or $Port -gt 65535) { throw "Port must be between 1 and 65535." }
New-Item -ItemType Directory -Force -Path $DataDir, $RuntimeDir | Out-Null

if (Test-Path $PidFile) {
    $OldPid = 0
    [void][int]::TryParse((Get-Content $PidFile -Raw).Trim(), [ref]$OldPid)
    $OldInfo = if ($OldPid -gt 0) { Get-VerifiedLocalProcess -ProcessId $OldPid } else { $null }
    if ($OldInfo) {
        Write-Host "OMIDIRAN2 is already running:" -ForegroundColor Green
        Write-Host "  http://127.0.0.1:$Port"
        Write-Host "Logs: Get-Content .\.local-run\server.out.log -Wait"
        exit 0
    }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}

# Locate Python 3.11 or newer without allowing a missing py.exe runtime to abort the script.
function Get-PythonVersionOutput([string]$Executable, [string[]]$PrefixArgs) {
    $SavedErrorActionPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        $Output = & $Executable @PrefixArgs --version 2>$null
        $ExitCode = $LASTEXITCODE
        if ($ExitCode -eq 0) {
            return (($Output | Out-String).Trim())
        }
    } catch {
        # A launcher can exist even when no Python runtime is installed.
    } finally {
        $ErrorActionPreference = $SavedErrorActionPreference
    }
    return $null
}

$PythonCommand = $null
$PythonPrefixArgs = @()
$PythonVersionText = $null
$PyLauncher = Get-Command py -ErrorAction SilentlyContinue
if ($PyLauncher) {
    foreach ($CandidateArgs in @(@("-3.11"), @("-3"))) {
        $CandidateVersion = Get-PythonVersionOutput -Executable $PyLauncher.Source -PrefixArgs $CandidateArgs
        if ($CandidateVersion -match "Python\s+(\d+)\.(\d+)") {
            if ([int]$Matches[1] -eq 3 -and [int]$Matches[2] -ge 11) {
                $PythonCommand = $PyLauncher.Source
                $PythonPrefixArgs = $CandidateArgs
                $PythonVersionText = $CandidateVersion
                break
            }
        }
    }
}

if (-not $PythonVersionText) {
    foreach ($CommandName in @("python", "python3", "python3.11")) {
        $PythonInfo = Get-Command $CommandName -ErrorAction SilentlyContinue
        if (-not $PythonInfo) { continue }
        $CandidateVersion = Get-PythonVersionOutput -Executable $PythonInfo.Source -PrefixArgs @()
        if ($CandidateVersion -match "Python\s+(\d+)\.(\d+)") {
            if ([int]$Matches[1] -eq 3 -and [int]$Matches[2] -ge 11) {
                $PythonCommand = $PythonInfo.Source
                $PythonPrefixArgs = @()
                $PythonVersionText = $CandidateVersion
                break
            }
        }
    }
}

if (-not $PythonVersionText) {
    Write-Host "Python 3.11 or newer was not found." -ForegroundColor Yellow
    Write-Host "Install it with this command, then close and reopen PowerShell:" -ForegroundColor Yellow
    Write-Host "  winget install -e --id Python.Python.3.11" -ForegroundColor Cyan
    throw "Python 3.11+ runtime is missing. Docker is not required; install Python and rerun this script."
}
Write-Host "Using $PythonVersionText" -ForegroundColor Cyan

if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating local Python virtual environment..." -ForegroundColor Cyan
    & $PythonCommand @PythonPrefixArgs -m venv $VenvDir
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $VenvPython)) { throw "Could not create .venv-local. Check the Python installation." }
}
$RequirementsFile = Join-Path $RepoRoot "requirements.txt"
$RequirementsHash = (Get-FileHash -Path $RequirementsFile -Algorithm SHA256).Hash
$InstalledHashFile = Join-Path $VenvDir "requirements.sha256"
$InstalledHash = if (Test-Path $InstalledHashFile) { (Get-Content $InstalledHashFile -Raw).Trim() } else { "" }
if ($InstalledHash -ne $RequirementsHash) {
    Write-Host "Installing/updating Python requirements (first run may take a little while)..." -ForegroundColor Cyan
    & $VenvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "Could not upgrade pip." }
    & $VenvPython -m pip install -r $RequirementsFile
    if ($LASTEXITCODE -ne 0) { throw "Python dependency installation failed. See the pip error above." }
    Set-Content -Path $InstalledHashFile -Value $RequirementsHash -Encoding ascii
}

# Keep the same local-only credentials between restarts.
if (-not (Test-Path $EnvFile)) {
    $AdminUser = Read-Host "Local panel admin username"
    if ([string]::IsNullOrWhiteSpace($AdminUser)) { $AdminUser = "omid-local" }
    $SecurePassword = Read-Host "Local panel admin password" -AsSecureString
    $Ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecurePassword)
    try { $AdminPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr) }
    if ([string]::IsNullOrWhiteSpace($AdminPassword)) { throw "An admin password is required for the local preview." }
    if ($AdminUser -match "[^\x20-\x7E]" -or $AdminPassword -match "[^\x20-\x7E]") {
        throw "Use standard printable ASCII characters for the local username and password."
    }
    @("ADMIN_USERNAME=$AdminUser", "ADMIN_PASSWORD=$AdminPassword") | Set-Content -Path $EnvFile -Encoding ascii
    $AdminPassword = $null
    Write-Host "Created .env.local (ignored by Git)." -ForegroundColor Green
}
$LocalEnv = @{}
foreach ($Line in (Get-Content $EnvFile)) {
    if ($Line -match '^\s*([^#=\s]+)\s*=(.*)$') { $LocalEnv[$Matches[1]] = $Matches[2] }
}
if ([string]::IsNullOrWhiteSpace($LocalEnv["ADMIN_USERNAME"]) -or [string]::IsNullOrWhiteSpace($LocalEnv["ADMIN_PASSWORD"])) {
    throw ".env.local must contain non-empty ADMIN_USERNAME and ADMIN_PASSWORD values."
}

# Xray is deliberately disabled in this desktop preview: this starts the panel/UI,
# not a public VLESS/VMess/Trojan/Shadowsocks tunnel endpoint.
$ChildEnvironment = @{
    "ADMIN_USERNAME" = $LocalEnv["ADMIN_USERNAME"]
    "ADMIN_PASSWORD" = $LocalEnv["ADMIN_PASSWORD"]
    "DATA_DIR" = $DataDir
    "PORT" = "$Port"
    "XRAY_ENABLED" = "0"
    "PYTHONUNBUFFERED" = "1"
    "PYTHONUTF8" = "1"
    "LOG_LEVEL" = "INFO"
    "TZ" = "Asia/Tehran"
}
$PreviousEnvironment = @{}
foreach ($Name in $ChildEnvironment.Keys) {
    $PreviousEnvironment[$Name] = [Environment]::GetEnvironmentVariable($Name, "Process")
    [Environment]::SetEnvironmentVariable($Name, [string]$ChildEnvironment[$Name], "Process")
}
try {
    Remove-Item $StdOutLog, $StdErrLog -Force -ErrorAction SilentlyContinue
    Write-Host "Starting OMIDIRAN2 directly with Python (no Docker, Xray disabled)..." -ForegroundColor Cyan
    $Process = Start-Process -FilePath $VenvPython -ArgumentList ('"{0}"' -f $MainFile) -WorkingDirectory $RepoRoot -WindowStyle Hidden -RedirectStandardOutput $StdOutLog -RedirectStandardError $StdErrLog -PassThru
} finally {
    foreach ($Name in $ChildEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($Name, $PreviousEnvironment[$Name], "Process")
    }
}
Set-Content -Path $PidFile -Value $Process.Id -Encoding ascii
$Ready = $false
$HealthUrl = "http://127.0.0.1:$Port/health"
for ($Attempt = 0; $Attempt -lt 60; $Attempt++) {
    if (-not (Get-Process -Id $Process.Id -ErrorAction SilentlyContinue)) { break }
    try {
        $Health = Invoke-WebRequest -Uri $HealthUrl -TimeoutSec 2 -UseBasicParsing
        if ($Health.StatusCode -eq 200) { $Ready = $true; break }
    } catch { Start-Sleep -Seconds 1 }
}
if (-not $Ready) {
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    Write-Host "Local panel failed to start. Recent application output:" -ForegroundColor Red
    if (Test-Path $StdOutLog) { Get-Content $StdOutLog -Tail 50 }
    if (Test-Path $StdErrLog) { Get-Content $StdErrLog -Tail 50 }
    throw "The local panel did not become healthy. Fix the error above, then rerun the script."
}
Write-Host ""
Write-Host "OMIDIRAN2 local dashboard is ready:" -ForegroundColor Green
Write-Host "  http://127.0.0.1:$Port"
Write-Host ""
Write-Host "LAN addresses on this PC:" -ForegroundColor Cyan
$Addresses = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" -and $_.AddressState -eq "Preferred" } |
    Select-Object -ExpandProperty IPAddress -Unique
foreach ($Address in $Addresses) { Write-Host ("  http://{0}:{1}" -f $Address, $Port) }
Write-Host ""
Write-Host "Logs:   Get-Content .\.local-run\server.out.log -Wait"
Write-Host "Errors: Get-Content .\.local-run\server.err.log -Wait"
Write-Host "Stop:   .\scripts\run-local.ps1 -Stop"
Write-Host "Data:   $DataDir (kept between local restarts)"
Write-Host ""
Write-Host "Preview mode only: panel/account management works; Xray tunnel traffic is disabled." -ForegroundColor Yellow
Start-Process "http://127.0.0.1:$Port"
