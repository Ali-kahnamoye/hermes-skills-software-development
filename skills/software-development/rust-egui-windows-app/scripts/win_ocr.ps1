param(
  [Parameter(Mandatory = $true)][string]$Path,
  [string]$OutFile = "$env:TEMP\ocr.json",
  [string]$Language = "en-US"
)
# Windows OCR for UI screenshots without a vision model.
# Emits JSON: {width,height,lines:[{text,words:[{t,x,y,w,h}]}]} in image pixels.
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime]

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq "IAsyncOperation`1"
  })[0]

function Await($WinRtTask, $ResultType) {
  $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
  $netTask = $asTask.Invoke($null, @($WinRtTask))
  $netTask.Wait(-1) | Out-Null
  $netTask.Result
}

$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Path)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])

$lang = [Windows.Globalization.Language]::new($Language)
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
if ($null -eq $engine) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if ($null -eq $engine) { throw "No Windows OCR engine available for $Language" }

$result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$lines = @()
foreach ($line in $result.Lines) {
  $words = @()
  foreach ($w in $line.Words) {
    $words += [pscustomobject]@{
      t = $w.Text
      x = [math]::Round($w.BoundingRect.X, 1)
      y = [math]::Round($w.BoundingRect.Y, 1)
      w = [math]::Round($w.BoundingRect.Width, 1)
      h = [math]::Round($w.BoundingRect.Height, 1)
    }
  }
  $lines += [pscustomobject]@{ text = $line.Text; words = $words }
}
$payload = [pscustomobject]@{
  width = $bitmap.PixelWidth
  height = $bitmap.PixelHeight
  lines = $lines
}
$json = $payload | ConvertTo-Json -Depth 6
# Set-Content -Encoding is unreliable in PS 5.1; write UTF-8 explicitly.
[System.IO.File]::WriteAllText($OutFile, $json, [System.Text.Encoding]::UTF8)
Write-Output ("lines: " + $lines.Count)
