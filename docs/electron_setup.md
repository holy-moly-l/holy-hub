# Electron Setup

Electron/web is now the primary Holy Hub desktop UI. The Python backend remains the source of business logic, and Electron communicates through the allowlisted bridge in `app_electron/backend_bridge/`.

Installed frontend dependencies:

- Electron
- Vite
- React
- TypeScript
- Playwright
- Tailwind
- lucide-react
- clsx
- class-variance-authority
- eslint
- prettier
- concurrently
- wait-on

Run commands from `app_electron/`:

```powershell
cmd /c npm run dev
cmd /c npm run electron:dev
cmd /c npm run test:e2e
cmd /c npm run screenshot
```

`npm run dev` starts the Vite frontend on `http://127.0.0.1:5173`.

`npm run electron:dev` starts Vite and then opens the Electron shell against the dev server.

`npm run test:e2e` runs the Playwright smoke tests. They open the local frontend, check navigation, confirm safe action behavior, and write screenshots to `app_electron/test-results/`.

From the project root, start the desktop shell with:

```powershell
.\run_assistant.bat
```

or:

```powershell
.\start_holyhub_electron.bat
```

Put Figma exports, design reference screenshots, target screenshots, and app icons in:

```text
app_electron/design-references/
```

Keep Figma exports, design reference screenshots, target screenshots, and app icons in `app_electron/design-references/`.

The current cleanup removes the old desktop presentation layer from the active project. Do not remove Python backend modules, mobile remote, relay, settings, models, or design references as part of Electron UI work.
