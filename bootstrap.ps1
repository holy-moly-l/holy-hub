$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPath = Join-Path $projectRoot '.venv'
$pythonExe = Join-Path $venvPath 'Scripts\python.exe'
$requirements = Join-Path $projectRoot 'requirements.txt'
$depsStamp = Join-Path $venvPath '.deps_installed'
$appElectronDir = Join-Path $projectRoot 'app_electron'
$nodeModulesDir = Join-Path $appElectronDir 'node_modules'
$modelRoot = Join-Path $projectRoot 'models'
$modelDir = Join-Path $modelRoot 'vosk-model-small-ru-0.22'
$modelZip = Join-Path $modelRoot 'vosk-model-small-ru-0.22.zip'
$modelUrl = 'https://alphacephei.com/vosk/models/vosk-model-small-ru-0.22.zip'

function Write-Step([string]$text) {
    Write-Host "[setup] $text"
}

function Try-RunVenvCreate {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        & py -3 -m venv $venvPath
        if (Test-Path $pythonExe) { return $true }
    }

    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        & python -m venv $venvPath
        if (Test-Path $pythonExe) { return $true }
    }

    return $false
}

if (-not (Test-Path $venvPath)) {
    Write-Step 'Создаю локальное окружение Python (.venv)...'
    if (-not (Try-RunVenvCreate)) {
        $winget = Get-Command winget -ErrorAction SilentlyContinue
        if (-not $winget) {
            throw 'Python не найден и winget недоступен. Установите Python 3.11+ один раз и запустите снова.'
        }

        Write-Step 'Python не найден. Устанавливаю Python 3.11 через winget...'
        & winget install -e --id Python.Python.3.11 --accept-package-agreements --accept-source-agreements --silent

        if (-not (Try-RunVenvCreate)) {
            throw 'Не удалось создать окружение после установки Python. Запустите run_assistant.bat повторно.'
        }
    }
}

if (-not (Test-Path $pythonExe)) {
    throw 'Файл Python в .venv не найден. Удалите .venv и запустите снова.'
}

$needDepsInstall = $true
if (Test-Path $depsStamp) {
    $needDepsInstall = (Get-Item $requirements).LastWriteTimeUtc -gt (Get-Item $depsStamp).LastWriteTimeUtc
}

if ($needDepsInstall) {
    Write-Step 'Устанавливаю зависимости...'
    & $pythonExe -m pip install --upgrade pip
    & $pythonExe -m pip install -r $requirements
    Set-Content -Path $depsStamp -Encoding ASCII -Value ((Get-Date).ToString('s'))
}

if (-not (Test-Path $modelDir)) {
    Write-Step 'Скачиваю русскую модель распознавания (Vosk)...'
    New-Item -ItemType Directory -Path $modelRoot -Force | Out-Null
    Invoke-WebRequest -Uri $modelUrl -OutFile $modelZip
    Write-Step 'Распаковываю модель...'
    Expand-Archive -Path $modelZip -DestinationPath $modelRoot -Force
    Remove-Item -Path $modelZip -Force
}

if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue) -and -not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw 'Node.js/npm не найден. Установите Node.js LTS вручную и запустите снова.'
}

if (-not (Test-Path $nodeModulesDir)) {
    Write-Step 'Устанавливаю Electron/Web зависимости...'
    Push-Location $appElectronDir
    try {
        npm install
    } finally {
        Pop-Location
    }
}

Write-Step 'Запускаю Holy Hub Electron...'
& $pythonExe (Join-Path $projectRoot 'run_electron.py')
