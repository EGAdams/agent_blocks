$ErrorActionPreference = 'Stop'
$name = 'ADW-OwnerServices-TailnetBoundary'
if (Get-NetFirewallRule -Name $name -ErrorAction SilentlyContinue) { throw 'Existing boundary needs reconciliation' }
$backup = Join-Path $env:USERPROFILE 'backups\dad-enrollment-20261129'
New-Item -ItemType Directory -Force -Path $backup | Out-Null
netsh advfirewall export (Join-Path $backup 'firewall-before.wfw') | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Firewall backup failed' }
netsh interface portproxy dump | Out-File (Join-Path $backup 'portproxy-before.txt')
New-NetFirewallRule -Name $name -DisplayName 'ADW private owner services: authorized tailnet machines only' -Direction Inbound -Action Block -Protocol TCP -Profile Any -RemoteAddress @('100.64.0.0-100.69.80.88','100.69.80.90-100.72.34.37','100.72.34.39-100.80.49.9','100.80.49.11-100.96.120.126','100.96.120.128-100.102.209.99','100.102.209.101-100.106.176.57','100.106.176.59-100.111.161.6','100.111.161.8-100.118.122.74','100.118.122.76-100.127.255.255','fd7a:115c:a1e0::-fd7a:115c:a1e0::2601:a10d','fd7a:115c:a1e0::2601:a10f-fd7a:115c:a1e0::3a01:22b0','fd7a:115c:a1e0::3a01:22b2-fd7a:115c:a1e0::4201:7a86','fd7a:115c:a1e0::4201:7a88-fd7a:115c:a1e0::5432:787f','fd7a:115c:a1e0::5432:7881-fd7a:115c:a1e0::6401:b05f','fd7a:115c:a1e0::6401:b061-fd7a:115c:a1e0::6432:3109','fd7a:115c:a1e0::6432:310b-fd7a:115c:a1e0::d332:5058','fd7a:115c:a1e0::d332:505a-fd7a:115c:a1e0::d732:d164','fd7a:115c:a1e0::d732:d166-fd7a:115c:a1e0:ffff:ffff:ffff:ffff:ffff') | Out-Null
$rule=Get-NetFirewallRule -Name $name
[pscustomobject]@{name=$rule.Name;enabled=[string]$rule.Enabled;action=[string]$rule.Action;direction=[string]$rule.Direction;allowed_owner_ips=16;backup_created=$true} | ConvertTo-Json -Compress
