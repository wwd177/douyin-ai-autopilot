param(
  [Parameter(Mandatory = $true)]
  [string]$ProjectDir,

  [string]$EntryHtml = "render.html",

  [Parameter(Mandatory = $true)]
  [string]$OutputMp4,

  [string]$CoverOutPath = "",

  [int]$TotalFrames = 600,
  [int]$Fps = 30,
  [int]$Width = 1920,
  [int]$Height = 1080,
  [int]$Port = 0,
  [int]$BatchSize = 450,
  [int]$FrameTimeoutSec = 45
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$rootDir = (Resolve-Path -LiteralPath $ProjectDir).Path
$entryFull = Join-Path $rootDir $EntryHtml
if (-not (Test-Path -LiteralPath $entryFull -PathType Leaf)) {
  throw "未找到入口渲染页面：$entryFull"
}

$browserExe = @(
  "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
  "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
  "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
  "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $browserExe) { throw "未找到本机 Chrome 或 Edge 浏览器。" }

$ffmpegExe = if ($env:DOUYIN_AUTOPILOT_FFMPEG) { $env:DOUYIN_AUTOPILOT_FFMPEG } else { Join-Path $env:USERPROFILE ".dsh\bin\ffmpeg.exe" }
if (-not (Test-Path -LiteralPath $ffmpegExe)) {
  $cmd = Get-Command ffmpeg -ErrorAction SilentlyContinue
  if ($cmd) { $ffmpegExe = $cmd.Source } else { throw "未找到 ffmpeg 可执行文件，请安装 FFmpeg 或设置 DOUYIN_AUTOPILOT_FFMPEG。" }
}
$ffprobeExe = if ($env:DOUYIN_AUTOPILOT_FFPROBE) { $env:DOUYIN_AUTOPILOT_FFPROBE } else { Join-Path $env:USERPROFILE ".dsh\bin\ffprobe.exe" }
if (-not (Test-Path -LiteralPath $ffprobeExe)) {
  $cmd = Get-Command ffprobe -ErrorAction SilentlyContinue
  if ($cmd) { $ffprobeExe = $cmd.Source } else { throw "未找到 ffprobe 可执行文件，请安装 FFprobe 或设置 DOUYIN_AUTOPILOT_FFPROBE。" }
}

# 动态申请空闲回环端口，避免多任务并发冲突
if ($Port -le 0) {
  $tcp = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, 0)
  $tcp.Start()
  $Port = ([System.Net.IPEndPoint]$tcp.LocalEndpoint).Port
  $tcp.Stop()
}

$runTag = "dyrender_" + [Guid]::NewGuid().ToString("N").Substring(0, 10)
$tmpDir = Join-Path $rootDir ("render_tmp_" + $runTag)
New-Item -ItemType Directory -Path $tmpDir -Force | Out-Null

$outParent = Split-Path -Path $OutputMp4 -Parent
if ($outParent) {
  New-Item -ItemType Directory -Path $outParent -Force | Out-Null
}

$mimeMap = @{
  ".html" = "text/html; charset=utf-8"
  ".js"   = "application/javascript; charset=utf-8"
  ".mjs"  = "application/javascript; charset=utf-8"
  ".css"  = "text/css; charset=utf-8"
  ".json" = "application/json; charset=utf-8"
  ".svg"  = "image/svg+xml"
  ".png"  = "image/png"
  ".jpg"  = "image/jpeg"
  ".jpeg" = "image/jpeg"
  ".webp" = "image/webp"
  ".woff2" = "font/woff2"
}

$audioWavPath = Join-Path $tmpDir "rendered_audio.wav"
$audioReceived = $false

function Get-NextMissingFrame {
  for ($i = 0; $i -lt $TotalFrames; $i++) {
    $f = Join-Path $tmpDir ("frame_{0:D5}.jpg" -f $i)
    if (-not (Test-Path -LiteralPath $f) -or ((Get-Item -LiteralPath $f).Length -lt 1024)) {
      return $i
    }
  }
  return $TotalFrames
}

$listener = New-Object System.Net.HttpListener
$prefix = "http://127.0.0.1:$Port/"
$listener.Prefixes.Add($prefix)
$listener.Start()

try {
  $batchIdx = 0
  $maxBatches = [Math]::Max(8, [int][Math]::Ceiling($TotalFrames / [double]$BatchSize) + 4)

  while ($true) {
    $startFrame = Get-NextMissingFrame
    if ($startFrame -ge $TotalFrames) { break }
    $endFrame = [Math]::Min($TotalFrames, $startFrame + $BatchSize)
    $skipAudio = if ($audioReceived) { "1" } else { "0" }
    $batchIdx++

    $profileDir = Join-Path $tmpDir ("profile_" + $runTag + "_" + $batchIdx)
    New-Item -ItemType Directory -Path $profileDir -Force | Out-Null

    Write-Output "BATCH_START #$batchIdx range=$startFrame..$endFrame total=$TotalFrames skipAudio=$skipAudio port=$Port"
    [Console]::Out.Flush()

    $encodedEntry = [System.Uri]::EscapeUriString($EntryHtml)
    $url = "${prefix}${encodedEntry}?startFrame=$startFrame&endFrame=$endFrame&totalFrames=$TotalFrames&fps=$Fps&width=$Width&height=$Height&skipAudio=$skipAudio"
    $proc = Start-Process -FilePath $browserExe -ArgumentList @(
      "--headless=new",
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-background-timer-throttling",
      "--disable-renderer-backgrounding",
      "--autoplay-policy=no-user-gesture-required",
      "--window-size=$Width,$Height",
      "--user-data-dir=`"$profileDir`"",
      $url
    ) -PassThru

    $batchDone = $false
    $renderErr = $null
    $lastAct = Get-Date
    try {
      while (-not $batchDone) {
        $async = $listener.BeginGetContext($null, $null)
        while (-not $async.AsyncWaitHandle.WaitOne(500)) {
          if (((Get-Date) - $lastAct).TotalSeconds -gt $FrameTimeoutSec) {
            break
          }
        }
        if (-not $async.IsCompleted) {
          $renderErr = "批次 #$batchIdx 等待浏览器帧回传超时（>${FrameTimeoutSec}s）"
          break
        }

        $ctx = $listener.EndGetContext($async)
        $lastAct = Get-Date
        $req = $ctx.Request
        $resp = $ctx.Response
        $path = $req.Url.AbsolutePath

        if ($req.HttpMethod -eq "POST" -and $path -eq "/api/audio") {
          $fs = [System.IO.File]::Create($audioWavPath)
          try { $req.InputStream.CopyTo($fs) } finally { $fs.Close() }
          $audioReceived = $true
          $resp.StatusCode = 200
          $resp.KeepAlive = $false
          $resp.Close()
          Write-Output "AUDIO_WAV_READY size=$((Get-Item -LiteralPath $audioWavPath).Length)"
          [Console]::Out.Flush()
          continue
        }

        if ($req.HttpMethod -eq "POST" -and $path -eq "/api/frame") {
          $idx = $req.QueryString["idx"]
          $framePath = Join-Path $tmpDir ("frame_" + $idx + ".jpg")
          $fs = [System.IO.File]::Create($framePath)
          try { $req.InputStream.CopyTo($fs) } finally { $fs.Close() }
          $resp.StatusCode = 200
          $resp.KeepAlive = $false
          $resp.Close()
          $n = [int]$idx
          if ((($n + 1) % 150 -eq 0) -or ($n + 1 -eq $endFrame)) {
            Write-Output "RENDER_PROGRESS $($n + 1)/$TotalFrames"
            [Console]::Out.Flush()
          }
          continue
        }

        if ($req.HttpMethod -eq "POST" -and $path -eq "/api/batch_done") {
          $resp.StatusCode = 200
          $resp.KeepAlive = $false
          $resp.Close()
          $batchDone = $true
          Write-Output "BATCH_OK #$batchIdx"
          [Console]::Out.Flush()
          continue
        }

        if ($req.HttpMethod -eq "POST" -and $path -eq "/api/error") {
          $renderErr = $req.QueryString["msg"]
          $resp.StatusCode = 200
          $resp.KeepAlive = $false
          $resp.Close()
          $batchDone = $true
          continue
        }

        # 静态资源服务（严格限制在 ProjectDir 目录内防越界读取）
        $rel = [System.Uri]::UnescapeDataString($path.TrimStart("/")) -replace "/", "\"
        $fullPath = [System.IO.Path]::GetFullPath((Join-Path $rootDir $rel))
        if (-not $fullPath.StartsWith($rootDir, [System.StringComparison]::OrdinalIgnoreCase) -or -not (Test-Path -LiteralPath $fullPath -PathType Leaf)) {
          $resp.StatusCode = 404
          $resp.KeepAlive = $false
          $resp.Close()
          continue
        }
        $ext = [System.IO.Path]::GetExtension($fullPath).ToLowerInvariant()
        $resp.ContentType = if ($mimeMap.ContainsKey($ext)) { $mimeMap[$ext] } else { "application/octet-stream" }
        $bytes = [System.IO.File]::ReadAllBytes($fullPath)
        $resp.ContentLength64 = $bytes.Length
        $resp.KeepAlive = $false
        $resp.OutputStream.Write($bytes, 0, $bytes.Length)
        $resp.Close()
      }
    } finally {
      if ($proc -and -not $proc.HasExited) {
        Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
      }
      # 仅清理本次唯一 profileDir 对应的无头浏览器子进程，绝不误触用户个人浏览器
      Get-CimInstance Win32_Process -Filter "Name='chrome.exe' OR Name='msedge.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like "*profile_${runTag}_${batchIdx}*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
      Start-Sleep -Milliseconds 250
      Remove-Item -LiteralPath $profileDir -Recurse -Force -ErrorAction SilentlyContinue
    }

    if ($renderErr) { throw "渲染过程报错：$renderErr" }
    if ($batchIdx -ge $maxBatches) { throw "超过最大批次重试次数（$maxBatches）" }
  }

  Write-Output "ALL_${TotalFrames}_FRAMES_READY -> ENCODING MP4"
  [Console]::Out.Flush()

  $pattern = Join-Path $tmpDir "frame_%05d.jpg"
  $videoOnlyMp4 = Join-Path $tmpDir "video_only.mp4"

  & $ffmpegExe -y -loglevel error -framerate $Fps -i $pattern `
    -vf "scale=in_range=full:out_range=tv,format=yuv420p" `
    -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p -color_range tv -movflags +faststart $videoOnlyMp4
  if ($LASTEXITCODE -ne 0) { throw "FFmpeg 视频编码失败（exit=$LASTEXITCODE）" }

  if ($audioReceived -and (Test-Path -LiteralPath $audioWavPath) -and ((Get-Item -LiteralPath $audioWavPath).Length -gt 44)) {
    & $ffmpegExe -y -loglevel error -i $videoOnlyMp4 -i $audioWavPath `
      -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart $OutputMp4
    if ($LASTEXITCODE -ne 0) { throw "FFmpeg 音画混流失败（exit=$LASTEXITCODE）" }
  } else {
    Copy-Item -LiteralPath $videoOnlyMp4 -Destination $OutputMp4 -Force
  }

  if ($CoverOutPath) {
    $coverParent = Split-Path -Path $CoverOutPath -Parent
    if ($coverParent) { New-Item -ItemType Directory -Path $coverParent -Force | Out-Null }
    $coverSec = [Math]::Round(($TotalFrames / [double]$Fps) * 0.55, 3)
    & $ffmpegExe -y -loglevel error -ss $coverSec -i $OutputMp4 -frames:v 1 -update 1 $CoverOutPath
    if ($LASTEXITCODE -ne 0) { throw "抽取封面关键帧失败（exit=$LASTEXITCODE）" }
  }

  Write-Output "FFPROBE_SUMMARY:"
  & $ffprobeExe -v error -show_entries format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate -of default=noprint_wrappers=1 $OutputMp4
  Write-Output "RENDER_COMPLETED=$OutputMp4"
} finally {
  $listener.Stop()
  $listener.Close()
  Remove-Item -LiteralPath $tmpDir -Recurse -Force -ErrorAction SilentlyContinue
}
