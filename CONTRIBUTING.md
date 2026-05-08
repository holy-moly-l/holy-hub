# Contributing

Holy Hub is a local-control project, so changes should stay small and easy to verify.

## Development Rules

- Keep Electron/web UI work inside `app_electron/`.
- Keep backend business logic in Python modules.
- Do not move system actions into renderer code.
- Do not commit secrets, local settings, models, generated APKs, or build caches.
- Risky actions must remain allowlisted and confirmation-gated.

## Checks

For Electron UI changes:

```powershell
cd app_electron
npm.cmd run build
npm.cmd run test:e2e
npm.cmd run screenshot
```

For Python changes:

```powershell
.\.venv\Scripts\python.exe -m py_compile .\run_electron.py .\app_electron\backend_bridge\bridge.py .\app_electron\backend_bridge\runtime_bridge.py
```

## Pull Request Notes

Please include:

- What changed.
- Why it changed.
- How it was tested.
- Any local setup that reviewers need.
