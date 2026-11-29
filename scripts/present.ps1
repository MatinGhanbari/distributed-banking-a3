# Guided presentation on Windows PowerShell. Core assignment only (no Bonus I/II).
#   .\scripts\present.ps1
#   .\scripts\present.ps1 -NoPause
param([switch]$NoPause)

$ErrorActionPreference = "Continue"
Set-Location (Join-Path $PSScriptRoot "..")
$NS = if ($env:NS) { $env:NS } else { "dsbank" }
$profileName = if ($env:MINIKUBE_PROFILE) { $env:MINIKUBE_PROFILE } else { "dsbank" }
$script:Failed = @()

function Pause-Beat($id, $msg) {
    Write-Host ""
    Write-Host "[$id] $msg" -ForegroundColor Yellow
    if (-not $NoPause) {
        Read-Host "  (Enter = next)" | Out-Null
    }
}

function Show-Cmd([string]$Command) {
    Write-Host ""
    Write-Host "`$ $Command" -ForegroundColor Cyan
    Invoke-Expression $Command
    if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) {
        $script:Failed += $Command
        Write-Host "exit $LASTEXITCODE" -ForegroundColor Red
    }
}

function Test-LocalPort([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $wait = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
        $ok = $wait.AsyncWaitHandle.WaitOne(400, $false) -and $client.Connected
        return [bool]$ok
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

function Start-PortForward([int]$LocalPort, [string]$Service, [int]$ServicePort) {
    if (Test-LocalPort $LocalPort) {
        Write-Host "  127.0.0.1:${LocalPort} already open" -ForegroundColor DarkGray
        return
    }
    $outLog = Join-Path $env:TEMP "dsbank-pf-$LocalPort.out"
    $errLog = Join-Path $env:TEMP "dsbank-pf-$LocalPort.err"
    $proc = Start-Process -FilePath "kubectl" -ArgumentList @(
        "--context", $profileName, "-n", $NS, "port-forward", "svc/$Service", "${LocalPort}:${ServicePort}"
    ) -PassThru -WindowStyle Hidden -RedirectStandardOutput $outLog -RedirectStandardError $errLog
    $deadline = (Get-Date).AddSeconds(25)
    while ((Get-Date) -lt $deadline) {
        if (Test-LocalPort $LocalPort) {
            Write-Host "  port-forward svc/${Service} ${LocalPort}:${ServicePort}  pid=$($proc.Id)" -ForegroundColor DarkGray
            Add-Content -Path (Join-Path $env:TEMP "dsbank-pf.pids") -Value $proc.Id
            return
        }
        if ($proc.HasExited) { break }
        Start-Sleep -Milliseconds 300
    }
    Write-Host "  port-forward svc/$Service failed." -ForegroundColor Red
    if (Test-Path $errLog) { Get-Content $errLog | Write-Host }
    if (Test-Path $outLog) { Get-Content $outLog | Write-Host }
    $script:Failed += "port-forward svc/$Service"
}

Write-Host "checking cluster $profileName ..." -ForegroundColor DarkGray
kubectl --context $profileName get namespace $NS 1>$null 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "API is down. starting minikube -p $profileName" -ForegroundColor Yellow
    minikube start -p $profileName
    kubectl config use-context $profileName | Out-Null
}

# Docker-driver NodePort (minikube ip:30080) times out from Windows. Use localhost forwards.
$env:BANK_GATEWAY = "http://127.0.0.1:8080"
$env:COORD_ADMIN = "http://127.0.0.1:8090"
Start-PortForward 8080 "gateway" 80
Start-PortForward 8090 "coordinator" 8000
Write-Host "BANK_GATEWAY=$($env:BANK_GATEWAY)  COORD_ADMIN=$($env:COORD_ADMIN)"

Pause-Beat "0" "Intro: Assignment 2 on Kubernetes. Point at GitHub + Docker Hub."
Pause-Beat "1" "Cluster inventory."
Show-Cmd "kubectl -n $NS get pods,svc,pvc,hpa,ingress -o wide"
Show-Cmd "kubectl -n $NS get cluster"
Show-Cmd "kubectl -n $NS get endpoints pg-a-rw pg-b-rw meta-rw"

Pause-Beat "2" "Normal banking ops. Gateway logs: kubectl -n $NS logs -f deploy/gateway --tail=20"
Show-Cmd "python client.py balance A0500"
Show-Cmd "python client.py deposit A0500 50"
Show-Cmd "python client.py withdraw A0500 20.50"
Show-Cmd "python client.py transfer A0001 A0002 10"
Show-Cmd "python client.py transfer A0500 A1500 300"
Show-Cmd "python client.py cluster"

Pause-Beat "3" "Replication / seed."
Show-Cmd "powershell -NoProfile -ExecutionPolicy Bypass -File scripts\seed-check.ps1"

Pause-Beat "4a" "App Pod failure."
Show-Cmd "python demo/exp1_app_pod_failure.py"
Pause-Beat "4b" "Primary DB failure."
Show-Cmd "python demo/exp2_primary_db_failure.py"
Pause-Beat "4c" "Coordinator interruption."
Show-Cmd "python demo/exp4_coordinator_interruption.py"

Pause-Beat "5" "HPA."
Show-Cmd "kubectl -n $NS get hpa"
Show-Cmd "python demo/exp5_autoscaling.py"
Show-Cmd "kubectl -n $NS get hpa"

Pause-Beat "6" "Rolling update."
Show-Cmd "python demo/exp6_rolling_update.py"

Pause-Beat "7" "Retries + NetworkPolicy."
Show-Cmd "python demo/exp7_repeated_requests.py"
Show-Cmd "kubectl -n $NS get networkpolicy"
Show-Cmd "kubectl -n $NS describe networkpolicy pg-a"

Pause-Beat "9" "Close."
if ($script:Failed.Count -eq 0) {
    Write-Host "Done. All steps exited 0." -ForegroundColor Green
} else {
    Write-Host "Done with failures:" -ForegroundColor Red
    $script:Failed | ForEach-Object { Write-Host "  $_" -ForegroundColor Red }
    exit 1
}
