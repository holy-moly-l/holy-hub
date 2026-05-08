import { app, BrowserWindow, ipcMain, session, shell } from 'electron'
import { spawn, type ChildProcessWithoutNullStreams } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const devServerUrl = process.env.VITE_DEV_SERVER_URL
const bridgeScript = path.join(__dirname, '..', '..', 'backend_bridge', 'bridge.py')
const runtimeBridgeScript = path.join(__dirname, '..', '..', 'backend_bridge', 'runtime_bridge.py')
const bridgeTimeoutMs = 15000
const projectRoot = path.join(__dirname, '..', '..')

const allowedBridgeMethods = new Set([
  'app.getAppStatus',
  'app.getActivity',
  'app.getSystemStats',
  'hub.getModules',
  'hub.getReadyModules',
  'assistant.getStatus',
  'assistant.getRuntimeStatus',
  'assistant.getSettings',
  'assistant.getOptions',
  'assistant.startListening',
  'assistant.stopListening',
  'assistant.toggleListening',
  'assistant.sendTextCommand',
  'assistant.updateSettings',
  'music.getStatus',
  'music.getLibrary',
  'music.playTrack',
  'music.pauseResume',
  'music.nextTrack',
  'music.previousTrack',
  'music.seek',
  'music.setVolume',
  'music.setOutputDevice',
  'music.searchOnline',
  'music.downloadOnline',
  'profiles.getStatus',
  'profiles.getWorkApps',
  'profiles.getSteamGames',
  'profiles.launchWorkApp',
  'profiles.launchSteamGame',
  'profiles.activateWorkProfile',
  'profiles.activateGameProfile',
  'network.getStatus',
  'network.getVpnRoutes',
  'network.startV2rayN',
  'network.enableVpn',
  'network.disableVpn',
  'network.getZapretStrategies',
  'network.installZapretStrategy',
  'network.removeZapretServices',
  'remote.getStatus',
  'remote.startMobileServer',
  'remote.stopMobileServer',
  'remote.startCloudflareTunnel',
  'remote.stopCloudflareTunnel',
  'remote.publishGitHubMobileLink',
  'remote.startVpsRelay',
  'remote.stopVpsRelay',
  'camera.start',
  'camera.stop',
  'camera.stopDrag',
  'camera.getStatus',
  'camera.updateConfig',
  'smartLights.getStatus',
  'smartLights.setPower',
  'smartLights.setBrightness',
  'smartLights.setTemperature',
  'smartLights.setColor',
  'smartLights.setMode',
  'smartLights.setScene',
  'smartLights.setAllPower',
  'smartLights.setAllBrightness',
  'smartLights.setAllTemperature',
  'smartLights.setAllColor',
  'smartLights.setAllMode',
  'smartLights.setAllScene',
])

const runtimeBridgeMethods = new Set([
  'assistant.getRuntimeStatus',
  'assistant.startListening',
  'assistant.stopListening',
  'assistant.toggleListening',
  'assistant.sendTextCommand',
  'music.getStatus',
  'music.getLibrary',
  'music.playTrack',
  'music.pauseResume',
  'music.nextTrack',
  'music.previousTrack',
  'music.seek',
  'music.setVolume',
  'music.setOutputDevice',
  'remote.getStatus',
  'remote.startMobileServer',
  'remote.stopMobileServer',
  'remote.startCloudflareTunnel',
  'remote.stopCloudflareTunnel',
  'remote.publishGitHubMobileLink',
  'remote.startVpsRelay',
  'remote.stopVpsRelay',
  'camera.start',
  'camera.stop',
  'camera.stopDrag',
  'camera.getStatus',
  'camera.updateConfig',
  'smartLights.getStatus',
  'smartLights.setPower',
  'smartLights.setBrightness',
  'smartLights.setTemperature',
  'smartLights.setColor',
  'smartLights.setMode',
  'smartLights.setScene',
  'smartLights.setAllPower',
  'smartLights.setAllBrightness',
  'smartLights.setAllTemperature',
  'smartLights.setAllColor',
  'smartLights.setAllMode',
  'smartLights.setAllScene',
])

const oneShotBridgeMethods = new Set([
  'music.searchOnline',
  'music.downloadOnline',
])

