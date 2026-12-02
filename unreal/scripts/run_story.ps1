# Render a story job with Unreal: jobs\<Job>\story.json + timing.json -> renders\<Job>\shot_###.mov (or PNG frames)
# Usage: run_story.bat              (job named in jobs\NEXT.txt)
#        run_story.bat -Job name -Shots "0,4,7"   (only some shots)   -NoRender (build levels only)   -Resume (keep finished shots)
#        -Batch 15: Unreal renders at most this many shots per session, then restarts (frees RAM; output identical)
param([string]$Job = '', [string]$Shots = '', [switch]$NoRender, [switch]$Resume, [int]$TimeoutMin = 60, [int]$Batch = 15)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
if (-not $Job) { $Job = (Get-Content (Join-Path $Root 'jobs\NEXT.txt') -Raw).Trim() }
$UE = 'C:\Program Files\Epic Games\UE_5.8'
$Cmd = Join-Path $UE 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$Logs = Join-Path $Root 'logs'
$ProjDir = Join-Path $Root 'UE\Factory'
$Proj = Join-Path $ProjDir 'Factory.uproject'
New-Item -ItemType Directory -Force $Logs, (Join-Path $ProjDir 'Config'), (Join-Path $ProjDir 'Content\Python'), (Join-Path $Root "renders\$Job") | Out-Null
$Report = Join-Path $Logs 'story_report.txt'
function Say($m) { Write-Host $m; Add-Content -Path $Report -Value $m -Encoding UTF8 }
Set-Content -Encoding UTF8 $Report "=== Story render $Job  $(Get-Date -Format s)  shots=$Shots"
if (-not (Test-Path (Join-Path $Root "jobs\$Job\story.json"))) { Say "FAIL: jobs\$Job\story.json missing"; exit 1 }

$want = 'PythonScriptPlugin','EditorScriptingUtilities','SequencerScripting','MovieRenderPipeline','Niagara','AppleProResMedia','AvidDNxMedia'
$plugins = @()
foreach ($p in $want) {
  $f = Get-ChildItem (Join-Path $UE 'Engine\Plugins') -Recurse -Filter "$p.uplugin" -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($f) { $plugins += @{ Name = $p; Enabled = $true } } else { Say "plugin missing: $p" }
}
[ordered]@{ FileVersion = 3; EngineAssociation = '5.8'; Category = ''; Description = 'VideoFactory'; Plugins = $plugins } | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 $Proj
Copy-Item (Join-Path $Root 'UE\SnowTest\Config\DefaultEngine.ini') (Join-Path $ProjDir 'Config\DefaultEngine.ini') -Force
Copy-Item (Join-Path $Root 'UE\SnowTest\Content\Python\init_unreal.py') (Join-Path $ProjDir 'Content\Python\init_unreal.py') -Force

$env:VF_ROOT = $Root; $env:VF_JOB = $Job; $env:VF_SHOTS = $Shots; $env:VF_SKIP_DONE = '1'
$env:VF_SCRIPT = Join-Path $Root 'scripts\ue_story.py'
if ($NoRender) { $env:VF_NORENDER = '1' } else { Remove-Item Env:VF_NORENDER -ErrorAction SilentlyContinue }
$outDir = Join-Path $Root "renders\$Job"
$doneFile = Join-Path $outDir 'done.txt'
if (-not $Resume) { Remove-Item $doneFile -ErrorAction SilentlyContinue }
$nShots = (Get-Content (Join-Path $Root "jobs\$Job\story.json") -Raw | ConvertFrom-Json).shots.Count
$want = if ($Shots) { $Shots.Split(',') | ForEach-Object { [int]$_ } } else { 0..($nShots - 1) }
$ueLog = Join-Path $Logs 'story_unreal.log'
$sw = [Diagnostics.Stopwatch]::StartNew()
$codecs = @('prores', 'prores', 'dnx', 'dnx', 'png')
$batches = @(); for ($b = 0; $b -lt $want.Count; $b += $Batch) { $batches += ,@($want[$b..([Math]::Min($b + $Batch, $want.Count) - 1)]) }
$allWant = $want
foreach ($want in $batches) {
$env:VF_SHOTS = ($want -join ',')
Say "batch: shots $($env:VF_SHOTS)"
for ($attempt = 0; $attempt -lt $codecs.Count; $attempt++) {
  $env:VF_CODEC = $codecs[$attempt]
  Say "Attempt $($attempt + 1) ($($env:VF_CODEC)): starting Unreal for job $Job (don't close the editor window)..."
  $p = Start-Process -FilePath $Cmd -ArgumentList @("`"$Proj`"", '-unattended', '-nosplash', '-NoSound', "-abslog=`"$ueLog`"") -PassThru -WindowStyle Normal
  if (-not $p.WaitForExit($TimeoutMin * 60 * 1000)) { Stop-Process -Id $p.Id -Force; Say "timed out after $TimeoutMin min" }
  Say ("Unreal exited code={0} at {1:N1} min" -f $p.ExitCode, $sw.Elapsed.TotalMinutes)
  if ($NoRender) { break }
  $done = @(); if (Test-Path $doneFile) { $done = Get-Content $doneFile | Where-Object { $_ -match '^\d+$' } | ForEach-Object { [int]$_ } }
  $missing = @($want | Where-Object { $done -notcontains $_ })
  Say "done $($done.Count), missing: $($missing -join ',')"
  if ($missing.Count -eq 0) { Say 'ALL_SHOTS_DONE'; break }
  Copy-Item $ueLog (Join-Path $Logs "story_unreal_attempt$($attempt + 1).log") -Force -ErrorAction SilentlyContinue
}
Select-String -Path $ueLog -Pattern 'mem \d+MB' -ErrorAction SilentlyContinue | ForEach-Object { Say $_.Line }
if ($NoRender) { break }
}
$want = $allWant
Get-ChildItem (Join-Path $Root "renders\$Job") | ForEach-Object { Say ("{0}  {1:N1} MB" -f $_.Name, ($_.Length/1MB)) }
Select-String -Path $ueLog -Pattern '\[VF\]' -ErrorAction SilentlyContinue | Select-Object -Last 80 | ForEach-Object { Say $_.Line }
Say '=== done'
