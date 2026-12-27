param(
    [int]$Port = 8000,
    [switch]$Stop
)

$ErrorActionPreference = "Stop"
$ContainerName = "omidiran2-local"
$ImageName = "omidiran2-local:dev"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DataDir = Join-Path $RepoRoot "data-local"
$EnvFile = Join-Path $RepoRoot ".env.local"

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker CLI was not found. Install/start Docker Desktop, then rerun this script."
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Docker Engine is not running. Start Docker Desktop and wait until it is ready."
}

if ($Stop) {
    docker rm -f $ContainerName 2>$null | Out-Null
    Write-Host "Local panel container stopped. data-local/ was kept." -ForegroundColor Yellow
    exit 0
}

New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

if (-not (Test-Path $EnvFile)) {
    $AdminUser = Read-Host "Local panel admin username"
    if ([string]::IsNullOrWhiteSpace($AdminUser)) { $AdminUser = "omid-local" }

    $SecurePassword = Read-Host "Local panel admin password" -AsSecureString
    $Ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecurePassword)
    try {
        $AdminPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr)
    }
    if ([string]::IsNullOrWhiteSpace($AdminPassword)) {
        throw "An admin password is required for the local preview."
    }
    if ($AdminUser -match "[^\x20-\x7E]" -or $AdminPassword -match "[^\x20-\x7E]") {
        throw "Use standard printable ASCII characters for the local username and password."
    }

    @(
        "ADMIN_USERNAME=$AdminUser"
        "ADMIN_PASSWORD=$AdminPassword"
    ) | Set-Content -Path $EnvFile -Encoding ascii
    $AdminPassword = $null
    Write-Host "Created .env.local (ignored by Git)." -ForegroundColor Green
}

Write-Host "Building local Docker image..." -ForegroundColor Cyan
docker build -t $ImageName $RepoRoot
if ($LASTEXITCODE -ne 0) { throw "Docker image build failed." }

docker rm -f $ContainerName 2>$null | Out-Null
$DataMount = "type=bind,source=$DataDir,target=/data"
$PortMap = "0.0.0.0:$($Port):8000"
$DockerArgs = @(
    "run","-d","--name",$ContainerName,"--restart","unless-stopped",
    "--publish",$PortMap,"--mount",$DataMount,"--env-file",$EnvFile,$ImageName
)
docker @DockerArgs
if ($LASTEXITCODE -ne 0) { throw "Could not start the local panel container." }

$Ready = $false
for ($Attempt = 0; $Attempt -lt 60; $Attempt++) {
    try {
        $Health = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 2 -UseBasicParsing
        if ($Health.StatusCode -eq 200) { $Ready = $true; break }
    } catch {
        Start-Sleep -Seconds 1
    }
}
if (-not $Ready) {
    Write-Host "Local panel did not become healthy. Container logs:" -ForegroundColor Red
    docker logs $ContainerName
    throw "Local panel startup failed. Fix the error shown above and rerun the script."
}

Write-Host ""
Write-Host "OMIDIRAN2 local preview is ready:" -ForegroundColor Green
Write-Host "  http://127.0.0.1:$Port"
Write-Host ""
Write-Host "LAN addresses on this PC:" -ForegroundColor Cyan
$Addresses = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object {
        $_.IPAddress -notlike "127.*" -and
        $_.IPAddress -notlike "169.254.*" -and
        $_.AddressState -eq "Preferred"
    } |
    Select-Object -ExpandProperty IPAddress -Unique
foreach ($Address in $Addresses) {
    Write-Host ("  http://{0}:{1}" -f $Address, $Port)
}
Write-Host ""
Write-Host "Logs:  docker logs -f $ContainerName"
Write-Host "Stop:  .\scripts\run-local.ps1 -Stop"
Write-Host "Data:  $DataDir (kept between local restarts)"
Write-Host ""
Start-Process "http://127.0.0.1:$Port"
