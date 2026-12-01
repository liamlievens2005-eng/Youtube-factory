# Step 1 of UNREAL_PLAN.md: verify headless Unreal + Python, build a 3 s snow test shot, render it with MRQ, time it.
# Usage:  run_step1.bat            (build scene + render)
#         run_step1.bat -RenderOnly (re-render the saved scene; use this for an honest timing after shaders are cached)
param([switch]$RenderOnly, [int]$TimeoutMin = 120)
$ErrorActionPreference = 'Stop'
$Root  = Split-Path -Parent $PSScriptRoot
$UE    = 'C:\Program Files\Epic Games\UE_5.8'
$Cmd   = Join-Path $UE 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$Logs  = Join-Path $Root 'logs'
$ProjDir = Join-Path $Root 'UE\SnowTest'
$Proj  = Join-Path $ProjDir 'SnowTest.uproject'
$Py    = Join-Path $Root 'scripts\step1_snow_test.py'
New-Item -ItemType Directory -Force $Logs, (Join-Path $ProjDir 'Config'), (Join-Path $Root 'renders\step1') | Out-Null
$Report = Join-Path $Logs 'step1_report.txt'
function Say($m) { Write-Host $m; Add-Content -Path $Report -Value $m -Encoding UTF8 }
Set-Content -Encoding UTF8 $Report "=== Step 1  $(Get-Date -Format s)  mode=$(if($RenderOnly){'render'}else{'build'})"

# --- machine checks -------------------------------------------------------
if (-not (Test-Path $Cmd)) { Say "FAIL: UnrealEditor-Cmd.exe not found at $Cmd"; exit 1 }
Say "UnrealEditor-Cmd: $Cmd"
$drv = Get-PSDrive -Name $Root.Substring(0,1)
Say ("Free disk on {0}: {1:N1} GB" -f $drv.Name, ($drv.Free/1GB))
Get-CimInstance Win32_VideoController | ForEach-Object { Say "GPU: $($_.Name)  driver $($_.DriverVersion)" }
Say ("RAM: {0:N0} GB" -f ((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB))
$ff = Get-Command ffmpeg -ErrorAction SilentlyContinue
Say "ffmpeg: $(if($ff){$ff.Source}else{'not installed'})"

# --- project (only plugins that exist in this engine) ----------------------
$want = 'PythonScriptPlugin','EditorScriptingUtilities','SequencerScripting','MovieRenderPipeline','Niagara'
$plugins = @()
foreach ($p in $want) {
  $f = Get-ChildItem (Join-Path $UE 'Engine\Plugins') -Recurse -Filter "$p.uplugin" -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($f) { $plugins += @{ Name = $p; Enabled = $true }; Say "plugin ok: $p" } else { Say "plugin MISSING: $p" }
}
if (-not ($plugins | Where-Object { $_.Name -eq 'PythonScriptPlugin' })) { Say 'FAIL: no Python plugin'; exit 1 }
$uproject = [ordered]@{ FileVersion = 3; EngineAssociation = '5.8'; Category = ''; Description = 'VideoFactory step 1'; Plugins = $plugins }
$uproject | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 $Proj
@'
[/Script/Engine.RendererSettings]
r.DynamicGlobalIlluminationMethod=1
r.ReflectionMethod=1
r.Shadow.Virtual.Enable=1
r.GenerateMeshDistanceFields=True
r.AllowStaticLighting=False
r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange=True
r.AntiAliasingMethod=4
r.VolumetricFog=1

[/Script/WindowsTargetPlatform.WindowsTargetSettings]
DefaultGraphicsRHI=DefaultGraphicsRHI_DX12

[/Script/PythonScriptPlugin.PythonScriptPluginSettings]
bDeveloperMode=False
'@ | Set-Content -Encoding UTF8 (Join-Path $ProjDir 'Config\DefaultEngine.ini')

# --- run Unreal -------------------------------------------------------------
$env:VF_ROOT = $Root
$env:VF_MODE = $(if ($RenderOnly) { 'render' } else { 'build' })
$ueLog = Join-Path $Logs 'step1_unreal.log'
$env:VF_SCRIPT = $Py
if (-not (Test-Path (Join-Path $ProjDir 'Content\Python\init_unreal.py'))) { Say "FAIL: UE\SnowTest\Content\Python\init_unreal.py missing"; exit 1 }
$ueArgs = @("`"$Proj`"", '-unattended', '-nosplash', '-NoSound', "-abslog=`"$ueLog`"")
Say "Starting Unreal (first run compiles shaders - can take 10-40 min; don't close the editor window)..."
$sw = [Diagnostics.Stopwatch]::StartNew()
$p = Start-Process -FilePath $Cmd -ArgumentList $ueArgs -PassThru -WindowStyle Normal
if (-not $p.WaitForExit($TimeoutMin * 60 * 1000)) { Stop-Process -Id $p.Id -Force; Say "FAIL: timed out after $TimeoutMin min" }
$sw.Stop()
Say ("Unreal exited code={0} after {1:N1} min" -f $p.ExitCode, $sw.Elapsed.TotalMinutes)

# --- results ---------------------------------------------------------------
$res = Join-Path $Logs 'step1_result.json'
if (Test-Path $res) { Say "--- step1_result.json"; Get-Content $res | ForEach-Object { Say $_ } }
$frames = @(Get-ChildItem (Join-Path $Root 'renders\step1') -Filter '*.png' -ErrorAction SilentlyContinue)
Say "PNG frames written: $($frames.Count)"
if ($ff -and $frames.Count -gt 0) {
  & $ff.Source -y -loglevel error -framerate 60 -i (Join-Path $Root 'renders\step1\snowtest.%04d.png') -c:v libx264 -pix_fmt yuv420p -crf 18 (Join-Path $Root 'renders\step1_snowtest.mp4')
  Say 'mp4: renders\step1_snowtest.mp4'
}
Select-String -Path $ueLog -Pattern '\[VF\]|Error:|LogPython: Error|Traceback' -ErrorAction SilentlyContinue | Select-Object -Last 60 | ForEach-Object { Say $_.Line }
Say '=== done'
