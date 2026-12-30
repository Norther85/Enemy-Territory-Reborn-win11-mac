# window_picture.ps1 FOLDER PID...: a picture of each program's window, though something may be in front of it.
param($out, [Parameter(ValueFromRemainingArguments)]$ids)
Add-Type -AssemblyName System.Drawing
Add-Type 'using System;using System.Runtime.InteropServices;public class W{[DllImport("user32.dll")]public static extern bool PrintWindow(IntPtr h,IntPtr d,uint f);[DllImport("user32.dll")]public static extern bool GetWindowRect(IntPtr h,out R r);public struct R{public int l,t,r,b;}}'
foreach ($i in $ids) {
    $p = Get-Process -Id $i; $r = New-Object W+R; [void][W]::GetWindowRect($p.MainWindowHandle, [ref]$r)
    $b = New-Object Drawing.Bitmap ([Math]::Max(1, $r.r - $r.l)), ([Math]::Max(1, $r.b - $r.t))
    $g = [Drawing.Graphics]::FromImage($b); $d = $g.GetHdc(); [void][W]::PrintWindow($p.MainWindowHandle, $d, 2); $g.ReleaseHdc($d)
    $b.Save("$out\$i.png")
}
