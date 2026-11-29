# Seed and replication evidence. PowerShell equivalent of seed-check.sh.
$ErrorActionPreference = "Stop"
$NS = if ($env:NS) { $env:NS } else { "dsbank" }

function Invoke-BankSql([string]$Cluster, [string]$Db, [string]$Query) {
    $primary = kubectl -n $NS get pod -l "cnpg.io/cluster=$Cluster,cnpg.io/instanceRole=primary" -o jsonpath="{.items[0].metadata.name}"
    if (-not $primary) { throw "no primary for $Cluster" }
    kubectl -n $NS exec $primary -c postgres -- env PGPASSWORD=bank psql -h 127.0.0.1 -U bank -d $Db -tA -c $Query
    if ($LASTEXITCODE -ne 0) { throw "psql failed on $Cluster/$primary" }
}

Write-Host ("meta map_epoch: " + (Invoke-BankSql meta meta "SELECT epoch FROM map_epoch"))
$ranges = (Invoke-BankSql meta meta "SELECT shard_id || chr(58) || range_lo || chr(45) || range_hi FROM shard_ranges ORDER BY range_lo") -replace "`r|`n", " "
Write-Host "meta ranges:    $ranges"
Write-Host ("pg-a accounts:  " + (Invoke-BankSql pg-a bank "SELECT count(*), sum(balance_cents) FROM accounts"))
Write-Host ("pg-b accounts:  " + (Invoke-BankSql pg-b bank "SELECT count(*), sum(balance_cents) FROM accounts"))
Write-Host ("replicas:       " + (Invoke-BankSql meta meta "SELECT count(*) FILTER (WHERE enabled) FROM replicas"))
foreach ($c in @("meta", "pg-a", "pg-b")) {
    Write-Host "--- $c replication ---"
    kubectl -n $NS get cluster $c -o jsonpath="{.status.phase} ready={.status.readyInstances}/{.status.instances}{'\n'}"
    Write-Host ""
}
