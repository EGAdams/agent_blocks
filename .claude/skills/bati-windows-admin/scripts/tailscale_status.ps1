# Read-only: where Windows Tailscale stands, and what has been flipping it off.
$ts = "C:\Program Files\Tailscale\tailscale.exe"
"--- prefs (want WantRunning=true, ForceDaemon=true) ---"
& $ts debug prefs 2>&1 | Select-String 'ForceDaemon|WantRunning|LoggedOut'
"--- status ---"
$s = & $ts status --json 2>&1 | ConvertFrom-Json
"BackendState=" + $s.BackendState
"--- last state changes in the service log ---"
$log = Get-ChildItem C:\ProgramData\Tailscale\Logs | Sort LastWriteTime -Desc | Select -First 1
Get-Content $log.FullName | Where-Object { $_ -match 'Switching ipn state|client connected|client disconnected|signed in' } | Select -Last 25 | ForEach-Object { if ($_.Length -gt 200) { $_.Substring(0,200) } else { $_ } }
"--- SQMC reachable? ---"
& $ts ping -c 2 100.102.209.100 2>&1