type BridgeEnvelope = {
  ok: boolean
  data: unknown
  error: null | {
    code: string
    message: string
    details?: unknown
  }
  meta?: Record<string, unknown>
}

type PendingBridgeCall = {
  method: string
  resolve: (response: BridgeEnvelope) => void
  timeout: NodeJS.Timeout
}

let runtimeBridge: ChildProcessWithoutNullStreams | null = null
let runtimeStdout = ''
let runtimeRequestId = 1
const pendingRuntimeCalls = new Map<number, PendingBridgeCall>()
let readBridge: ChildProcessWithoutNullStreams | null = null
let readStdout = ''
let readRequestId = 1
const pendingReadCalls = new Map<number, PendingBridgeCall>()

function resolvePythonExecutable() {
  if (process.env.HOLY_HUB_PYTHON) {
    return process.env.HOLY_HUB_PYTHON
  }

  const venvPython = path.join(projectRoot, '.venv', 'Scripts', 'python.exe')
  if (fs.existsSync(venvPython)) {
    return venvPython
  }

  return 'python'
}

function bridgeError(code: string, message: string, method: string, details?: unknown): BridgeEnvelope {
  return {
    ok: false,
    data: null,
    error: { code, message, details },
    meta: {
      method,
      timestamp: Date.now() / 1000,
      bridgeVersion: 'electron-wrapper-0.1.0',
    },
  }
}

function timeoutForMethod(method: string) {
  if (method === 'assistant.sendTextCommand') {
    return 120000
  }
  if (method === 'remote.startCloudflareTunnel') {
    return 95000
  }
  if (method === 'music.downloadOnline') {
    return 90000
  }
  if (method === 'camera.start') {
    return 30000
  }
  if (
    method.startsWith('network.') ||
    method.startsWith('profiles.') ||
    method === 'remote.publishGitHubMobileLink' ||
    method === 'remote.startVpsRelay'
  ) {
    return 30000
  }
  return bridgeTimeoutMs
}

function rejectPendingRuntimeCalls(error: BridgeEnvelope) {
  for (const [id, pending] of pendingRuntimeCalls) {
    clearTimeout(pending.timeout)
    pending.resolve({ ...error, meta: { ...(error.meta ?? {}), method: pending.method } })
    pendingRuntimeCalls.delete(id)
  }
}

function stopRuntimeBridge() {
  if (!runtimeBridge) {
    return
  }
  const child = runtimeBridge
  runtimeBridge = null
  child.kill()
}

function handleBridgeLine(line: string, pendingCalls: Map<number, PendingBridgeCall>) {
  if (!line.trim()) {
    return
  }
  let payload: { id?: number; response?: BridgeEnvelope }
  try {
    payload = JSON.parse(line) as { id?: number; response?: BridgeEnvelope }
  } catch {
    return
  }
  if (typeof payload.id !== 'number') {
    return
  }
  const pending = pendingCalls.get(payload.id)
  if (!pending) {
    return
  }
  clearTimeout(pending.timeout)
  pendingCalls.delete(payload.id)
  pending.resolve(payload.response ?? bridgeError('BRIDGE_BAD_JSON', 'Runtime bridge returned an empty response.', pending.method))
}

function handleRuntimeLine(line: string) {
  handleBridgeLine(line, pendingRuntimeCalls)
}

function handleReadLine(line: string) {
  handleBridgeLine(line, pendingReadCalls)
}

function startRuntimeBridge() {
  if (runtimeBridge && runtimeBridge.exitCode === null && !runtimeBridge.killed) {
    return runtimeBridge
  }

  const python = resolvePythonExecutable()
  runtimeBridge = spawn(python, [runtimeBridgeScript], {
    cwd: projectRoot,
    windowsHide: true,
    stdio: ['pipe', 'pipe', 'pipe'],
    env: {
      ...process.env,
      PYTHONIOENCODING: 'utf-8',
    },
  })
  runtimeStdout = ''

  runtimeBridge.stdout.on('data', (chunk: Buffer) => {
    runtimeStdout += chunk.toString('utf8')
    const lines = runtimeStdout.split(/\r?\n/)
    runtimeStdout = lines.pop() ?? ''
    for (const line of lines) {
      handleRuntimeLine(line)
    }
  })

  runtimeBridge.stderr.on('data', (chunk: Buffer) => {
    console.error(`[holy-hub-runtime] ${chunk.toString('utf8').trim()}`)
  })

  runtimeBridge.on('error', (error) => {
    rejectPendingRuntimeCalls(bridgeError('BRIDGE_SPAWN_FAILED', error.message, 'runtime'))
  })

  runtimeBridge.on('close', () => {
    runtimeBridge = null
    rejectPendingRuntimeCalls(bridgeError('BRIDGE_CLOSED', 'Runtime bridge process exited.', 'runtime'))
  })

  return runtimeBridge
}

