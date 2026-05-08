import { AlertTriangle, Lightbulb, LightbulbOff, Palette, Power, RefreshCw, SlidersHorizontal, Sparkles, SunMedium, ThermometerSun } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { ActionButton, Card, EmptyState, ErrorState, LoadingState, SectionHeader, StatusChip } from '@/components/ui'
import { callBridge } from '@/lib/bridgeClient'

type SmartLight = {
  id: string
  name: string
  online?: boolean
  power?: boolean
  brightness?: number | null
  temperature?: number | null
  mode?: string | null
  color?: {
    h?: number
    s?: number
    v?: number
    hex?: string
    raw?: unknown
  } | null
  error?: string
}

type SmartLightsStatus = {
  configured?: boolean
  endpoint?: string
  deviceCount?: number
  devices?: SmartLight[]
  syncErrors?: Array<{ id?: string; name?: string; message?: string }>
  error?: string
}

const colorPresets = ['#ff6b5f', '#f3d29c', '#ffffff', '#78d6ff', '#8f7aff', '#ff7ac8', '#66f0a3', '#ffb13d']

const modePresets = [
  { label: 'Белый', value: 'white' },
  { label: 'Цвет', value: 'colour' },
  { label: 'Сцена', value: 'scene' },
  { label: 'Музыка', value: 'music' },
]

const scenePresets = [
  { label: 'Ночь', value: 'night' },
  { label: 'Чтение', value: 'reading' },
  { label: 'Кино', value: 'cinema' },
  { label: 'Вечер', value: 'party' },
]

