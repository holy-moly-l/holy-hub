$projectRoot = Split-Path -Parent $PSScriptRoot
$sdkRoot = Join-Path $projectRoot "tools\android-sdk"
$adb = Join-Path $sdkRoot "platform-tools\adb.exe"
$sdkmanager = Join-Path $sdkRoot "cmdline-tools\latest\bin\sdkmanager.bat"

if (-not (Test-Path -LiteralPath $adb)) {
  throw "adb not found: $adb"
}

if (-not (Test-Path -LiteralPath $sdkmanager)) {
  throw "sdkmanager not found: $sdkmanager"
}

Write-Host "== adb version =="
& $adb version
Write-Host ""
Write-Host "== adb devices =="
& $adb devices
Write-Host ""
Write-Host "== installed sdk packages =="
& $sdkmanager --list_installed