function callRuntimeBridge(method: string, payload: Record<string, unknown> = {}): Promise<BridgeEnvelope> {
  return new Promise((resolve) => {
    const child = startRuntimeBridge()
    const id = runtimeRequestId++
    const timeout = setTimeout(() => {
      pendingRuntimeCalls.delete(id)
      resolve(bridgeError('BRIDGE_TIMEOUT', `Bridge method '${method}' timed out.`, method))
    }, timeoutForMethod(method))
    pendingRuntimeCalls.set(id, { method, resolve, timeout })
    child.stdin.write(`${JSON.stringify({ id, method, payload })}\n`, 'utf8')
  })
}

function rejectPendingReadCalls(error: BridgeEnvelope) {
  for (const [id, pending] of pendingReadCalls) {
    clearTimeout(pending.timeout)
    pending.resolve({ ...error, meta: { ...(error.meta ?? {}), method: pending.method } })
    pendingReadCalls.delete(id)
  }
}

function stopReadBridge() {
  if (!readBridge) {
    return
  }
  const child = readBridge
  readBridge = null
  child.kill()
}

function startReadBridge() {
  if (readBridge && readBridge.exitCode === null && !readBridge.killed) {
    return readBridge
  }

  const python = resolvePythonExecutable()
  readBridge = spawn(python, [runtimeBridgeScript], {
    cwd: projectRoot,
    windowsHide: true,
    stdio: ['pipe', 'pipe', 'pipe'],
    env: {
      ...process.env,
      HOLY_HUB_BRIDGE_ROLE: 'read',
      PYTHONIOENCODING: 'utf-8',
    },
  })
  readStdout = ''

  readBridge.stdout.on('data', (chunk: Buffer) => {
    readStdout += chunk.toString('utf8')
    const lines = readStdout.split(/\r?\n/)
    readStdout = lines.pop() ?? ''
    for (const line of lines) {
      handleReadLine(line)
    }
  })

  readBridge.stderr.on('data', (chunk: Buffer) => {
    console.error(`[holy-hub-read] ${chunk.toString('utf8').trim()}`)
  })

  readBridge.on('error', (error) => {
    rejectPendingReadCalls(bridgeError('BRIDGE_SPAWN_FAILED', error.message, 'read'))
  })

  readBridge.on('close', () => {
    readBridge = null
    rejectPendingReadCalls(bridgeError('BRIDGE_CLOSED', 'Read bridge process exited.', 'read'))
  })

  return readBridge
}

function callReadBridge(method: string, payload: Record<string, unknown> = {}): Promise<BridgeEnvelope> {
  return new Promise((resolve) => {
    const child = startReadBridge()
    const id = readRequestId++
    const timeout = setTimeout(() => {
      pendingReadCalls.delete(id)
      resolve(bridgeError('BRIDGE_TIMEOUT', `Bridge method '${method}' timed out.`, method))
    }, timeoutForMethod(method))
    pendingReadCalls.set(id, { method, resolve, timeout })
    child.stdin.write(`${JSON.stringify({ id, method, payload })}\n`, 'utf8')
  })
}

