# Holy Hub

[![Windows](https://img.shields.io/badge/platform-Windows-111111?style=for-the-badge&labelColor=0b0b0a)](#)
[![Electron](https://img.shields.io/badge/ui-Electron%20%2B%20React-f06a61?style=for-the-badge&labelColor=0b0b0a)](app_electron/)
[![Python](https://img.shields.io/badge/backend-Python-ead0a3?style=for-the-badge&labelColor=0b0b0a)](#)
[![Playwright](https://img.shields.io/badge/tests-Playwright-7fba7a?style=for-the-badge&labelColor=0b0b0a)](app_electron/tests/)

Holy Hub is a local Windows control center with an Electron desktop UI and a Python backend. It brings together Friday voice assistant, local music control, PC profiles, VPN/Zapret status, mobile remote access, SmartLife lights, camera gestures, system stats, and a safe bridge between UI and system actions.

![Holy Hub dashboard](docs/screenshots/01_main.png)

## What It Does

- **Electron desktop shell**: dark Holy Hub interface with dashboard, modules, activity, logs, and settings.
- **Friday assistant**: text and microphone commands with OpenAI/Ollama support and selectable TTS providers.
- **Music hub**: local library, playback controls, downloads/search adapters, output device state, and visualizer UI.
- **PC profiles**: work/game modes, work apps, Steam games, and system load preview.
- **Network panel**: V2RayN, Zapret, tunnel state, and guarded actions.
- **Remote access**: local mobile server, Cloudflare tunnel, GitHub mobile link, and VPS relay status.
- **SmartLife**: grouped bulbs, colors, scenes, and climate sensor preview.
- **Camera control**: webcam hand/face tracking foundation for safe window control gestures.

## Architecture

```mermaid
flowchart LR
  UI["Electron / React UI"] --> Bridge["Allowlisted bridge"]
  Bridge --> Runtime["Python runtime bridge"]
  Runtime --> Assistant["Friday assistant"]
  Runtime --> Music["Music manager"]
  Runtime --> Profiles["PC profiles"]
  Runtime --> Network["VPN / Zapret adapters"]
  Runtime --> Remote["Mobile / tunnel / relay"]
  Runtime --> SmartLife["SmartLife manager"]
  Runtime --> Camera["Camera gestures"]
```

The renderer never calls shell commands directly. Every sensitive action goes through the Electron preload allowlist and Python adapters.

## Quick Start

From the project root:

```powershell
.\run_assistant.bat
```

Equivalent launchers:

```powershell
.\start_holyhub_electron.bat
.\.venv\Scripts\python.exe .\run_electron.py
```

The launcher starts the Python bridge, starts the Electron shell, and stops child processes when the app exits.

## Development

Install Python dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Run Electron development commands:

```powershell
cd app_electron
npm.cmd install
npm.cmd run dev
npm.cmd run electron:dev
```

Build and test:

```powershell
cd app_electron
npm.cmd run build
npm.cmd run test:e2e
npm.cmd run screenshot
```

Screenshots are saved to:

```text
app_electron/test-results/
```

## Project Layout

```text
app_electron/                 Electron, React, TypeScript presentation layer
app_electron/backend_bridge/  Allowlisted Electron-to-Python bridge
assistant.py                  Friday assistant runtime and command handling
music_player_manager.py       Music backend logic
pc_profiles_manager.py        Work/game profile backend logic
smart_lights_manager.py       SmartLife integration
camera_gesture_manager.py     Camera gesture runtime
window_manager.py             Safe Windows window helpers
v2rayn_manager.py             V2RayN backend adapter
zapret_manager.py             Zapret backend adapter
mobile_music_server.py        Mobile remote server
relay_server.py               Local relay server
run_electron.py               Main desktop launcher
docs/                         Setup notes and screenshots
mobile_android/               Android remote app
```

## Configuration

Keep real secrets out of Git. Local settings live in `assistant_settings.json`, which is ignored by Git.

Useful environment variables:

```text
HOLY_HUB_PYTHON
VITE_DEV_SERVER_URL
HOLY_HUB_BRIDGE_MODE
OPENAI_API_KEY
OPENAI_MODEL
OPENAI_BASE_URL
OLLAMA_MODEL
OLLAMA_BASE_URL
YOUTUBE_API_KEY
GITHUB_TOKEN / GH_TOKEN
```

Use `.env.example` as the public template for shareable values.

## Safety Model

- Renderer code is presentation only.
- Dangerous actions are backend guarded and allowlisted.
- VPN, Zapret, process cleanup, relay, and tunnel operations require explicit user intent.
- Secrets must be masked in UI and must not be stored in frontend localStorage.
- Generated builds, models, logs, local settings, and device caches are ignored.

## GitHub Checks

The repository includes workflows for:

- Android remote APK build.
- Electron UI build and smoke screenshots.

The Electron workflow is intentionally UI-focused and should not mutate the Windows host or run dangerous system actions.

## Repository Notes

Holy Hub is a personal local-control project. Some modules depend on Windows APIs, local devices, and private configuration, so a clean clone may need local setup before every feature is available.

Recommended contribution style:

- Keep UI changes inside `app_electron/`.
- Keep business logic in Python backend modules.
- Keep changes small and reviewable.
- Run build/smoke checks before publishing.
