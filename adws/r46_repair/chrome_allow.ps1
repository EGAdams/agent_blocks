# Chrome's "Allow remote debugging?" box: list it, or press one of its two buttons through UI Automation.
# $Spec is prepended: {"op":"boxes"} or {"op":"press","handle":N,"button":"Allow"|"Cancel"}.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
function Out-Result($object) { [Console]::WriteLine('R46_DESKTOP: ' + ($object | ConvertTo-Json -Compress -Depth 4)); exit 0 }
function Fail($message) { [Console]::WriteLine('R46_DESKTOP_ERROR: ' + $message); exit 1 }
try {
    $request = $Spec | ConvertFrom-Json
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    $auto = [System.Windows.Automation.AutomationElement]
    $title = 'Allow remote debugging?'
    Add-Type @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public static class R46Box {
    public delegate bool EnumProc(IntPtr hwnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc proc, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hwnd);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr hwnd, StringBuilder text, int max);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
    public static List<IntPtr> Titled(string title) {
        var found = new List<IntPtr>();
        EnumWindows((h, l) => { var b = new StringBuilder(512); GetWindowText(h, b, 512);
            if (IsWindowVisible(h) && b.ToString() == title) found.Add(h); return true; }, IntPtr.Zero);
        return found;
    }
}
'@
    function Get-Boxes {
        foreach ($h in [R46Box]::Titled($title)) {
            $procId = [uint32]0
            [void][R46Box]::GetWindowThreadProcessId($h, [ref]$procId)
            $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
            if ($proc -and $proc.ProcessName -eq 'chrome') { [int64]$h }
        }
    }
    $boxes = @(Get-Boxes)
    if ($request.op -eq 'boxes') { Out-Result @{ boxes = @($boxes) } }
    if ($request.op -ne 'press' -or @('Allow', 'Cancel') -notcontains $request.button) { Fail 'unknown operation' }
    if (@($boxes | Where-Object { $_ -eq [int64]$request.handle }).Count -ne 1) { Fail 'that Allow box is no longer there' }
    $box = $auto::FromHandle([IntPtr][int64]$request.handle)
    $isButton = New-Object System.Windows.Automation.PropertyCondition($auto::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button)
    $named = New-Object System.Windows.Automation.PropertyCondition($auto::NameProperty, [string]$request.button)
    $both = New-Object System.Windows.Automation.AndCondition($isButton, $named)
    Start-Sleep -Milliseconds 1000      # Chrome ignores a press on a box that has only just appeared
    $button = $box.FindFirst('Descendants', $both)
    if (-not $button) { Fail ("the box shows no '" + $request.button + "' button") }
    $button.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
    Out-Result @{ pressed = [string]$request.button }
} catch {
    Fail $_.Exception.Message
}