export function LightsPage() {
  const [status, setStatus] = useState<SmartLightsStatus | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [busyId, setBusyId] = useState('')
  const [error, setError] = useState('')

  const loadStatus = useCallback(async () => {
    setIsLoading(true)
    setError('')
    const response = await callBridge<SmartLightsStatus>('smartLights.getStatus')
    if (response.ok && response.data) {
      setStatus(response.data)
    } else {
      setError(response.error?.message ?? 'Не удалось прочитать SmartLife.')
    }
    setIsLoading(false)
  }, [])

  useEffect(() => {
    void loadStatus()
  }, [loadStatus])

  const runLightAction = async (method: string, payload: Record<string, unknown>, busyKey: string) => {
    setBusyId(busyKey)
    setError('')
    try {
      const response = await callBridge<SmartLightsStatus>(method, payload)
      if (response.ok && response.data) {
        setStatus(response.data)
        if (response.data.syncErrors?.length) {
          setError(response.data.error || 'Не все лампы синхронизировались. Проверь SmartLife status справа.')
        }
      } else {
        setError(response.error?.message ?? `${method} failed`)
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : `${method} failed`)
    } finally {
      setBusyId('')
    }
  }

  const devices = status?.devices ?? []
  const configured = Boolean(status?.configured)
  const onlineCount = devices.filter((device) => device.online !== false).length
  const enabledCount = devices.filter((device) => device.power).length
  const groupBrightness = averageValue(devices.map((device) => device.brightness), 70)
  const groupTemperature = averageValue(devices.map((device) => device.temperature), 50)

  return (
    <div className="grid grid-cols-[minmax(0,1fr)_330px] gap-4">
      <div className="grid min-w-0 content-start gap-4">
        <Card tone="accent">
          <div className="flex min-w-0 flex-wrap items-start justify-between gap-5">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-3xl font-semibold tracking-[0.04em] text-hh-text">Свет</h2>
                <StatusChip label={configured ? 'SmartLife connected' : 'Setup required'} tone={configured ? 'success' : 'warning'} />
                <StatusChip label={`${devices.length || status?.deviceCount || 0} лампы`} tone="neutral" />
              </div>
              <p className="mt-3 max-w-2xl text-sm leading-6 text-hh-text-muted">
                Управление умными лампочками SmartLife через Tuya Cloud. Действия ограничены только device IDs из настроек.
              </p>
            </div>
            <ActionButton icon={RefreshCw} onClick={() => void loadStatus()}>
              Обновить свет
            </ActionButton>
          </div>
        </Card>

        {error ? <ErrorState description={error} retryLabel="Повторить" title="Ошибка SmartLife" onRetry={() => void loadStatus()} /> : null}

        {isLoading ? (
          <LoadingState label="Читаю лампочки SmartLife..." />
        ) : !configured ? (
          <EmptyState
            icon={Lightbulb}
            title="SmartLife ещё не настроен"
            description="Открой Настройки и заполни Tuya endpoint, Access ID, Access Secret и device IDs трёх лампочек."
          />
        ) : (
          <div className="grid grid-cols-3 gap-4">
            {devices.map((device) => (
              <LightCard
                busyId={busyId}
                device={device}
                key={device.id}
                onBrightness={(value) => runLightAction('smartLights.setAllBrightness', { value }, 'group:brightness')}
                onColor={(color) => runLightAction('smartLights.setAllColor', { color, brightness: device.brightness ?? 80 }, 'group:color')}
                onMode={(mode) => runLightAction('smartLights.setAllMode', { mode }, 'group:mode')}
                onPower={(value) => runLightAction('smartLights.setAllPower', { value }, value ? 'all:on' : 'all:off')}
                onScene={(scene) => runLightAction('smartLights.setAllScene', { scene }, 'group:scene')}
                onTemperature={(value) => runLightAction('smartLights.setAllTemperature', { value }, 'group:temperature')}
              />
            ))}
          </div>
        )}
      </div>

      <aside className="grid content-start gap-4">
        <Card>
          <SectionHeader description={status?.endpoint || 'Tuya endpoint'} title="SmartLife status" />
          <div className="mt-4 grid gap-3">
            <Metric label="Configured" value={configured ? 'Да' : 'Нет'} />
            <Metric label="Online" value={`${onlineCount}/${devices.length}`} />
            <Metric label="Включено" value={`${enabledCount}/${devices.length}`} />
          </div>
          <div className="mt-4 grid grid-cols-2 gap-2">
            <ActionButton
              disabled={!configured || busyId === 'all:on'}
              icon={Lightbulb}
              onClick={() => void runLightAction('smartLights.setAllPower', { value: true }, 'all:on')}
              variant="primary"
            >
              Все вкл.
            </ActionButton>
            <ActionButton
              disabled={!configured || busyId === 'all:off'}
              icon={LightbulbOff}
              onClick={() => void runLightAction('smartLights.setAllPower', { value: false }, 'all:off')}
            >
              Все выкл.
            </ActionButton>
          </div>
          <div className="mt-5 grid gap-4 border-t border-hh-border pt-4">
            <SectionHeader description="Один клик меняет все настроенные лампы" title="Группа ламп" />
            <div className="grid grid-cols-4 gap-2">
              {modePresets.map((mode) => (
                <button
                  className="min-h-9 rounded-holySm border border-hh-border bg-hh-bg-elevated px-2 text-xs font-semibold text-hh-text transition hover:border-hh-coral/70 disabled:opacity-50"
                  disabled={!configured || busyId === 'group:mode'}
                  key={mode.value}
                  onClick={() => void runLightAction('smartLights.setAllMode', { mode: mode.value }, 'group:mode')}
                  type="button"
                >
                  {mode.label}
                </button>
              ))}
            </div>
            <div className="grid grid-cols-8 gap-2">
              {colorPresets.map((color) => (
                <button
                  aria-label={`Группа цвет ${color}`}
                  className="size-7 rounded-full border-2 border-hh-border transition hover:scale-105 hover:border-hh-text disabled:opacity-50"
                  disabled={!configured || busyId === 'group:color'}
                  key={color}
                  onClick={() => void runLightAction('smartLights.setAllColor', { color, brightness: groupBrightness }, 'group:color')}
                  style={{ background: color }}
                  type="button"
                />
              ))}
            </div>
            <ColorPickerRow
              initialColor={colorPresets[0]}
              disabled={!configured || busyId === 'group:color'}
              label="Полная палитра"
              onApply={(color) => runLightAction('smartLights.setAllColor', { color, brightness: groupBrightness }, 'group:color')}
            />
            <SliderRow
              disabled={!configured || busyId === 'group:brightness'}
              icon={SunMedium}
              label="Группа яркость"
              value={groupBrightness}
              onChange={(value) => runLightAction('smartLights.setAllBrightness', { value }, 'group:brightness')}
            />
            <SliderRow
              disabled={!configured || busyId === 'group:temperature'}
              icon={ThermometerSun}
              label="Группа температура"
              value={groupTemperature}
              onChange={(value) => runLightAction('smartLights.setAllTemperature', { value }, 'group:temperature')}
            />
          </div>
        </Card>

        <Card>
          <SectionHeader description="Безопасность" title="Allowlist" />
          <div className="mt-4 rounded-holyMd border border-hh-border bg-hh-bg-elevated p-4 text-sm leading-6 text-hh-text-muted">
            Renderer не отправляет команды на произвольные устройства. Backend принимает только лампочки, которые сохранены в Settings.
          </div>
          {status?.error ? (
            <div className="mt-3 flex gap-2 rounded-holySm border border-hh-warning/30 bg-hh-warning/10 p-3 text-sm text-hh-warning">
              <AlertTriangle className="mt-0.5 size-4 shrink-0" />
              <span>{status.error}</span>
            </div>
          ) : null}
        </Card>
      </aside>
    </div>
  )
}

