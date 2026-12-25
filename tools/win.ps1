param([string]$cmd, [int]$x=0, [int]$y=0, [string]$out="")
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public class W { [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr h, out RECT r);
[DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h, ref POINT p);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
[DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y);
[DllImport("user32.dll")] public static extern void mouse_event(int f,int x,int y,int d,int e);
[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
[DllImport("user32.dll")] public static extern void keybd_event(byte k,byte s,int f,int e);
public struct RECT{public int L,T,R,B;} public struct POINT{public int X,Y;} }
"@
[W]::SetProcessDPIAware() | Out-Null
$p = Get-Process maid01 -ErrorAction Stop | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
$h = $p.MainWindowHandle
$r = New-Object W+RECT; [W]::GetClientRect($h,[ref]$r) | Out-Null
$pt = New-Object W+POINT; [W]::ClientToScreen($h,[ref]$pt) | Out-Null
[W]::SetForegroundWindow($h) | Out-Null
if ($cmd -eq "shot") {
  $bmp = New-Object Drawing.Bitmap $r.R, $r.B
  $g = [Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($pt.X,$pt.Y,0,0,$bmp.Size)
  $s = New-Object Drawing.Bitmap $bmp, ([int]($r.R/2)), ([int]($r.B/2)); $s.Save($out); "size $($r.R)x$($r.B)"
} elseif ($cmd -eq "key") {
  Start-Sleep -Milliseconds 200; [W]::keybd_event([byte]$x,0,0,0); Start-Sleep -Milliseconds 80; [W]::keybd_event([byte]$x,0,2,0)
} elseif ($cmd -eq "rclick") {
  Start-Sleep -Milliseconds 200; [W]::SetCursorPos($pt.X+$x, $pt.Y+$y) | Out-Null; Start-Sleep -Milliseconds 100; [W]::mouse_event(8,0,0,0,0); Start-Sleep -Milliseconds 60; [W]::mouse_event(16,0,0,0,0)
} elseif ($cmd -eq "move") {
  [W]::SetCursorPos($pt.X+$x, $pt.Y+$y) | Out-Null
} elseif ($cmd -eq "click") {
  Start-Sleep -Milliseconds 200
  [W]::SetCursorPos($pt.X+$x, $pt.Y+$y) | Out-Null; Start-Sleep -Milliseconds 100
  [W]::mouse_event(2,0,0,0,0); Start-Sleep -Milliseconds 60; [W]::mouse_event(4,0,0,0,0)
}
