import { Camera, Hand, MousePointer2, Power, RefreshCw, ShieldCheck, SplitSquareHorizontal, Square, Waypoints } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { ActionButton, Card, EmptyState, ErrorState, MetricRow, ProgressBar, SectionHeader, StatusChip, ToggleRow } from '@/components/ui'
import { callBridge } from '@/lib/bridgeClient'

type CameraControlStatus = {
  enabled: boolean
  running: boolean
  cameraStatus: string
  frameWidth: number
  frameHeight: number
  captureFps?: number
  processingFps?: number
  hands: Array<{
    handedness: string
    score?: number
    landmarks: Array<{ x: number; y: number; z: number; index: number }>
  }>
  lastGesture: string
  lastAction: null | {
    executed: boolean
    gesture: string
    action: string
    message: string
    data?: unknown
    at: number
  }
  cooldownRemainingMs: number
  confidence: number
  error: string
  previewJpeg: string
  mode?: string
  windowDrag?: {
    activeWindowTitle?: string
    activeWindowHwnd?: number | null
    dx?: number
    dy?: number
    sensitivity?: number
    error?: string
    protectSelfWindow?: boolean
    actionsEnabled?: boolean
    holdMs?: number
    neededHoldMs?: number
    reason?: string
    startError?: string
    dragCooldownRemainingMs?: number
  }
  faceTracking?: {
    enabled?: boolean
    detected?: boolean
    faceCenterX?: number
    faceCenterY?: number
    yawScore?: number
    screenX?: number
    direction?: string
    lookedMonitor?: null | {
      index?: number
      x?: number
      y?: number
      width?: number
      height?: number
      name?: string
      is_primary?: boolean
    }
    monitors?: Array<{
      index?: number
      x?: number
      y?: number
      width?: number
      height?: number
      name?: string
      is_primary?: boolean
    }>
    reason?: string
    focusEnabled?: boolean
    focusStableMs?: number
    focusCooldownRemainingMs?: number
    lastFocusAction?: null | {
      ok?: boolean
      message?: string
      at?: number
      data?: unknown
    }
    faceMissingMs?: number
    monitorPowerEnabled?: boolean
    monitorsOff?: boolean
    lastMonitorPowerAction?: null | {
      ok?: boolean
      message?: string
      at?: number
      data?: unknown
    }
  }
  gestureControl?: {
    volumeGestureEnabled?: boolean
    lastVolumeGesture?: string
    lastVolumeAction?: null | {
      ok?: boolean
      message?: string
      at?: number
      data?: unknown
    }
    volumeCooldownRemainingMs?: number
    circleProgress?: number
  }
  config?: {
    camera_index?: number
    cameraIndex?: number
    enabled_actions?: boolean
    enabledActions?: boolean
    cooldown_ms?: number
    cooldownMs?: number
    sensitivity?: number
    confidence_threshold?: number
    confidenceThreshold?: number
    capture_width?: number
    captureWidth?: number
    capture_height?: number
    captureHeight?: number
    target_fps?: number
    targetFps?: number
    process_width?: number
    processWidth?: number
    drag_sensitivity?: number
    dragSensitivity?: number
    protect_self_window?: boolean
    protectSelfWindow?: boolean
    two_finger_hold_ms?: number
    twoFingerHoldMs?: number
    drag_timeout_ms?: number
    dragTimeoutMs?: number
    face_tracking_enabled?: boolean
    faceTrackingEnabled?: boolean
    gaze_sensitivity?: number
    gazeSensitivity?: number
    face_focus_enabled?: boolean
    faceFocusEnabled?: boolean
    face_focus_hold_ms?: number
    faceFocusHoldMs?: number
    face_focus_cooldown_ms?: number
    faceFocusCooldownMs?: number
    volume_gesture_enabled?: boolean
    volumeGestureEnabled?: boolean
    volume_gesture_cooldown_ms?: number
    volumeGestureCooldownMs?: number
    volume_gesture_steps?: number
    volumeGestureSteps?: number
    monitor_power_enabled?: boolean
    monitorPowerEnabled?: boolean
    face_absence_timeout_ms?: number
    faceAbsenceTimeoutMs?: number
  }
  futureModes?: Record<string, unknown>
}

type CameraConfigState = {
  cameraIndex: number
  enabledActions: boolean
  sensitivity: number
  cooldownMs: number
  confidenceThreshold: number
  captureWidth: number
  captureHeight: number
  targetFps: number
  processWidth: number
  dragSensitivity: number
  protectSelfWindow: boolean
  twoFingerHoldMs: number
  dragTimeoutMs: number
  faceTrackingEnabled: boolean
  gazeSensitivity: number
  faceFocusEnabled: boolean
  faceFocusHoldMs: number
  faceFocusCooldownMs: number
  volumeGestureEnabled: boolean
  volumeGestureCooldownMs: number
  volumeGestureSteps: number
  monitorPowerEnabled: boolean
  faceAbsenceTimeoutMs: number
}