function LightCard({
  busyId,
  device,
  onBrightness,
  onColor,
  onMode,
  onPower,
  onScene,
  onTemperature,
}: {
  busyId: string
  device: SmartLight
  onBrightness: (value: number) => Promise<void>
  onColor: (color: string) => Promise<void>
  onMode: (mode: string) => Promise<void>
  onPower: (value: boolean) => Promise<void>
  onScene: (scene: string) => Promise<void>
  onTemperature: (value: number) => Promise<void>
}) {
  const brightness = device.brightness ?? 50
  const temperature = device.temperature ?? 50
  const activeMode = String(device.mode ?? 'white')
  const activeColor = device.color?.hex ?? colorPresets[0]
  const isBusy = busyId.startsWith(device.id) || busyId.startsWith('group:') || busyId.startsWith('all:')

  return (
    <Card className="grid min-h-[400px] content-start gap-3">
      <div className="flex min-w-0 items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-3">
            {device.power ? <Lightbulb className="size-7 text-hh-coral" /> : <LightbulbOff className="size-7 text-hh-text-muted" />}
            <h3 className="truncate text-xl font-semibold text-hh-text">{device.name}</h3>
          </div>
          <p className="mt-2 truncate text-xs text-hh-text-subtle">{device.id}</p>
        </div>
        <StatusChip label={device.online === false ? 'offline' : device.power ? 'on' : 'off'} tone={device.online === false ? 'danger' : device.power ? 'success' : 'neutral'} />
      </div>

      <ActionButton
        disabled={isBusy || device.online === false}
        icon={Power}
        onClick={() => void onPower(!device.power)}
        variant={device.power ? 'danger' : 'primary'}
      >
        {device.power ? 'Выключить' : 'Включить'}
      </ActionButton>

      <div className="grid gap-2">
        <span className="flex items-center gap-2 text-sm font-semibold text-hh-text">
          <Sparkles className="size-4 text-hh-sand" />
          Режим
        </span>
        <div className="grid grid-cols-4 gap-2">
          {modePresets.map((mode) => (
            <button
              className={`min-h-9 rounded-holySm border px-2 text-xs font-semibold transition ${
                activeMode === mode.value
                  ? 'border-hh-coral bg-hh-coral text-white'
                  : 'border-hh-border bg-hh-bg-elevated text-hh-text hover:border-hh-coral/70'
              }`}
              disabled={isBusy || device.online === false}
              key={mode.value}
              onClick={() => void onMode(mode.value)}
              type="button"
            >
              {mode.label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-2">
        <span className="flex items-center justify-between gap-2 text-sm font-semibold text-hh-text">
          <span className="flex items-center gap-2">
            <Palette className="size-4 text-hh-sand" />
            Цвет
          </span>
          <span className="text-xs text-hh-text-subtle">{activeColor}</span>
        </span>
        <div className="grid grid-cols-8 gap-2">
          {colorPresets.map((color) => (
            <button
              aria-label={`Цвет ${color}`}
              className={`size-8 rounded-full border-2 transition hover:scale-105 ${
                activeColor.toLowerCase() === color ? 'border-hh-text' : 'border-hh-border'
              }`}
              disabled={isBusy || device.online === false}
              key={color}
              onClick={() => void onColor(color)}
              style={{ background: color }}
              type="button"
            />
          ))}
        </div>
      </div>

      <div className="grid gap-2">
        <span className="text-sm font-semibold text-hh-text">Сцены</span>
        <div className="grid grid-cols-4 gap-2">
          {scenePresets.map((scene) => (
            <button
              className="min-h-9 rounded-holySm border border-hh-border bg-hh-bg-elevated px-2 text-xs font-semibold text-hh-text transition hover:border-hh-coral/70 disabled:opacity-50"
              disabled={isBusy || device.online === false}
              key={scene.value}
              onClick={() => void onScene(scene.value)}
              type="button"
            >
              {scene.label}
            </button>
          ))}
        </div>
      </div>

      <SliderRow disabled={isBusy || device.online === false} icon={SunMedium} label="Яркость" value={brightness} onChange={onBrightness} />
      <SliderRow disabled={isBusy || device.online === false} icon={ThermometerSun} label="Температура" value={temperature} onChange={onTemperature} />

      {device.error ? <p className="text-xs leading-5 text-hh-danger">{device.error}</p> : null}
    </Card>
  )
}

function SliderRow({
  disabled,
  icon: Icon,
  label,
  onChange,
  value,
}: {
  disabled?: boolean
  icon: typeof SlidersHorizontal
  label: string
  onChange: (value: number) => Promise<void>
  value: number
}) {
  const [localValue, setLocalValue] = useState(value)

  useEffect(() => {
    setLocalValue(value)
  }, [value])

  return (
    <label className="grid gap-2">
      <span className="flex items-center justify-between gap-3 text-sm font-semibold text-hh-text">
        <span className="flex min-w-0 items-center gap-2">
          <Icon className="size-4 text-hh-sand" />
          {label}
        </span>
        <span className="text-hh-sand">{localValue}%</span>
      </span>
      <input
        className="accent-[var(--hh-coral)]"
        disabled={disabled}
        max={100}
        min={0}
        onChange={(event) => setLocalValue(Number(event.target.value))}
        onMouseUp={() => void onChange(localValue)}
        onTouchEnd={() => void onChange(localValue)}
        type="range"
        value={localValue}
      />
    </label>
  )
}

function ColorPickerRow({
  disabled,
  initialColor,
  label,
  onApply,
}: {
  disabled?: boolean
  initialColor: string
  label: string
  onApply: (color: string) => Promise<void>
}) {
  const inputRef = useRef<HTMLInputElement | null>(null)
  const previewRef = useRef<HTMLDivElement | null>(null)
  const textRef = useRef<HTMLDivElement | null>(null)
  const initial = normalizeHexColor(initialColor)

  const syncPreview = () => {
    const value = normalizeHexColor(inputRef.current?.value ?? initial)
    if (previewRef.current) {
      previewRef.current.style.background = value
    }
    if (textRef.current) {
      textRef.current.textContent = value
    }
  }

  return (
    <div className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-2 rounded-holySm border border-hh-border bg-hh-bg-elevated p-2">
      <input
        aria-label={label}
        className="size-9 cursor-pointer rounded-holySm border border-hh-border bg-transparent p-0 opacity-0 disabled:cursor-not-allowed disabled:opacity-0"
        defaultValue={initial}
        disabled={disabled}
        onInput={syncPreview}
        ref={inputRef}
        style={{ gridColumn: 1, gridRow: 1 }}
        type="color"
      />
      <div
        className="pointer-events-none size-9 rounded-holySm border border-hh-border"
        ref={previewRef}
        style={{ background: initial, gridColumn: 1, gridRow: 1 }}
      />
      <div className="min-w-0">
        <div className="truncate text-xs font-semibold text-hh-text">{label}</div>
        <div className="font-mono text-xs text-hh-text-subtle" ref={textRef}>
          {initial}
        </div>
      </div>
      <button
        className="min-h-9 rounded-holySm border border-hh-border px-3 text-xs font-semibold text-hh-text transition hover:border-hh-coral/70 disabled:opacity-50"
        disabled={disabled}
        onClick={() => void onApply(normalizeHexColor(inputRef.current?.value ?? initial))}
        type="button"
      >
        OK
      </button>
    </div>
  )
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-3 rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 py-2">
      <span className="text-sm text-hh-text-muted">{label}</span>
      <span className="text-sm font-semibold text-hh-text">{value}</span>
    </div>
  )
}

function normalizeHexColor(color: string) {
  return /^#[0-9a-f]{6}$/i.test(color) ? color : colorPresets[0]
}

function averageValue(values: Array<number | null | undefined>, fallback: number) {
  const numbers = values.filter((value): value is number => typeof value === 'number')
  if (!numbers.length) {
    return fallback
  }
  return Math.round(numbers.reduce((sum, value) => sum + value, 0) / numbers.length)
}
