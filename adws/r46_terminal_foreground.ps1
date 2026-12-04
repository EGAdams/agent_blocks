$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try {
    Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class R46Desktop {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr window);
    [DllImport("user32.dll")] public static extern bool ShowWindowAsync(IntPtr window, int command);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr window);
}
'@
    $shell = New-Object -ComObject WScript.Shell
    $title = 'chatgpt-r46'
    function Get-TerminalWindow {
        Get-Process WindowsTerminal -ErrorAction SilentlyContinue |
          Where-Object { $_.MainWindowHandle -ne 0 -and $_.MainWindowTitle -eq $title } |
          Select-Object -First 1
    }
    $existing = Get-TerminalWindow
    $wt = Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps\wt.exe'
    if ($existing) {
        Start-Process $wt -ArgumentList '-w chatgpt-r46 focus-tab --target 0'
    } else {
        Start-Process $wt -ArgumentList '-w chatgpt-r46 new-tab --title chatgpt-r46 --suppressApplicationTitle wsl.exe --user adamsl --exec /usr/bin/tmux -L chatgpt-r46 attach-session -t chatgpt-r46'
    }
    for ($i = 0; $i -lt 16; $i++) {
        $window = Get-TerminalWindow
        if ($window) {
            if ([R46Desktop]::IsIconic($window.MainWindowHandle)) {
                [void][R46Desktop]::ShowWindowAsync($window.MainWindowHandle, 9)
            }
            [void]$shell.AppActivate($title)
            [void][R46Desktop]::SetForegroundWindow($window.MainWindowHandle)
            if ([R46Desktop]::GetForegroundWindow() -eq $window.MainWindowHandle) {
                Write-Output "WindowsTerminal foreground HWND=$($window.MainWindowHandle) title=$title"
                exit 0
            }
        }
        Start-Sleep -Milliseconds 500
    }
    throw 'Could not verify the chatgpt-r46 Windows Terminal window is foreground on the interactive desktop'
} catch {
    [Console]::WriteLine("R46_TERMINAL_ERROR: " + $_.Exception.Message)
    exit 1
}
