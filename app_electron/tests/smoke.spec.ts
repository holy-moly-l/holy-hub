import { expect, test, type Page } from '@playwright/test'
import path from 'node:path'

const screens = [
  { nav: 'Главная', heading: 'HOLY HUB', screenshot: 'dashboard.png' },
  { nav: 'Пятница', heading: 'Пятница', screenshot: 'friday.png' },
  { nav: 'Музыка', heading: 'Музыка', screenshot: 'music.png' },
  { nav: 'Профили', heading: 'Профили ПК', screenshot: 'profiles.png' },
  { nav: 'Сеть', heading: 'Сеть', screenshot: 'network.png' },
  { nav: 'Remote', heading: 'Remote', screenshot: 'remote.png' },
  { nav: '\u0421\u0432\u0435\u0442', heading: '\u0421\u0432\u0435\u0442', screenshot: 'lights.png' },
  { nav: 'Камера', heading: 'Камера', screenshot: 'camera.png' },
  { nav: 'Настройки', heading: 'Настройки', screenshot: 'settings.png' },
]

async function hideGlobalOverlays(page: Page) {
  return page.addStyleTag({
    content: '[data-testid="activity-layer"], [data-testid="toast-viewport"] { display: none !important; }',
  })
}

async function gotoScreen(page: Page, nav: string, heading: string) {
  const sidebar = page.getByRole('navigation', { name: 'Основные разделы' })
  const navButton = sidebar.getByRole('button', { exact: true, name: nav })
  if (nav !== 'Главная') {
    await navButton.click()
  }
  await expect(navButton).toHaveAttribute('aria-current', 'page')
  await expect(page.getByRole('heading', { exact: true, name: heading })).toBeVisible()
}

