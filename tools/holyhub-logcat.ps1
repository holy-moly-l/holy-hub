$projectRoot = Split-Path -Parent $PSScriptRoot
$adb = Join-Path $projectRoot "tools\android-sdk\platform-tools\adb.exe"

if (-not (Test-Path -LiteralPath $adb)) {
  throw "adb not found: $adb"
}

& $adb logcat -c
& $adb logcat | Select-String -Pattern "holyhub|AndroidRuntime|System.err|crash|Exception"
