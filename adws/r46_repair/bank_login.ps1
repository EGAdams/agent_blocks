# One real mouse click on the Log In button under a password box, in the named bank window. Reads no field values.
# $Spec is prepended: {"title":"login - Fifth Third Bank"}.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
function Out-Result($object) { [Console]::WriteLine('R46_DESKTOP: ' + ($object | ConvertTo-Json -Compress -Depth 4)); exit 0 }
function Fail($message) { [Console]::WriteLine('R46_DESKTOP_ERROR: ' + $message); exit 1 }
try {
    $request = $Spec | ConvertFrom-Json
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class R46Mouse {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint flags, uint x, uint y, uint data, UIntPtr extra);
    [DllImport("user32.dll")] public static extern void keybd_event(byte key, byte scan, uint flags, UIntPtr extra);
}
'@
    [void][R46Mouse]::SetProcessDPIAware()
    $auto = [System.Windows.Automation.AutomationElement]
    $windows = @(Get-Process chrome | Where-Object { $_.MainWindowTitle -like ($request.title + '*') })
    if ($windows.Count -ne 1) { Fail ('expected one Chrome window titled ' + $request.title + ', saw ' + $windows.Count) }
    $handle = $windows[0].MainWindowHandle
    for ($i = 0; $i -lt 10 -and [R46Mouse]::GetForegroundWindow() -ne $handle; $i++) {
        [R46Mouse]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero); [R46Mouse]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)
        [void][R46Mouse]::SetForegroundWindow($handle); Start-Sleep -Milliseconds 200
    }
    if ([R46Mouse]::GetForegroundWindow() -ne $handle) { Fail 'the bank window would not come to the front' }
    $root = $auto::FromHandle($handle)
    $secret = New-Object System.Windows.Automation.PropertyCondition($auto::IsPasswordProperty, $true)
    $buttons = New-Object System.Windows.Automation.AndCondition(
        (New-Object System.Windows.Automation.PropertyCondition($auto::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button)),
        (New-Object System.Windows.Automation.PropertyCondition($auto::NameProperty, 'Log In')))
    $password = $null; $under = @()
    for ($i = 0; $i -lt 8 -and $under.Count -eq 0; $i++) {      # Chrome builds its accessibility tree on first asking
        $password = $root.FindFirst('Descendants', $secret)
        if ($password) {
            $floor = $password.Current.BoundingRectangle.Bottom
            $under = @($root.FindAll('Descendants', $buttons) | Where-Object { -not $_.Current.IsOffscreen -and $_.Current.BoundingRectangle.Top -ge $floor })
        }
        if ($under.Count -eq 0) { Start-Sleep -Milliseconds 700 }
    }
    if (-not $password) { Fail 'no password box on this page; nothing was clicked' }
    if ($under.Count -eq 0) { Fail 'no visible Log In button under the password box; nothing was clicked' }
    $r = ($under | Sort-Object { $_.Current.BoundingRectangle.Top } | Select-Object -First 1).Current.BoundingRectangle
    $x = [int]($r.Left + $r.Width / 2); $y = [int]($r.Top + $r.Height / 2)
    [void][R46Mouse]::SetCursorPos($x, $y); Start-Sleep -Milliseconds 200
    [R46Mouse]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 80
    [R46Mouse]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Seconds 12
    $after = (Get-Process -Id $windows[0].Id).MainWindowTitle
    Out-Result @{ clicked = $true; title_after = ($after -replace '\d{4,}', '####') }
} catch {
    Fail $_.Exception.Message
}
