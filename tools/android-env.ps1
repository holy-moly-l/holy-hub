$projectRoot = Split-Path -Parent $PSScriptRoot
$sdkRoot = Join-Path $projectRoot "tools\android-sdk"
$platformTools = Join-Path $sdkRoot "platform-tools"
$cmdlineTools = Join-Path $sdkRoot "cmdline-tools\latest\bin"
$adb = Join-Path $platformTools "adb.exe"
$sdkmanager = Join-Path $cmdlineTools "sdkmanager.bat"

if (-not (Test-Path -LiteralPath $sdkRoot)) {
  throw "Android SDK not found: $sdkRoot"
}

$env:ANDROID_SDK_ROOT = $sdkRoot
$env:ANDROID_HOME = $sdkRoot

$paths = @($platformTools, $cmdlineTools)
foreach ($pathEntry in $paths) {
  if ($env:Path -notlike "*$pathEntry*") {
    $env:Path = "$pathEntry;$env:Path"
  }
}

Write-Host "ANDROID_SDK_ROOT=$env:ANDROID_SDK_ROOT"
Write-Host "ANDROID_HOME=$env:ANDROID_HOME"
Write-Host ""
& $adb version
Write-Host ""
& $sdkmanager --list_installed