const defaultStatus: CameraControlStatus = {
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
  previewJpeg: '',
  mode: 'gesture',
  windowDrag: {
    activeWindowTitle: '',
    activeWindowHwnd: null,
    dx: 0,
    dy: 0,
    sensitivity: 2.6,
    error: '',
    protectSelfWindow: false,
    actionsEnabled: false,
    holdMs: 0,
    neededHoldMs: 500,
    reason: '',
    startError: '',
    dragCooldownRemainingMs: 0,
  },
  faceTracking: {
    enabled: true,
    detected: false,
    faceCenterX: 0,
    faceCenterY: 0,
    yawScore: 0,
    screenX: 0.5,
    direction: 'unknown',
    lookedMonitor: null,
    monitors: [],
    reason: 'not_started',
    focusEnabled: false,
    focusStableMs: 0,
    focusCooldownRemainingMs: 0,
    lastFocusAction: null,
    faceMissingMs: 0,
    monitorPowerEnabled: false,
    monitorsOff: false,
    lastMonitorPowerAction: null,
  },
  gestureControl: {
    volumeGestureEnabled: false,
    lastVolumeGesture: '',
    lastVolumeAction: null,
    volumeCooldownRemainingMs: 0,
    circleProgress: 0,
  },
}

const handConnections = [
  [0, 1], [1, 2], [2, 3], [3, 4],
  [0, 5], [5, 6], [6, 7], [7, 8],
  [5, 9], [9, 10], [10, 11], [11, 12],
  [9, 13], [13, 14], [14, 15], [15, 16],
  [13, 17], [17, 18], [18, 19], [19, 20],
  [0, 17],
] as const

const gestureLabels: Record<string, string> = {
  no_hand: 'Рука не обнаружена',
  hand_detected: 'Рука в кадре',
  open_palm: 'Открытая ладонь',
  fist: 'Кулак',
  swipe_right: 'Свайп вправо',
  swipe_left: 'Свайп влево',
  one_finger: 'Один палец',
  volume_circle_wait: 'Круг громкости: cooldown',
  volume_up: 'Громкость выше',
  volume_down: 'Громкость ниже',
  window_drag_cooldown: 'Drag cooldown',
  window_drag_active: 'Window drag active',
  window_drag_armed: 'Window drag armed',
  two_finger_hold: 'Two-finger hold',
}

function cameraTone(status: string): 'success' | 'warning' | 'danger' | 'neutral' | 'accent' {
  if (status === 'running' || status === 'hand_detected' || status === 'action_executed') {
    return 'success'
  }
  if (status === 'gesture_detected') {
    return 'accent'
  }
  if (status === 'starting' || status === 'no_hand' || status === 'no_frame' || status === 'reconnecting') {
    return 'warning'
  }
  if (status === 'error' || status === 'no_camera') {
    return 'danger'
  }
  return 'neutral'
}

function formatGesture(value: string) {
  return gestureLabels[value] ?? (value || 'нет')
}