async function installMockBridge(page: Page) {
  await page.addInitScript(() => {
    const calls: Array<{ method: string; payload?: Record<string, unknown> }> = []
    const ok = <T,>(method: string, data: T) => ({
      ok: true,
      data,
      error: null,
      meta: { method, bridgeVersion: 'playwright-mock', timestamp: Date.now() / 1000 },
    })

    window.holyHubBridge = {
      call: async (method: string, payload?: Record<string, unknown>) => {
        calls.push({ method, payload })
        if (method === 'app.getAppStatus') {
          return ok(method, {
            name: 'Holy Hub',
            status: 'ok',
            projectRoot: 'mock',
            python: 'mock',
            platform: 'playwright',
            bridgeUptimeSeconds: 1,
          })
        }
        if (method === 'app.getActivity') {
          return ok(method, { items: [] })
        }
        if (method === 'app.getSystemStats') {
          return ok(method, {
            disk: { usedPercent: 12 },
            memory: { memoryPercent: 34 },
            pcLoad: { ok: true, data: { cpu_percent: 5, gpu_percent: 0 }, error: null },
          })
        }
        if (method === 'hub.getReadyModules' || method === 'hub.getModules') {
          return ok(method, [])
        }
        if (method === 'assistant.getSettings') {
          return ok(method, {
            ai_provider: 'openai',
            openai_model: 'mock-model',
            openai_api_key: '***',
            ollama_base_url: 'http://localhost:11434',
            tts_provider: 'system',
            tts_voice_id: 'mock.voice',
            tts_rate: 150,
            tts_volume: 0.92,
          })
        }
        if (method === 'assistant.getOptions') {
          return ok(method, {
            aiProviders: [
              { label: 'OpenAI', value: 'openai' },
              { label: 'Ollama', value: 'ollama' },
            ],
            ttsProviders: [
              { label: 'System', value: 'system' },
              { label: 'Edge TTS', value: 'edge-tts' },
            ],
            ttsVoices: [
              { label: 'System - Mock Voice', value: 'mock.voice', provider: 'system' },
              { label: 'Edge TTS - Svetlana Neural', value: 'edge-tts:ru-RU-SvetlanaNeural', provider: 'edge-tts' },
            ],
            voskModels: [{ label: 'vosk-model-small-ru-0.22', value: 'C:/models/vosk-model-small-ru-0.22' }],
            microphones: [{ label: '0: Mock Microphone', value: '0' }],
            limits: {
              ttsRate: { min: 120, max: 190, step: 1 },
              ttsVolume: { min: 20, max: 100, step: 1 },
            },
          })
        }
        if (method === 'assistant.getStatus') {
          return ok(method, {
            ready: true,
            listening: false,
            ai: { provider: 'openai', enabled: true },
          })
        }
        if (method === 'music.getStatus') {
          return ok(method, {
            ready: true,
            state: 'stopped',
            currentTrack: null,
            positionMs: 0,
            durationMs: 0,
            library: { ok: true, data: { roots: ['C:/Music'], audioFileCount: 2 }, error: null },
          })
        }
        if (method === 'profiles.getStatus') {
          return ok(method, {
            pcLoad: { ok: true, data: { cpu_percent: 8, gpu_percent: 0 }, error: null },
            workApps: { ok: true, data: [], error: null },
            steamGames: { ok: true, data: [], error: null },
            activeProfile: null,
          })
        }
        if (method === 'network.getStatus') {
          return ok(method, {
            vpn: { ok: true, data: { root: null, v2rayn_running: false }, error: null },
            zapret: { ok: true, data: { root: null, process_running: false }, error: null },
          })
        }
        if (method === 'remote.getStatus') {
          return ok(method, {
            mobileServer: { running: false, port: 8765, localUrl: 'http://127.0.0.1:8765' },
            cloudflareTunnel: { running: false },
            githubMobileLink: { configured: false },
            vpsRelay: { running: false, defaultServerUrl: 'https://relay.example.test' },
          })
        }
        if (method.startsWith('smartLights.')) {
          return ok(method, {
            configured: true,
            endpoint: 'https://openapi.tuyaeu.com',
            deviceCount: 3,
            sensorCount: 1,
            devices: [
              { id: 'lamp-1', name: 'Desk lamp', online: true, power: true, brightness: 72, temperature: 45 },
              { id: 'lamp-2', name: 'Room lamp', online: true, power: false, brightness: 35, temperature: 60 },
              { id: 'lamp-3', name: 'Accent lamp', online: true, power: true, brightness: 90, temperature: 30 },
            ],
            sensors: [{ id: 'sensor-1', name: 'Климат в комнате', online: true, temperature: 29.2, humidity: 50, battery: 100, unit: '°C' }],
            error: '',
          })
        }
        if (method.startsWith('camera.')) {
          return ok(method, {
            enabled: false,
            running: false,
            cameraStatus: 'disabled',
            frameWidth: 0,
            frameHeight: 0,
            captureFps: 0,
            processingFps: 0,
            hands: [],
            lastGesture: '',
            lastAction: null,
            cooldownRemainingMs: 0,
            confidence: 0,
            error: '',
            config: {
              cameraIndex: 0,
              enabledActions: false,
              cooldownMs: 1000,
              sensitivity: 0.16,
              dragSensitivity: 2.8,
              twoFingerHoldMs: 500,
              protectSelfWindow: true,
            },
            windowDrag: {
              active: false,
              holdMs: 0,
              neededHoldMs: 500,
              dx: 0,
              dy: 0,
              activeWindowTitle: '',
            },
            faceTracking: {
              enabled: false,
              status: 'disabled',
              faceVisible: false,
              gazeZone: 'unknown',
              secondsSinceFaceSeen: null,
            },
            gestureControl: {
              volumeCircleEnabled: true,
              monitorSleepEnabled: false,
              gazeFocusEnabled: false,
            },
          })
        }
        return ok(method, { implemented: false, reason: 'playwright stub' })
      },
      __activityWrapped: false,
    }
    ;(window as typeof window & { __holyHubBridgeCalls: typeof calls }).__holyHubBridgeCalls = calls
  })
}

test('app starts and renders the web shell', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { exact: true, name: 'HOLY HUB' })).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Основные разделы' })).toBeVisible()
  await expect(page.getByRole('button', { exact: true, name: 'Главная' })).toBeVisible()
})

test('navigation opens every main screen', async ({ page }) => {
  await page.goto('/')
  await hideGlobalOverlays(page)

  for (const screen of screens) {
    await gotoScreen(page, screen.nav, screen.heading)
  }
})

test('backend connection shows online state when health responds', async ({ page }) => {
  await installMockBridge(page)
  await page.goto('/')

  await expect(page.getByText('Система активна')).toBeVisible()
  const calls = await page.evaluate(() => (window as typeof window & { __holyHubBridgeCalls?: Array<{ method: string }> }).__holyHubBridgeCalls ?? [])
  expect(calls.some((call) => call.method === 'app.getAppStatus')).toBe(true)
})

