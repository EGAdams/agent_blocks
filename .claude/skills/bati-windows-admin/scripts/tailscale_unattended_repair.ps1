# The fix of 2026-12-22. Changes only the unattended preference and brings the node up.
# Deliberately no logout, no reinstall, no new node identity: those register a new machine and need EG's say-so.
$ts = "C:\Program Files\Tailscale\tailscale.exe"
& $ts set --unattended 2>&1
Start-Sleep 3
& $ts up 2>&1
Start-Sleep 10
"BackendState=" + ((& $ts status --json 2>&1 | ConvertFrom-Json).BackendState)
& $ts debug prefs 2>&1 | Select-String 'ForceDaemon|WantRunning'
Start-Sleep 20
"--- still running 20s later? ---"
"BackendState=" + ((& $ts status --json 2>&1 | ConvertFrom-Json).BackendState)
Test-NetConnection 100.102.209.100 -Port 8765 | Select ComputerName,TcpTestSucceeded