export function CameraPage() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const previewRef = useRef<HTMLImageElement | null>(null)
  const [status, setStatus] = useState<CameraControlStatus>(defaultStatus)
  const [config, setConfig] = useState<CameraConfigState>({
    cameraIndex: 0,
    enabledActions: true,
    sensitivity: 0.16,
    cooldownMs: 1000,
    confidenceThreshold: 0.58,
    captureWidth: 1280,
    captureHeight: 720,
    targetFps: 90,
    processWidth: 480,
    dragSensitivity: 2.6,
    protectSelfWindow: false,
    twoFingerHoldMs: 500,
    dragTimeoutMs: 1000,
    faceTrackingEnabled: true,
    gazeSensitivity: 1.15,
    faceFocusEnabled: true,
    faceFocusHoldMs: 450,
    faceFocusCooldownMs: 1600,
    volumeGestureEnabled: true,
    volumeGestureCooldownMs: 800,
    volumeGestureSteps: 3,
    monitorPowerEnabled: true,
    faceAbsenceTimeoutMs: 10000,
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const applyStatus = useCallback((nextStatus: CameraControlStatus, options: { syncConfig?: boolean } = {}) => {
    setStatus(nextStatus)
    setError(nextStatus.error || '')
    const backendConfig = nextStatus.config
    if (backendConfig && options.syncConfig) {
      setConfig((current) => ({
        ...current,
        cameraIndex: backendConfig.cameraIndex ?? backendConfig.camera_index ?? current.cameraIndex,
        enabledActions: backendConfig.enabledActions ?? backendConfig.enabled_actions ?? current.enabledActions,
        cooldownMs: backendConfig.cooldownMs ?? backendConfig.cooldown_ms ?? current.cooldownMs,
        sensitivity: backendConfig.sensitivity ?? current.sensitivity,
        confidenceThreshold: backendConfig.confidenceThreshold ?? backendConfig.confidence_threshold ?? current.confidenceThreshold,
        captureWidth: backendConfig.captureWidth ?? backendConfig.capture_width ?? current.captureWidth,
        captureHeight: backendConfig.captureHeight ?? backendConfig.capture_height ?? current.captureHeight,
        targetFps: backendConfig.targetFps ?? backendConfig.target_fps ?? current.targetFps,
        processWidth: backendConfig.processWidth ?? backendConfig.process_width ?? current.processWidth,
        dragSensitivity: backendConfig.dragSensitivity ?? backendConfig.drag_sensitivity ?? current.dragSensitivity,
        protectSelfWindow: backendConfig.protectSelfWindow ?? backendConfig.protect_self_window ?? current.protectSelfWindow,
        twoFingerHoldMs: backendConfig.twoFingerHoldMs ?? backendConfig.two_finger_hold_ms ?? current.twoFingerHoldMs,
        dragTimeoutMs: backendConfig.dragTimeoutMs ?? backendConfig.drag_timeout_ms ?? current.dragTimeoutMs,
        faceTrackingEnabled: backendConfig.faceTrackingEnabled ?? backendConfig.face_tracking_enabled ?? current.faceTrackingEnabled,
        gazeSensitivity: backendConfig.gazeSensitivity ?? backendConfig.gaze_sensitivity ?? current.gazeSensitivity,
        faceFocusEnabled: backendConfig.faceFocusEnabled ?? backendConfig.face_focus_enabled ?? current.faceFocusEnabled,
        faceFocusHoldMs: backendConfig.faceFocusHoldMs ?? backendConfig.face_focus_hold_ms ?? current.faceFocusHoldMs,
        faceFocusCooldownMs: backendConfig.faceFocusCooldownMs ?? backendConfig.face_focus_cooldown_ms ?? current.faceFocusCooldownMs,
        volumeGestureEnabled: backendConfig.volumeGestureEnabled ?? backendConfig.volume_gesture_enabled ?? current.volumeGestureEnabled,
        volumeGestureCooldownMs:
          backendConfig.volumeGestureCooldownMs ?? backendConfig.volume_gesture_cooldown_ms ?? current.volumeGestureCooldownMs,
        volumeGestureSteps: backendConfig.volumeGestureSteps ?? backendConfig.volume_gesture_steps ?? current.volumeGestureSteps,
        monitorPowerEnabled: backendConfig.monitorPowerEnabled ?? backendConfig.monitor_power_enabled ?? current.monitorPowerEnabled,
        faceAbsenceTimeoutMs: backendConfig.faceAbsenceTimeoutMs ?? backendConfig.face_absence_timeout_ms ?? current.faceAbsenceTimeoutMs,
      }))
    }
  }, [])

  const refreshStatus = useCallback(async () => {
    const response = await callBridge<CameraControlStatus>('camera.getStatus')
    if (!response.ok || !response.data) {
      setError(response.error?.message ?? 'Camera bridge is unavailable.')
      return
    }
    applyStatus(response.data)
  }, [applyStatus])

  useEffect(() => {
    const initial = window.setTimeout(() => {
      void refreshStatus()
    }, 0)
    const interval = window.setInterval(() => {
      void refreshStatus()
    }, status.running ? 60 : 900)
    return () => {
      window.clearTimeout(initial)
      window.clearInterval(interval)
    }
  }, [refreshStatus, status.running])

  const startCamera = async () => {
    setBusy(true)
    setError('')
    const response = await callBridge<CameraControlStatus>('camera.start', config)
    setBusy(false)
    if (!response.ok || !response.data) {
      setError(response.error?.message ?? 'Не удалось запустить camera control.')
      return
    }
    applyStatus(response.data, { syncConfig: true })
  }

  const stopCamera = async () => {
    setBusy(true)
    const response = await callBridge<CameraControlStatus>('camera.stop')
    setBusy(false)
    if (!response.ok || !response.data) {
      setError(response.error?.message ?? 'Не удалось остановить camera control.')
      return
    }
    applyStatus(response.data, { syncConfig: true })
  }

  const stopDragMode = useCallback(async () => {
    const response = await callBridge<CameraControlStatus>('camera.stopDrag')
    if (!response.ok || !response.data) {
      setError(response.error?.message ?? 'Could not stop window drag mode.')
      return
    }
    applyStatus(response.data, { syncConfig: true })
  }, [applyStatus])

  const updateBackendConfig = async (nextConfig: CameraConfigState) => {
    setConfig(nextConfig)
    const response = await callBridge<CameraControlStatus>('camera.updateConfig', nextConfig)
    if (response.ok && response.data) {
      applyStatus(response.data, { syncConfig: true })
    } else if (!response.ok) {
      setError(response.error?.message ?? 'Не удалось обновить настройки камеры.')
    }
  }

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        void stopDragMode()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [stopDragMode])

  useEffect(() => {
    const canvas = canvasRef.current
    const preview = previewRef.current
    if (!canvas || !preview) {
      return
    }

    const rect = preview.getBoundingClientRect()
    const dpr = window.devicePixelRatio || 1
    const width = Math.max(1, Math.round(rect.width * dpr))
    const height = Math.max(1, Math.round(rect.height * dpr))
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width
      canvas.height = height
    }

    const ctx = canvas.getContext('2d')
    if (!ctx) {
      return
    }
    ctx.clearRect(0, 0, width, height)
    ctx.lineWidth = 2 * dpr
    ctx.strokeStyle = 'rgba(223, 101, 93, 0.92)'
    ctx.fillStyle = 'rgba(244, 241, 235, 0.95)'

    for (const hand of status.hands) {
      const landmarks = hand.landmarks
      for (const [from, to] of handConnections) {
        const a = landmarks[from]
        const b = landmarks[to]
        if (!a || !b) {
          continue
        }
        ctx.beginPath()
        ctx.moveTo(a.x * width, a.y * height)
        ctx.lineTo(b.x * width, b.y * height)
        ctx.stroke()
      }
      for (const point of landmarks) {
        ctx.beginPath()
        ctx.arc(point.x * width, point.y * height, 3.3 * dpr, 0, Math.PI * 2)
        ctx.fill()
      }
    }
  }, [status.hands, status.previewJpeg])

  const statusTone = cameraTone(status.cameraStatus)
  const hasPreview = Boolean(status.previewJpeg)
  const confidencePercent = Math.round((status.confidence || 0) * 100)
  const dragMode = status.mode ?? 'gesture'
  const drag = status.windowDrag ?? defaultStatus.windowDrag
  const face = status.faceTracking ?? defaultStatus.faceTracking
  const gestures = status.gestureControl ?? defaultStatus.gestureControl
  const dragActive = dragMode === 'window_drag_armed' || dragMode === 'window_drag_active'
  const holdProgress = Math.min(100, Math.round(((drag?.holdMs ?? 0) / Math.max(1, drag?.neededHoldMs ?? config.twoFingerHoldMs)) * 100))
  const lookedMonitor = face?.lookedMonitor
  const monitorLabel = lookedMonitor
    ? `${lookedMonitor.name ?? `Monitor ${Number(lookedMonitor.index ?? 0) + 1}`}${lookedMonitor.is_primary ? ' primary' : ''}`
    : 'none'

  return (
    <div className="grid grid-cols-[minmax(0,1fr)_330px] gap-4">
      <div className="grid min-w-0 gap-4">
        <Card tone="accent">
          <div className="flex min-w-0 flex-wrap items-start justify-between gap-5">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-3xl font-semibold tracking-[0.04em] text-hh-text">Камера</h2>
                <StatusChip label={status.cameraStatus} tone={statusTone} />
                <StatusChip label={status.enabled ? 'действия включены' : 'безопасный режим'} tone={status.enabled ? 'success' : 'warning'} />
              </div>
              <p className="mt-3 max-w-3xl text-sm leading-6 text-hh-text-muted">
                Camera Control анализирует руку в Python backend через OpenCV и MediaPipe. Renderer получает только preview, landmarks и статус. Перемещение окон срабатывает только при свайпе полностью открытой ладонью.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <ActionButton disabled={busy || status.running} icon={Camera} onClick={() => void startCamera()} variant="primary">
                Start
              </ActionButton>
              <ActionButton
                disabled={!status.running || status.enabled}
                icon={ShieldCheck}
                onClick={() => void updateBackendConfig({ ...config, enabledActions: true })}
                variant="primary"
              >
                Enable actions
              </ActionButton>
              <ActionButton disabled={busy || !status.running} icon={Power} onClick={() => void stopCamera()} variant="danger">
                Stop
              </ActionButton>
              <ActionButton disabled={!dragActive} icon={MousePointer2} onClick={() => void stopDragMode()} variant="danger">
                Stop drag
              </ActionButton>
              <ActionButton disabled={busy} icon={RefreshCw} onClick={() => void refreshStatus()}>
                Test camera
              </ActionButton>
            </div>
          </div>
        </Card>

        {error ? <ErrorState description={error} title="Camera Control error" retryLabel="Повторить" onRetry={() => void refreshStatus()} /> : null}

        <section className="grid grid-cols-[minmax(0,1fr)_300px] gap-4">
          <Card className="min-h-[520px]">
            <SectionHeader
              action={<StatusChip label={formatGesture(status.lastGesture)} tone={status.lastGesture ? 'accent' : 'neutral'} />}
              description="Backend preview + frontend skeleton overlay"
              title="Live preview"
            />
            <div className="relative mt-5 aspect-video overflow-hidden rounded-holyMd border border-hh-border bg-hh-bg-elevated">
              {hasPreview ? (
                <img
                  alt="Camera preview"
                  className="h-full w-full scale-x-[-1] object-cover"
                  ref={previewRef}
                  src={status.previewJpeg}
                />
              ) : (
                <div className="absolute inset-0 flex items-center justify-center p-8 text-center">
                  <EmptyState
                    description="Нажмите Start. Если камера недоступна, ошибка появится здесь и приложение продолжит работать."
                    icon={Camera}
                    title="Камера выключена"
                  />
                </div>
              )}
              <canvas className="pointer-events-none absolute inset-0 h-full w-full scale-x-[-1]" ref={canvasRef} />
              {status.running && status.hands.length === 0 ? (
                <div className="absolute bottom-3 left-3 rounded-holySm border border-hh-border bg-hh-panel/90 px-3 py-2 text-xs text-hh-text-muted">
                  Рука не обнаружена
                </div>
              ) : null}
            </div>

            <div className="mt-5 grid grid-cols-5 gap-3">
              <MetricRow icon={Camera} label="Frame" value={status.frameWidth ? `${status.frameWidth}x${status.frameHeight}` : 'none'} />
              <MetricRow icon={RefreshCw} label="FPS" value={status.processingFps ? `${status.processingFps}` : `${status.captureFps ?? 0}`} />
              <MetricRow icon={Hand} label="Hands" value={`${status.hands.length}`} />
              <MetricRow icon={Waypoints} label="Confidence" value={`${confidencePercent}%`} />
              <MetricRow icon={ShieldCheck} label="Cooldown" value={`${status.cooldownRemainingMs} ms`} />
            </div>
          </Card>

          <Card>
            <SectionHeader title="Settings" description="Discrete gestures + two-finger window drag." />
            <div className="mt-5 space-y-4">
              <label className="block">
                <span className="text-xs font-medium text-hh-text-muted">Camera index</span>
                <input
                  className="mt-2 h-10 w-full rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none focus:border-hh-coral"
                  min={0}
                  onChange={(event) => setConfig((value) => ({ ...value, cameraIndex: Number(event.target.value) }))}
                  type="number"
                  value={config.cameraIndex}
                />
              </label>
              <div>
                <div className="mb-2 flex items-center justify-between text-xs text-hh-text-muted">
                  <span>Sensitivity</span>
                  <span>{config.sensitivity.toFixed(2)}</span>
                </div>
                <input
                  aria-label="Gesture sensitivity"
                  className="w-full accent-[var(--hh-coral)]"
                  max={0.5}
                  min={0.05}
                  onChange={(event) => setConfig((value) => ({ ...value, sensitivity: Number(event.target.value) }))}
                  step={0.01}
                  type="range"
                  value={config.sensitivity}
                />
              </div>
              <div>
                <div className="mb-2 flex items-center justify-between text-xs text-hh-text-muted">
                  <span>Window drag sensitivity</span>
                  <span>{config.dragSensitivity.toFixed(2)}</span>
                </div>
                <input
                  aria-label="Window drag sensitivity"
                  className="w-full accent-[var(--hh-coral)]"
                  max={6}
                  min={0.2}
                  onChange={(event) => setConfig((value) => ({ ...value, dragSensitivity: Number(event.target.value) }))}
                  step={0.1}
                  type="range"
                  value={config.dragSensitivity}
                />
              </div>
              <div>
                <div className="mb-2 flex items-center justify-between text-xs text-hh-text-muted">
                  <span>Confidence threshold</span>
                  <span>{Math.round(config.confidenceThreshold * 100)}%</span>
                </div>
                <input
                  aria-label="Confidence threshold"
                  className="w-full accent-[var(--hh-coral)]"
                  max={0.95}
                  min={0.3}
                  onChange={(event) => setConfig((value) => ({ ...value, confidenceThreshold: Number(event.target.value) }))}
                  step={0.01}
                  type="range"
                  value={config.confidenceThreshold}
                />
              </div>
              <label className="block">
                <span className="text-xs font-medium text-hh-text-muted">Cooldown, ms</span>
                <input
                  className="mt-2 h-10 w-full rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none focus:border-hh-coral"
                  min={1000}
                  onChange={(event) => setConfig((value) => ({ ...value, cooldownMs: Number(event.target.value) }))}
                  step={100}
                  type="number"
                  value={config.cooldownMs}
                />
              </label>
              <div className="grid grid-cols-2 gap-3">
                <label className="block">
                  <span className="text-xs font-medium text-hh-text-muted">Two finger hold, ms</span>
                  <input
                    className="mt-2 h-10 w-full rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none focus:border-hh-coral"
                    min={300}
                    onChange={(event) => setConfig((value) => ({ ...value, twoFingerHoldMs: Number(event.target.value) }))}
                    step={50}
                    type="number"
                    value={config.twoFingerHoldMs}
                  />
                </label>
                <label className="block">
                  <span className="text-xs font-medium text-hh-text-muted">Drag timeout, ms</span>
                  <input
                    className="mt-2 h-10 w-full rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none focus:border-hh-coral"
                    min={500}
                    onChange={(event) => setConfig((value) => ({ ...value, dragTimeoutMs: Number(event.target.value) }))}
                    step={100}
                    type="number"
                    value={config.dragTimeoutMs}
                  />
                </label>
              </div>
              <ToggleRow
                checked={config.protectSelfWindow}
                description="Prevents two-finger drag from moving the Holy Hub window."
                icon={ShieldCheck}
                onToggle={() => setConfig((value) => ({ ...value, protectSelfWindow: !value.protectSelfWindow }))}
                title="Protect Holy Hub window"
              />
              <ToggleRow
                checked={config.faceTrackingEnabled}
                description="Estimate which monitor you are looking at from face direction."
                icon={Camera}
                onToggle={() => setConfig((value) => ({ ...value, faceTrackingEnabled: !value.faceTrackingEnabled }))}
                title="Face monitor tracking"
              />
              <ToggleRow
                checked={config.faceFocusEnabled}
                description="Center focuses the first monitor. Right focuses the second Samsung/HDMI monitor."
                icon={MousePointer2}
                onToggle={() => setConfig((value) => ({ ...value, faceFocusEnabled: !value.faceFocusEnabled }))}
                title="Gaze switches active monitor"
              />
              <ToggleRow
                checked={config.volumeGestureEnabled}
                description="One-finger clockwise circle raises volume; counter-clockwise lowers it."
                icon={Waypoints}
                onToggle={() => setConfig((value) => ({ ...value, volumeGestureEnabled: !value.volumeGestureEnabled }))}
                title="One-finger volume circles"
              />
              <ToggleRow
                checked={config.monitorPowerEnabled}
                description="Turn monitors off when your face is missing for 10 seconds, wake them when your face returns."
                icon={Power}
                onToggle={() => setConfig((value) => ({ ...value, monitorPowerEnabled: !value.monitorPowerEnabled }))}
                title="Face absence monitor sleep"
              />
              <div>
                <div className="mb-2 flex items-center justify-between text-xs text-hh-text-muted">
                  <span>Gaze sensitivity</span>
                  <span>{config.gazeSensitivity.toFixed(2)}</span>
                </div>
                <input
                  aria-label="Gaze sensitivity"
                  className="w-full accent-[var(--hh-coral)]"
                  max={2.5}
                  min={0.4}
                  onChange={(event) => setConfig((value) => ({ ...value, gazeSensitivity: Number(event.target.value) }))}
                  step={0.05}
                  type="range"
                  value={config.gazeSensitivity}
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <label className="block">
                  <span className="text-xs font-medium text-hh-text-muted">Gaze hold, ms</span>
                  <input
                    className="mt-2 h-10 w-full rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none focus:border-hh-coral"
                    min={250}
                    onChange={(event) => setConfig((value) => ({ ...value, faceFocusHoldMs: Number(event.target.value) }))}
                    step={50}
                    type="number"
                    value={config.faceFocusHoldMs}
                  />
                </label>
                <label className="block">
                  <span className="text-xs font-medium text-hh-text-muted">Gaze cooldown, ms</span>
                  <input
                    className="mt-2 h-10 w-full rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none focus:border-hh-coral"
                    min={500}
                    onChange={(event) => setConfig((value) => ({ ...value, faceFocusCooldownMs: Number(event.target.value) }))}
                    step={100}
                    type="number"
                    value={config.faceFocusCooldownMs}
                  />
                </label>
              </div>
              <div className="grid grid-cols-3 gap-3">
                <label className="block">
                  <span className="text-xs font-medium text-hh-text-muted">Volume steps</span>
                  <input
                    className="mt-2 h-10 w-full rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none focus:border-hh-coral"
                    min={1}
                    max={10}
                    onChange={(event) => setConfig((value) => ({ ...value, volumeGestureSteps: Number(event.target.value) }))}
                    type="number"
                    value={config.volumeGestureSteps}
                  />
                </label>
                <label className="block">
                  <span className="text-xs font-medium text-hh-text-muted">Volume cd, ms</span>
                  <input
                    className="mt-2 h-10 w-full rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none focus:border-hh-coral"
                    min={300}
                    onChange={(event) => setConfig((value) => ({ ...value, volumeGestureCooldownMs: Number(event.target.value) }))}
                    step={100}
                    type="number"
                    value={config.volumeGestureCooldownMs}
                  />
                </label>
                <label className="block">
                  <span className="text-xs font-medium text-hh-text-muted">No face, ms</span>
                  <input
                    className="mt-2 h-10 w-full rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none focus:border-hh-coral"
                    min={3000}
                    onChange={(event) => setConfig((value) => ({ ...value, faceAbsenceTimeoutMs: Number(event.target.value) }))}
                    step={1000}
                    type="number"
                    value={config.faceAbsenceTimeoutMs}
                  />
                </label>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <label className="block">
                  <span className="text-xs font-medium text-hh-text-muted">Capture width</span>
                  <input
                    className="mt-2 h-10 w-full rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none focus:border-hh-coral"
                    min={320}
                    onChange={(event) => setConfig((value) => ({ ...value, captureWidth: Number(event.target.value) }))}
                    step={160}
                    type="number"
                    value={config.captureWidth}
                  />
                </label>
                <label className="block">
                  <span className="text-xs font-medium text-hh-text-muted">Capture height</span>
                  <input
                    className="mt-2 h-10 w-full rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none focus:border-hh-coral"
                    min={240}
                    onChange={(event) => setConfig((value) => ({ ...value, captureHeight: Number(event.target.value) }))}
                    step={90}
                    type="number"
                    value={config.captureHeight}
                  />
                </label>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <label className="block">
                  <span className="text-xs font-medium text-hh-text-muted">Target FPS</span>
                  <input
                    className="mt-2 h-10 w-full rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none focus:border-hh-coral"
                    max={120}
                    min={15}
                    onChange={(event) => setConfig((value) => ({ ...value, targetFps: Number(event.target.value) }))}
                    step={15}
                    type="number"
                    value={config.targetFps}
                  />
                </label>
                <label className="block">
                  <span className="text-xs font-medium text-hh-text-muted">Process width</span>
                  <input
                    className="mt-2 h-10 w-full rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none focus:border-hh-coral"
                    min={320}
                    onChange={(event) => setConfig((value) => ({ ...value, processWidth: Number(event.target.value) }))}
                    step={160}
                    type="number"
                    value={config.processWidth}
                  />
                </label>
              </div>
              <ActionButton className="w-full" icon={RefreshCw} onClick={() => void updateBackendConfig(config)}>
                Apply settings
              </ActionButton>
            </div>
          </Card>
        </section>

        <Card>
            <SectionHeader title="Gesture map" description="Window actions require an open palm swipe." />
          <div className="mt-5 grid grid-cols-5 gap-3">
            <GestureCard icon={SplitSquareHorizontal} title="Open palm swipe right" description="Move active window to next monitor" />
            <GestureCard icon={SplitSquareHorizontal} title="Open palm swipe left" description="Move active window to previous monitor" />
            <GestureCard icon={MousePointer2} title="Two-finger hold" description="Arm drag mode, then move the active window" />
            <GestureCard icon={Hand} title="Open palm" description="Detect only, no action" />
            <GestureCard icon={Square} title="Fist" description="Detect only, no action" />
          </div>
        </Card>
      </div>

      <aside className="grid content-start gap-4">
        <Card>
          <SectionHeader title="Safety" />
          <div className="mt-4 space-y-3">
            <ToggleRow
              checked={config.enabledActions}
              description="Open-palm swipes move windows between monitors. Two-finger hold drags the active window."
              icon={ShieldCheck}
              onToggle={() => {
                const next = { ...config, enabledActions: !config.enabledActions }
                void updateBackendConfig(next)
              }}
              title="Enable window actions"
            />
            <ActionButton className="w-full" disabled={!status.running} icon={Power} onClick={() => void stopCamera()} variant="danger">
              Emergency stop
            </ActionButton>
            <ActionButton className="w-full" disabled={!dragActive} icon={MousePointer2} onClick={() => void stopDragMode()} variant="danger">
              Stop drag mode
            </ActionButton>
          </div>
          <p className="mt-4 text-xs leading-5 text-hh-text-muted">
            Жесты управляют окнами только при полностью открытой ладони. Используйте осторожно. VPN, Zapret, process kill и другие опасные действия не подключены.
          </p>
        </Card>

        <Card>
          <SectionHeader title="Face monitor tracking" />
          <div className="mt-4 space-y-2">
            <MetricRow icon={Camera} label="Face" value={face?.detected ? 'detected' : 'not detected'} />
            <MetricRow icon={Waypoints} label="Direction" value={face?.direction ?? 'unknown'} />
            <MetricRow icon={Waypoints} label="Monitor" value={monitorLabel} />
            <MetricRow icon={Waypoints} label="Screen X" value={`${Math.round((face?.screenX ?? 0.5) * 100)}%`} />
            <MetricRow icon={Waypoints} label="Yaw" value={`${face?.yawScore ?? 0}`} />
            <MetricRow icon={Camera} label="Monitors" value={`${face?.monitors?.length ?? 0}`} />
            <MetricRow icon={ShieldCheck} label="Focus action" value={face?.focusEnabled ? 'enabled' : 'disabled'} />
            <MetricRow icon={RefreshCw} label="Focus stable" value={`${face?.focusStableMs ?? 0} ms`} />
            <MetricRow icon={RefreshCw} label="Focus cooldown" value={`${face?.focusCooldownRemainingMs ?? 0} ms`} />
            <MetricRow icon={Power} label="No face" value={`${face?.faceMissingMs ?? 0} ms`} />
            <MetricRow icon={Power} label="Monitor sleep" value={face?.monitorPowerEnabled ? (face?.monitorsOff ? 'off' : 'armed') : 'disabled'} />
            <ProgressBar label="Look position" value={Math.round((face?.screenX ?? 0.5) * 100)} />
            {face?.lastFocusAction ? (
              <p className={face.lastFocusAction.ok ? 'text-xs leading-5 text-hh-success' : 'text-xs leading-5 text-hh-danger'}>
                {face.lastFocusAction.message}
              </p>
            ) : null}
            {face?.lastMonitorPowerAction ? (
              <p className={face.lastMonitorPowerAction.ok ? 'text-xs leading-5 text-hh-success' : 'text-xs leading-5 text-hh-danger'}>
                {face.lastMonitorPowerAction.message}
              </p>
            ) : null}
            <p className="text-xs leading-5 text-hh-text-muted">
              Center focuses the first monitor. Looking right focuses the second monitor. Focus is paused while window drag is active.
            </p>
          </div>
        </Card>

        <Card>
          <SectionHeader title="Gesture controls" />
          <div className="mt-4 space-y-2">
            <MetricRow icon={Waypoints} label="Volume circles" value={gestures?.volumeGestureEnabled ? 'enabled' : 'disabled'} />
            <MetricRow icon={Waypoints} label="Last volume gesture" value={gestures?.lastVolumeGesture || 'none'} />
            <MetricRow icon={RefreshCw} label="Volume cooldown" value={`${gestures?.volumeCooldownRemainingMs ?? 0} ms`} />
            <ProgressBar label="Circle progress" value={gestures?.circleProgress ?? 0} />
            {gestures?.lastVolumeAction ? (
              <p className={gestures.lastVolumeAction.ok ? 'text-xs leading-5 text-hh-success' : 'text-xs leading-5 text-hh-danger'}>
                {gestures.lastVolumeAction.message}
              </p>
            ) : null}
          </div>
        </Card>

        <Card>
          <SectionHeader title="Status" />
          <div className="mt-4 space-y-2">
            <MetricRow icon={Camera} label="Camera" value={status.cameraStatus} />
            <MetricRow icon={Hand} label="Gesture" value={formatGesture(status.lastGesture)} />
            <MetricRow icon={MousePointer2} label="Mode" value={dragMode} />
            <MetricRow icon={MousePointer2} label="Active window" value={drag?.activeWindowTitle || 'none'} />
            <MetricRow icon={Waypoints} label="Drag dx/dy" value={`${drag?.dx ?? 0} / ${drag?.dy ?? 0}`} />
            <MetricRow icon={ShieldCheck} label="Drag sensitivity" value={`${drag?.sensitivity ?? config.dragSensitivity}`} />
            <MetricRow icon={ShieldCheck} label="Actions" value={drag?.actionsEnabled ? 'enabled' : 'disabled'} />
            <MetricRow icon={RefreshCw} label="Hold" value={`${drag?.holdMs ?? 0} / ${drag?.neededHoldMs ?? config.twoFingerHoldMs} ms`} />
            <MetricRow icon={RefreshCw} label="Drag cooldown" value={`${drag?.dragCooldownRemainingMs ?? 0} ms`} />
            <MetricRow icon={Waypoints} label="Reason" value={drag?.reason || 'none'} />
            <MetricRow icon={Waypoints} label="Start error" value={drag?.startError || 'none'} />
            <MetricRow icon={RefreshCw} label="Processing FPS" value={`${status.processingFps ?? 0}`} />
            <ProgressBar label="Two-finger hold" value={holdProgress} />
            <ProgressBar label="Confidence" value={confidencePercent} />
            {drag?.error ? <p className="rounded-holySm border border-hh-danger/40 bg-hh-danger/10 p-3 text-xs text-hh-danger">{drag.error}</p> : null}
          </div>
        </Card>

        <Card>
          <SectionHeader title="Last action" />
          {status.lastAction ? (
            <div className="mt-4 rounded-holySm border border-hh-border bg-hh-panel-soft p-3">
              <div className="flex items-center justify-between gap-3">
                <p className="truncate text-sm font-semibold text-hh-text">{status.lastAction.action}</p>
                <StatusChip
                  dot={false}
                  label={status.lastAction.executed ? 'executed' : 'skipped'}
                  tone={status.lastAction.executed ? 'success' : 'warning'}
                />
              </div>
              <p className="mt-2 text-xs leading-5 text-hh-text-muted">{status.lastAction.message}</p>
            </div>
          ) : (
            <EmptyState description="Свайп вправо или влево появится здесь после распознавания." title="Пока действий нет" />
          )}
        </Card>

        <Card>
          <SectionHeader title="Window drag MVP 2" />
          <div className="mt-4 space-y-2 text-xs leading-5 text-hh-text-muted">
            <p>Hold index + middle fingers for 500 ms to arm.</p>
            <p>Move the hand to drag the active allowed window.</p>
            <p>Release the pose, show palm, make a fist, or press Escape to stop.</p>
            <p>System shell windows and Holy Hub can be protected.</p>
          </div>
        </Card>
      </aside>
    </div>
  )
}

function GestureCard({
  icon: Icon,
  title,
  description,
}: {
  icon: typeof Hand
  title: string
  description: string
}) {
  return (
    <div className="rounded-holySm border border-hh-border bg-hh-panel-soft p-4">
      <Icon className="size-5 text-hh-coral" aria-hidden="true" />
      <p className="mt-3 text-sm font-semibold text-hh-text">{title}</p>
      <p className="mt-1 text-xs leading-5 text-hh-text-muted">{description}</p>
    </div>
  )
}