function callOneShotBridge(method: string, payload: Record<string, unknown> = {}): Promise<BridgeEnvelope> {
  return new Promise((resolve) => {
    const python = resolvePythonExecutable()
    const child = spawn(python, [bridgeScript, method, JSON.stringify(payload)], {
      cwd: projectRoot,
      windowsHide: true,
      stdio: ['ignore', 'pipe', 'pipe'],
      env: {
        ...process.env,
        PYTHONIOENCODING: 'utf-8',
      },
    })

    let stdout = ''
    let stderr = ''
    let settled = false
    const timeout = setTimeout(() => {
      settled = true
      child.kill()
      resolve(bridgeError('BRIDGE_TIMEOUT', `Bridge method '${method}' timed out.`, method))
    }, timeoutForMethod(method))

    child.stdout.on('data', (chunk: Buffer) => {
      stdout += chunk.toString('utf8')
    })
    child.stderr.on('data', (chunk: Buffer) => {
      stderr += chunk.toString('utf8')
    })
    child.on('error', (error) => {
      if (settled) {
        return
      }
      settled = true
      clearTimeout(timeout)
      resolve(bridgeError('BRIDGE_SPAWN_FAILED', error.message, method))
    })
    child.on('close', () => {
      if (settled) {
        return
      }
      settled = true
      clearTimeout(timeout)
      try {
        resolve(JSON.parse(stdout.trim()) as BridgeEnvelope)
      } catch (error) {
        resolve(
          bridgeError('BRIDGE_BAD_JSON', 'Python bridge returned invalid JSON.', method, {
            stdout,
            stderr,
            parseError: error instanceof Error ? error.message : String(error),
          }),
        )
      }
    })
  })
}

function callPythonBridge(method: string, payload: Record<string, unknown> = {}): Promise<BridgeEnvelope> {
  if (!allowedBridgeMethods.has(method)) {
    return Promise.resolve(
      bridgeError('METHOD_NOT_ALLOWED', `Bridge method '${method}' is not exposed to Electron.`, method),
    )
  }

  if (process.env.HOLY_HUB_BRIDGE_MODE === 'oneshot') {
    return callOneShotBridge(method, payload)
  }

  if (runtimeBridgeMethods.has(method)) {
    return callRuntimeBridge(method, payload)
  }
  if (oneShotBridgeMethods.has(method)) {
    return callOneShotBridge(method, payload)
  }
  return callReadBridge(method, payload)
}

function isTrustedRendererOrigin(origin: string) {
  if (!origin) {
    return false
  }
  return origin.startsWith('http://127.0.0.1:5173') || origin.startsWith('file://')
}

function installMediaPermissions() {
  const defaultSession = session.defaultSession
  const mediaPermissions = new Set(['media', 'microphone', 'audioCapture'])

  defaultSession.setPermissionCheckHandler((_webContents, permission, requestingOrigin) => {
    if (mediaPermissions.has(String(permission)) && isTrustedRendererOrigin(requestingOrigin)) {
      return true
    }
    return false
  })

  defaultSession.setPermissionRequestHandler((_webContents, permission, callback, details) => {
    const origin = details.requestingUrl || ''
    if (mediaPermissions.has(String(permission)) && isTrustedRendererOrigin(origin)) {
      callback(true)
      return
    }
    callback(false)
  })
}

function createWindow() {
  const window = new BrowserWindow({
    width: 1920,
    height: 1080,
    minWidth: 1100,
    minHeight: 720,
    backgroundColor: '#111111',
    title: 'Holy Hub',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
    },
  })

  window.webContents.setWindowOpenHandler(({ url }) => {
    void shell.openExternal(url)
    return { action: 'deny' }
  })

  if (devServerUrl) {
    void window.loadURL(devServerUrl)
    window.webContents.openDevTools({ mode: 'detach' })
    return
  }

  void window.loadFile(path.join(__dirname, '..', 'dist', 'index.html'))
}

app.whenReady().then(() => {
  installMediaPermissions()
  if (process.env.HOLY_HUB_BRIDGE_MODE !== 'oneshot') {
    startReadBridge()
  }

  ipcMain.handle('holy-hub:bridge-call', async (_event, method: unknown, payload: unknown) => {
    if (typeof method !== 'string') {
      return bridgeError('INVALID_METHOD', 'Bridge method must be a string.', 'unknown')
    }
    const safePayload =
      payload && typeof payload === 'object' && !Array.isArray(payload)
        ? (payload as Record<string, unknown>)
        : {}
    return callPythonBridge(method, safePayload)
  })

  createWindow()

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow()
    }
  })
})

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    stopRuntimeBridge()
    stopReadBridge()
    app.quit()
  }
})

app.on('before-quit', () => {
  stopRuntimeBridge()
  stopReadBridge()
})
