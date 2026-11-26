#requires -Version 7.0
# Built-in G12 window input. The capture must independently observe each actual effect.
param([ValidateSet('lifecycle','quit')][string]$Action='lifecycle',
      [ValidateRange(1,100)][int]$Cycles=50)
$ErrorActionPreference='Stop'
if(-not $IsWindows){throw 'Windows masaüstü gerekir.'}
$id=[int]$env:LEMMYLEVNI_PID
$game=Get-Process -Id $id -ErrorAction Stop
$limit=[Diagnostics.Stopwatch]::StartNew()
while(-not $game.MainWindowHandle -and -not $game.HasExited -and $limit.Elapsed.TotalSeconds -lt 40){
    [Threading.Thread]::Sleep(100);$game.Refresh()
}
$window=$game.MainWindowHandle
if(-not $window){throw 'Oyunun penceresi bulunamadı.'}
if($Action -eq 'quit'){
    if(-not $game.CloseMainWindow()){throw 'Normal kapatma isteği gönderilemedi.'}
    exit 0
}
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class GameWindow103 {
    [StructLayout(LayoutKind.Sequential)] public struct Rect {public int left,top,right,bottom;}
    [DllImport("user32")] public static extern bool GetWindowRect(IntPtr w,out Rect r);
    [DllImport("user32")] public static extern bool SetWindowPos(IntPtr w,IntPtr z,int x,int y,int cx,int cy,int flags);
    [DllImport("user32")] public static extern bool SetForegroundWindow(IntPtr w);
    [DllImport("user32")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32")] public static extern void keybd_event(byte key,byte scan,uint flags,UIntPtr info);
    public static void Alt(byte key) {
        keybd_event(18,0,0,UIntPtr.Zero); keybd_event(key,0,0,UIntPtr.Zero);
        keybd_event(key,0,2,UIntPtr.Zero); keybd_event(18,0,2,UIntPtr.Zero);
    }
}
'@
function ShowGame {
    [void][GameWindow103]::SetForegroundWindow($window)
    [Threading.Thread]::Sleep(250)
    if([GameWindow103]::GetForegroundWindow() -ne $window){throw 'Oyun etkin pencere değil.'}
}
function MeasureAction([string]$key,[scriptblock]$run) {
    $begin=[Diagnostics.Stopwatch]::GetTimestamp()
    & $run
    @{request=$key;cycle=$cycle;pid=$id;qpc_start=$begin;qpc_end=[Diagnostics.Stopwatch]::GetTimestamp()} | ConvertTo-Json -Compress
}
ShowGame
$r=[GameWindow103+Rect]::new()
if(-not [GameWindow103]::GetWindowRect($window,[ref]$r)){throw 'Pencere boyutu okunamadı.'}
$width=$r.right-$r.left;$height=$r.bottom-$r.top
for($cycle=1;$cycle -le $Cycles;$cycle++){
MeasureAction 'resize' {
    if(-not [GameWindow103]::SetWindowPos($window,[IntPtr]::Zero,$r.left,$r.top,[Math]::Max(400,$width-113),[Math]::Max(300,$height-67),4)){throw 'Resize isteği başarısız.'}
    [Threading.Thread]::Sleep(1000)
    if(-not [GameWindow103]::SetWindowPos($window,[IntPtr]::Zero,$r.left,$r.top,$width,$height,4)){throw 'Pencere boyutu geri yüklenemedi.'}
}
MeasureAction 'alt-tab' {
    ShowGame;[GameWindow103]::Alt(9);[Threading.Thread]::Sleep(800)
    if([GameWindow103]::GetForegroundWindow() -eq $window){throw 'Alt-tab etkisi görülmedi.'}
    ShowGame
}
MeasureAction 'fullscreen' {
    ShowGame;[GameWindow103]::Alt(13);[Threading.Thread]::Sleep(1000)
    ShowGame;[GameWindow103]::Alt(13);[Threading.Thread]::Sleep(1000)
}
}
