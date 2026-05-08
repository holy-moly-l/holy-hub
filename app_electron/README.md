# Holy Hub Electron Shell

This package contains the primary desktop presentation layer for Holy Hub.

The Electron renderer is UI-only. It talks to Python through the preload bridge and the allowlisted backend bridge in `backend_bridge/`.

## Commands

```powershell
npm.cmd install
npm.cmd run dev
npm.cmd run electron:dev
npm.cmd run build
npm.cmd run test:e2e
npm.cmd run screenshot
```

## Structure

```text
electron/               Electron main and preload
backend_bridge/         Python bridge contracts and runtime bridge
src/components/         Shared layout and UI components
src/pages/              Dashboard, Friday, Music, Profiles, Network, Remote, Lights, Camera, Settings
src/lib/                Bridge client and data prefetch helpers
src/state/              Activity, logs, and toast state
src/styles/globals.css  Holy Hub theme and page-specific visual polish
tests/                  Playwright smoke and screenshot tests
design-references/      Visual references for future UI work
```

## Rules

- Keep business logic out of React components.
- Use `src/lib/bridgeClient.ts` for backend calls.
- Do not expose shell, VPN, Zapret, process kill, or relay actions directly to the renderer.
- Use existing design tokens and components before adding new styles.
- Save screenshots to `test-results/` when changing UI.
