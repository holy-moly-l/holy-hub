param(
  [string]$Apk = "$PSScriptRoot\..\HolyHubRemote-online-friday-voice.apk"
)

$projectRoot = Split-Path -Parent $PSScriptRoot
$adb = Join-Path $projectRoot "tools\android-sdk\platform-tools\adb.exe"
$apkPath = [System.IO.Path]::GetFullPath($Apk)

if (-not (Test-Path -LiteralPath $adb)) {
  throw "adb not found: $adb"
}

if (-not (Test-Path -LiteralPath $apkPath)) {
  throw "APK not found: $apkPath"
}

Write-Host "ADB: $adb"
Write-Host "APK: $apkPath"
Write-Host ""
& $adb devices
Write-Host ""
& $adb install -r $apkPath