test('backend connection shows offline state when bridge is unavailable', async ({ page }) => {
  await page.goto('/')

  await expect(page.getByText('Система offline')).toBeVisible()
  await expect(page.getByRole('button', { exact: true, name: 'Reconnect' })).not.toBeVisible()
  await page.getByText('Activity & logs').click()
  await expect(page.getByRole('button', { exact: true, name: 'Reconnect' })).toBeVisible()
})

test('risky actions require confirmation and do not expose shell access', async ({ page }) => {
  await page.goto('/')
  await hideGlobalOverlays(page)

  await page.getByRole('button', { exact: true, name: 'Сеть' }).click()
  const dialogMessages: string[] = []
  page.once('dialog', async (dialog) => {
    dialogMessages.push(dialog.message())
    await dialog.dismiss()
  })
  await page.getByRole('button', { exact: true, name: 'Disable VPN' }).click({ force: true })
  await expect.poll(() => dialogMessages.length).toBe(1)
  expect(dialogMessages[0]).toContain('Отключить VPN')

  await page.getByRole('button', { exact: true, name: 'Remote' }).click()
  page.once('dialog', async (dialog) => {
    dialogMessages.push(dialog.message())
    await dialog.dismiss()
  })
  await page.getByRole('button', { exact: true, name: 'Start tunnel' }).click({ force: true })
  await expect.poll(() => dialogMessages.length).toBe(2)
  expect(dialogMessages[1]).toContain('Cloudflare Tunnel')

  const rendererExposure = await page.evaluate(() => ({
    hasRequire: typeof (window as typeof window & { require?: unknown }).require !== 'undefined',
    hasProcess: typeof (window as typeof window & { process?: unknown }).process !== 'undefined',
  }))
  expect(rendererExposure).toEqual({ hasRequire: false, hasProcess: false })
})

test('screenshots are captured for every main screen', async ({ page }) => {
  await installMockBridge(page)
  await page.goto('/')
  const cleanPageScreenshots = await hideGlobalOverlays(page)

  for (const screen of screens) {
    await gotoScreen(page, screen.nav, screen.heading)
    await page.screenshot({
      path: path.join('test-results', screen.screenshot),
      fullPage: false,
    })
  }

  await cleanPageScreenshots.evaluate((element) => element.remove())
  await expect(page.getByText('Activity & logs')).toBeVisible()
  await page.getByText('Activity & logs').click()
  await expect(page.getByText('Activity feed')).toBeVisible()
  await expect(page.getByText('Log panel')).toBeVisible()
  await page.screenshot({
    path: path.join('test-results', 'activity-layer-screen.png'),
    fullPage: false,
  })
})

test('dashboard scales cleanly at 1080p and 1440p', async ({ page }) => {
  await installMockBridge(page)
  for (const viewport of [
    { width: 1920, height: 1080, screenshot: 'main-screen-1080p.png' },
    { width: 2560, height: 1440, screenshot: 'main-screen-1440p.png' },
  ]) {
    await page.setViewportSize({ width: viewport.width, height: viewport.height })
    await page.goto('/')
    await hideGlobalOverlays(page)
    await expect(page.getByRole('heading', { exact: true, name: 'HOLY HUB' })).toBeVisible()
    await expect(page.getByText('Система активна')).toBeVisible()

    const overflow = await page.evaluate(() => ({
      horizontal: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
      vertical: document.documentElement.scrollHeight > document.documentElement.clientHeight + 1,
    }))
    expect(overflow, `Dashboard overflows at ${viewport.width}x${viewport.height}`).toEqual({
      horizontal: false,
      vertical: false,
    })

    await page.screenshot({
      path: path.join('test-results', viewport.screenshot),
      fullPage: false,
    })
  }
})

test('core screens do not overflow horizontally at desktop breakpoints', async ({ page }) => {
  for (const viewport of [
    { width: 1100, height: 720 },
    { width: 1440, height: 900 },
    { width: 1920, height: 1080 },
    { width: 2560, height: 1440 },
  ]) {
    await page.setViewportSize(viewport)
    await page.goto('/')
    await hideGlobalOverlays(page)

    for (const screen of screens) {
      await gotoScreen(page, screen.nav, screen.heading)
      const hasHorizontalOverflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1)
      expect(hasHorizontalOverflow, `${screen.nav} overflows horizontally at ${viewport.width}x${viewport.height}`).toBe(false)
    }
  }
})
