# Agent Rules

- Do not change the Python backend unless the user explicitly asks for it.
- Treat `app_electron/` as the Electron/web presentation layer only.
- Keep UI changes small, reviewable, and easy to test.
- For UI tasks, run Playwright and save screenshots in `app_electron/test-results/`.
- Do not break or redesign the mobile remote API or relay flow.
- Electron/web is the primary desktop UI.
- Do not reintroduce the removed desktop presentation layer unless the user explicitly asks for rollback work.
- Do not migrate backend business logic into Electron components.
- Keep Python business logic separate from Electron/web shell work.
