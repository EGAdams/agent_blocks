# R46 desktop operations for the r46-terminal Bridge agent. The ADW prepends $Spec (a JSON string) and runs this
# with powershell.exe -EncodedCommand in EG's interactive session. One operation per run; one line of JSON out,
# prefixed R46_DESKTOP:. Paths and applications arrive already validated by adws/r46_terminal/desktop.py.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
function Out-Result($object) { [Console]::WriteLine('R46_DESKTOP: ' + ($object | ConvertTo-Json -Compress -Depth 5)); exit 0 }
function Fail($message) { [Console]::WriteLine('R46_DESKTOP_ERROR: ' + $message); exit 1 }
try {
    $request = $Spec | ConvertFrom-Json
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    Add-Type @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public static class R46Win {
    public delegate bool EnumProc(IntPtr hwnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc proc, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hwnd);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hwnd);
    [DllImport("user32.dll")] public static extern bool IsZoomed(IntPtr hwnd);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr hwnd, StringBuilder text, int max);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr hwnd, StringBuilder text, int max);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
    [DllImport("user32.dll")] public static extern int GetWindowLong(IntPtr hwnd, int index);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hwnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hwnd, int command);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr hwnd, uint msg, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] public static extern void keybd_event(byte key, byte scan, uint flags, UIntPtr extra);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    public static List<IntPtr> TopLevel() {
        var found = new List<IntPtr>();
        EnumWindows((h, l) => { found.Add(h); return true; }, IntPtr.Zero);
        return found;
    }
    public static string Text(IntPtr h) { var b = new StringBuilder(512); GetWindowText(h, b, 512); return b.ToString(); }
    public static string Klass(IntPtr h) { var b = new StringBuilder(256); GetClassName(h, b, 256); return b.ToString(); }
}
'@
    [void][R46Win]::SetProcessDPIAware()
    $shellClasses = @('Progman', 'Shell_TrayWnd', 'WorkerW', 'Shell_SecondaryTrayWnd')

    function Get-Windows {
        $front = [R46Win]::GetForegroundWindow()
        foreach ($h in [R46Win]::TopLevel()) {
            if (-not [R46Win]::IsWindowVisible($h)) { continue }
            $title = [R46Win]::Text($h)
            if (-not $title) { continue }
            if (([R46Win]::GetWindowLong($h, -20) -band 0x80) -ne 0) { continue }    # WS_EX_TOOLWINDOW
            $klass = [R46Win]::Klass($h)
            if ($shellClasses -contains $klass) { continue }
            $procId = [uint32]0
            [void][R46Win]::GetWindowThreadProcessId($h, [ref]$procId)
            $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
            [pscustomobject]@{ handle = [int64]$h; title = $title; process = $(if ($proc) { $proc.ProcessName } else { '' });
                minimized = [R46Win]::IsIconic($h); maximized = [R46Win]::IsZoomed($h); foreground = ($h -eq $front) }
        }
    }

    function Find-Window([string]$target, [bool]$unique) {
        $all = @(Get-Windows)
        if (-not $target) {
            $front = @($all | Where-Object { $_.foreground })
            if ($front.Count -eq 0) { Fail 'no ordinary window is in the foreground; name one with target' }
            return $front[0]
        }
        if ($target -match '^\d+$') { $hits = @($all | Where-Object { $_.handle -eq [int64]$target }) }
        else {
            $hits = @($all | Where-Object { $_.title -like "*$target*" -or $_.process -like $target })
        }
        if ($hits.Count -eq 0) { Fail ("no window matches '" + $target + "'. Open windows: " + (($all | ForEach-Object { $_.title }) -join ' | ')) }
        if ($unique -and $hits.Count -gt 1) { Fail ("'" + $target + "' matches " + $hits.Count + ' windows; name one by handle: ' + (($hits | ForEach-Object { "$($_.handle)=$($_.title)" }) -join ' | ')) }
        return $hits[0]
    }

    function Set-Front($window) {
        $h = [IntPtr]$window.handle
        if ([R46Win]::IsIconic($h)) { [void][R46Win]::ShowWindow($h, 9) }
        for ($i = 0; $i -lt 10; $i++) {
            [R46Win]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero)            # a tap of Alt lets this process take the foreground
            [R46Win]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)
            [void][R46Win]::SetForegroundWindow($h)
            Start-Sleep -Milliseconds 150
            if ([R46Win]::GetForegroundWindow() -eq $h) { return $true }
        }
        return $false
    }

    function After($window) {
        $now = @(Get-Windows | Where-Object { $_.handle -eq $window.handle })
        if ($now.Count) { return $now[0] }
        return [pscustomobject]@{ handle = $window.handle; title = $window.title; closed = $true }
    }

    switch ($request.op) {
        'windows' { Out-Result @{ windows = @(Get-Windows) } }
        'focus' {
            $w = Find-Window $request.target $false
            if (-not (Set-Front $w)) { Fail ("Windows would not bring '" + $w.title + "' to the front") }
            Out-Result @{ window = (After $w) }
        }
        { $_ -in 'maximize', 'minimize', 'restore' } {
            $w = Find-Window $request.target $false
            $code = @{ maximize = 3; minimize = 6; restore = 9 }[$request.op]
            [void][R46Win]::ShowWindow([IntPtr]$w.handle, $code)
            if ($request.op -ne 'minimize') { [void](Set-Front $w) }
            Start-Sleep -Milliseconds 300
            Out-Result @{ window = (After $w) }
        }
        'close' {
            $w = Find-Window $request.target $true
            [void][R46Win]::PostMessage([IntPtr]$w.handle, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero)   # WM_CLOSE: the app may ask to save
            Start-Sleep -Milliseconds 1200
            Out-Result @{ window = (After $w); note = 'asked the window to close; an application with unsaved work shows its own prompt' }
        }
        'explorer' {
            Start-Process -FilePath 'explorer.exe' -ArgumentList ('"' + $request.windows_path + '"')
            Out-Result @{ opened = $request.windows_path }
        }
        'open' {
            Start-Process -FilePath $request.windows_path
            Out-Result @{ opened = $request.windows_path }
        }
        'open_url' {
            Start-Process -FilePath $request.url
            Out-Result @{ opened = $request.url }
        }
        'launch' {
            if ($request.arguments) { Start-Process -FilePath $request.program -ArgumentList $request.arguments }
            else { Start-Process -FilePath $request.program }
            Out-Result @{ launched = $request.program }
        }
        'keys' {
            $w = Find-Window $request.target $false
            if (-not (Set-Front $w)) { Fail ("Windows would not bring '" + $w.title + "' to the front to scroll it") }
            for ($i = 0; $i -lt [int]$request.count; $i++) { [System.Windows.Forms.SendKeys]::SendWait($request.keys) }
            Out-Result @{ window = (After $w); keys = $request.keys; count = [int]$request.count }
        }
        'screenshot' {
            $bounds = [System.Windows.Forms.SystemInformation]::VirtualScreen
            $bitmap = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
            $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
            $graphics.CopyFromScreen($bounds.Left, $bounds.Top, 0, 0, $bitmap.Size)
            $folder = Join-Path $env:TEMP 'r46-terminal'
            [void](New-Item -ItemType Directory -Force -Path $folder)
            $path = Join-Path $folder ($request.name + '.jpg')
            $codec = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
            $params = New-Object System.Drawing.Imaging.EncoderParameters 1
            $params.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality, [long]85)
            $bitmap.Save($path, $codec, $params)
            $graphics.Dispose(); $bitmap.Dispose()
            Out-Result @{ path = $path; width = $bounds.Width; height = $bounds.Height; windows = @(Get-Windows | Where-Object { $_.foreground }) }
        }
        default { Fail ('unknown desktop operation ' + $request.op) }
    }
} catch {
    Fail $_.Exception.Message
}
