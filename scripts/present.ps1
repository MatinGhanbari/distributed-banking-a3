# Guided presentation on Windows PowerShell. Same beats as present.sh.
$ErrorActionPreference = "Continue"
Set-Location (Join-Path $PSScriptRoot "..")
$NS = if ($env:NS) { $env:NS } else { "dsbank" }
$profileName = if ($env:MINIKUBE_PROFILE) { $env:MINIKUBE_PROFILE } else { "dsbank" }

function Pause-Beat($id, $msg) {
    Write-Host ""
    Write-Host "[$id] $msg" -ForegroundColor Yellow
    Read-Host "  (Enter = next)"
}

if (-not $env:BANK_GATEWAY) {
    $ip = minikube -p $profileName ip 2>$null
    if ($ip) {
        $env:BANK_GATEWAY = "http://${ip}:30080"
        $env:COORD_ADMIN = "http://${ip}:30090"
    }
}
Write-Host "BANK_GATEWAY=$($env:BANK_GATEWAY)  COORD_ADMIN=$($env:COORD_ADMIN)"
Write-Host "Spoken script: mine\اسکریپت-ارائه.md"

Pause-Beat "0" "Intro: Assignment 2 on Kubernetes. Point at GitHub + Docker Hub."
Pause-Beat "1" "Cluster inventory."
kubectl -n $NS get pods,svc,pvc,hpa,ingress -o wide
kubectl -n $NS get cluster
kubectl -n $NS get endpoints pg-a-rw pg-b-rw meta-rw

Pause-Beat "2" "Normal banking ops."
python client.py balance A0500
python client.py deposit A0500 50
python client.py withdraw A0500 20.50
python client.py transfer A0001 A0002 10
python client.py transfer A0500 A1500 300
python client.py cluster

Pause-Beat "3" "Replication / seed."
if (Get-Command bash -ErrorAction SilentlyContinue) {
    bash scripts/seed-check.sh
} else {
    Write-Host "Open Git Bash and run ./scripts/seed-check.sh" -ForegroundColor DarkYellow
}

Pause-Beat "4a" "App Pod failure."
python demo/exp1_app_pod_failure.py
Pause-Beat "4b" "Primary DB failure."
python demo/exp2_primary_db_failure.py
Pause-Beat "4c" "Coordinator interruption."
python demo/exp4_coordinator_interruption.py

Pause-Beat "5" "HPA."
kubectl -n $NS get hpa
python demo/exp5_autoscaling.py
kubectl -n $NS get hpa

Pause-Beat "6" "Rolling update."
python demo/exp6_rolling_update.py

Pause-Beat "7" "Retries + NetworkPolicy."
python demo/exp7_repeated_requests.py
kubectl -n $NS get networkpolicy
kubectl -n $NS describe networkpolicy pg-a

if ($env:SKIP_BONUS -ne "1") {
    Pause-Beat "8" "Bonus I (skip on single-node)."
    kubectl get nodes -o wide
    python demo/bonus_worker_interrupt.py
}

Pause-Beat "9" "Close."
Write-Host "Done." -ForegroundColor Green
