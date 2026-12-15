$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$cscExe = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$appDir = Split-Path -Path $MyInvocation.MyCommand.Path -Parent
$projectRoot = (Resolve-Path (Join-Path $appDir "..")).Path
$pyCandidates = @(
  $env:DOUYIN_AUTOPILOT_PYTHON,
  (Join-Path $projectRoot ".venv\Scripts\python.exe"),
  (Join-Path $env:USERPROFILE ".gemini\config\skills\computer-use\.venv\Scripts\python.exe")
) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
$pyExe = $pyCandidates | Select-Object -First 1
if (-not $pyExe) {
  $cmd = Get-Command python -ErrorAction SilentlyContinue
  if ($cmd) { $pyExe = $cmd.Source }
}
if (-not (Test-Path -LiteralPath $cscExe)) {
  throw "未找到 .NET Framework 编译器：$cscExe"
}

$srcCs = Join-Path $appDir "launcher.cs"
$iconScript = Join-Path $appDir "generate_icon.py"
$iconFile = Join-Path $appDir "app.ico"
$outExe = Join-Path $projectRoot "DouyinAutopilotInspector.exe"

if (Test-Path -LiteralPath $iconScript) {
  & $pyExe $iconScript
  if ($LASTEXITCODE -ne 0) {
    throw "生成应用图标失败（exit=$LASTEXITCODE）"
  }
}

Write-Output "Compiling $srcCs -> $outExe"
$cscArgs = @(
  "/nologo",
  "/utf8output",
  "/target:winexe",
  "/optimize+",
  "/r:System.dll",
  "/r:System.Windows.Forms.dll",
  "/r:System.Web.Extensions.dll",
  "/out:$outExe"
)
if (Test-Path -LiteralPath $iconFile) {
  $cscArgs += "/win32icon:$iconFile"
}
$cscArgs += $srcCs

& $cscExe @cscArgs

if ($LASTEXITCODE -ne 0) {
  throw "csc.exe 编译失败（exit=$LASTEXITCODE）"
}

$info = Get-Item -LiteralPath $outExe
Write-Output "BUILD_OK=$($info.FullName) ($($info.Length) bytes)"
