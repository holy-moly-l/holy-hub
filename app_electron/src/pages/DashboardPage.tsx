import {
  ArrowUp,
  BriefcaseBusiness,
  Cloud,
  Cpu,
  Droplets,
  ExternalLink,
  Folder,
  Gamepad2,
  HardDrive,
  MemoryStick,
  Mic,
  Monitor,
  Music2,
  Network,
  Pause,
  Play,
  Repeat2,
  Rewind,
  Send,
  Settings,
  ShieldPlus,
  Shuffle,
  Smartphone,
  TerminalSquare,
  Thermometer,
  Volume2,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { callBridge, type BridgeEnvelope } from '@/lib/bridgeClient'

type PageId = 'home' | 'friday' | 'music' | 'profiles' | 'network' | 'remote' | 'camera' | 'settings'

type DashboardPageProps = {
  bridgeState: 'checking' | 'online' | 'offline'
  onNavigate: (page: PageId) => void
}

type AssistantStatus = {
  ready?: boolean
  listening?: boolean
  ai?: {
    provider?: string
  }
  runtime?: {
    voiceLoopRunning?: boolean
    audioLevel?: number
    visualizerLevels?: number[]
    microphone?: string
  }
}

type AssistantRuntimeStatus = {
  listening?: boolean
  runtime?: AssistantStatus['runtime']
}

type MusicTrack = {
  title?: string
  artist?: string
  path?: string
  durationMs?: number
  duration_ms?: number
}

type MusicStatus = {
  state?: string
  currentTrack?: MusicTrack | null
  positionMs?: number
  durationMs?: number
  outputDevice?: string
  volume?: number
  visualizer?: {
    levels?: number[]
    trackLevels?: number[]
    levelsPerSecond?: number
    positionMs?: number
    durationMs?: number
    source?: string
    pending?: boolean
    error?: string | null
  }
  library?: {
    data?: {
      audioFileCount?: number
    }
  }
}

type ProfilesStatus = {
  activeProfile?: 'work' | 'game' | null
  pcLoad?: {
    data?: {
      cpu_percent?: number
      gpu_percent?: number
    }
  }
  workApps?: {
    ok?: boolean
    data?: Array<unknown>
  }
  steamGames?: {
    ok?: boolean
    data?: Array<unknown>
  }
  note?: string
}

type NetworkStatus = {
  vpn?: {
    ok?: boolean
    data?: {
      v2rayn_running?: boolean
      active_route?: string
      root?: string | null
    }
  }
  zapret?: {
    ok?: boolean
    data?: {
      process_running?: boolean
      service_state?: string
      installed_strategy?: string
    }
  }
}

type RemoteStatus = {
  mobileServer?: {
    running?: boolean
    localUrl?: string
    url?: string
    connectedClients?: number | unknown[]
  }
  cloudflareTunnel?: {
    running?: boolean
  }
}

type SmartClimateSensor = {
  id: string
  name: string
  online?: boolean
  temperature?: number | null
  humidity?: number | null
  battery?: number | null
  unit?: string
  error?: string
}

type SmartLightsStatus = {
  configured?: boolean
  sensors?: SmartClimateSensor[]
}

type ActivityFeedItem = {
  title?: string
  description?: string
  kind?: string
  time?: string
  timestamp?: number | string
}

type SystemStats = {
  memory?: {
    memoryPercent?: number
  }
  network?: {
    interface?: string
    mbps?: number
  }
  disk?: {
    usedPercent?: number
  }
  pcLoad?: {
    data?: {
      cpu_percent?: number
      network_mbps?: number
    }
  }
}

type DashboardData = {
  assistant?: AssistantStatus
  music?: MusicStatus
  profiles?: ProfilesStatus
  network?: NetworkStatus
  remote?: RemoteStatus
  smartLights?: SmartLightsStatus
  smartLightsFetchedAt?: number
  activity: ActivityFeedItem[]
  stats?: SystemStats
  lastError?: string
  moduleWarnings?: string[]
}

const activityItems = [
  { icon: Mic, title: 'Пятница', description: 'Команда выполнена', time: '15:41', tone: 'coral' },
  { icon: Music2, title: 'Музыка', description: 'Воспроизведение', time: '15:40', tone: 'coral' },
  { icon: Cloud, title: 'Сеть', description: 'VPN подключен', time: '15:39', tone: 'sand' },
  { icon: Gamepad2, title: 'Профили', description: 'Активирован: Рабочий', time: '15:38', tone: 'coral' },
  { icon: Smartphone, title: 'Mobile Remote', description: 'Устройство подключено', time: '15:37', tone: 'sand' },
]

const statRows = [
  { icon: Cpu, label: 'CPU', value: '18%', tone: 'coral', values: [2, 5, 4, 8, 6, 11, 7, 12, 9, 13, 7, 10, 6, 11, 5, 7] },
  { icon: MemoryStick, label: 'Память', value: '42%', tone: 'coral', values: [4, 9, 5, 13, 7, 14, 5, 16, 10, 7, 13, 5, 12, 8, 10, 6] },
  { icon: ArrowUp, label: 'Сеть', value: '120 Мбит/с', tone: 'sand', values: [3, 8, 7, 11, 5, 13, 9, 12, 8, 15, 6, 10, 8, 12, 9, 11] },
  { icon: HardDrive, label: 'Диск (C:)', value: '23%', tone: 'sand', values: [2, 4, 3, 6, 4, 7, 5, 8, 5, 7, 6, 9, 7, 8, 5, 6] },
]

export function DashboardPage({ bridgeState, onNavigate }: DashboardPageProps) {
  const { command, data, runAction, sendCommand, setCommand } = useDashboardBridge(bridgeState)

  return (
    <div className="hh-ref-main hh-dashboard-main">
      <section className="hh-ref-grid">
        <div className="hh-ref-left-grid">
          <div className="hh-ref-top-row">
            <FridayCard
              assistant={data.assistant}
              command={command}
              onCommandChange={setCommand}
              onSendCommand={sendCommand}
              onToggleListening={() => void runAction('assistant.toggleListening')}
            />
            <MusicCard music={data.music} onAction={runAction} />
          </div>
          <div className="hh-ref-bottom-row">
            <ProfilesCard profiles={data.profiles} onNavigate={onNavigate} />
            <NetworkCard network={data.network} onNavigate={onNavigate} />
            <RemoteCard remote={data.remote} onNavigate={onNavigate} />
          </div>
        </div>
        <div className="hh-ref-right-grid">
          <ActivityPanel items={data.activity} />
            <ClimatePanel smartLights={data.smartLights} fetchedAt={data.smartLightsFetchedAt} />
          <HealthPanel bridgeState={bridgeState} lastError={data.lastError} moduleWarnings={data.moduleWarnings ?? []} />
          <StatsPanel stats={data.stats} profiles={data.profiles} />
        </div>
      </section>
    </div>
  )
}

function useDashboardBridge(bridgeState: DashboardPageProps['bridgeState']) {
  const [data, setData] = useState<DashboardData>({ activity: [] })
  const [command, setCommand] = useState('')

  const mergeAssistantStatus = (
    base?: AssistantStatus | null,
    runtime?: AssistantRuntimeStatus | null,
  ): AssistantStatus | undefined => {
    if (!base && !runtime) {
      return undefined
    }
    return {
      ...(base ?? {}),
      listening: runtime?.listening ?? base?.listening,
      runtime: {
        ...(base?.runtime ?? {}),
        ...(runtime?.runtime ?? {}),
      },
    }
  }

  const loadDashboard = async () => {
    if (bridgeState === 'checking') {
      setData((current) => ({ ...current, lastError: undefined, moduleWarnings: [] }))
      return
    }

    if (bridgeState === 'offline') {
      setData((current) => ({ ...current, lastError: 'Backend offline' }))
      return
    }

    const [assistant, assistantRuntime, music, profiles, network, remote, smartLights, activity, stats] = await Promise.all([
      callDashboardBridge<AssistantStatus>('assistant.getStatus'),
      callDashboardBridge<AssistantRuntimeStatus>('assistant.getRuntimeStatus', {}, 2200),
      callDashboardBridge<MusicStatus>('music.getStatus', {}, 3600),
      callDashboardBridge<ProfilesStatus>('profiles.getStatus', {}, 4200),
      callDashboardBridge<NetworkStatus>('network.getStatus', {}, 4200),
      callDashboardBridge<RemoteStatus>('remote.getStatus', {}, 3600),
      callDashboardBridge<SmartLightsStatus>('smartLights.getStatus', {}, 4200),
      callDashboardBridge<{ items?: ActivityFeedItem[] }>('app.getActivity'),
      callDashboardBridge<SystemStats>('app.getSystemStats'),
    ])

    const moduleWarnings = [
      moduleWarning('Friday', assistant),
      moduleWarning('Music', music),
      moduleWarning('Profiles', profiles),
      moduleWarning('Network', network),
      moduleWarning('Remote', remote),
      moduleWarning('Smart lights', smartLights),
      moduleWarning('Activity', activity),
      moduleWarning('Stats', stats),
    ].filter(Boolean) as string[]

    setData((current) => ({
      assistant:
        mergeAssistantStatus(
          assistant.ok && assistant.data ? assistant.data : current.assistant,
          assistantRuntime.ok && assistantRuntime.data ? assistantRuntime.data : undefined,
        ) ?? current.assistant,
      music: music.ok && music.data ? music.data : current.music,
      profiles: profiles.ok && profiles.data ? profiles.data : current.profiles,
      network: network.ok && network.data ? network.data : current.network,
      remote: remote.ok && remote.data ? remote.data : current.remote,
      smartLights: smartLights.ok && smartLights.data ? smartLights.data : current.smartLights,
      smartLightsFetchedAt: smartLights.ok && smartLights.data ? Date.now() : current.smartLightsFetchedAt,
      activity: activity.ok && activity.data?.items ? activity.data.items : current.activity,
      stats: stats.ok && stats.data ? stats.data : current.stats,
      lastError: undefined,
      moduleWarnings,
    }))
  }

  const loadMusicStatus = async () => {
    if (bridgeState !== 'online') {
      return
    }
    const music = await callDashboardBridge<MusicStatus>('music.getStatus', {}, 3600)
    if (music.ok && music.data) {
      setData((current) => ({ ...current, music: music.data ?? undefined }))
    }
  }

  const loadAssistantStatus = async () => {
    if (bridgeState !== 'online') {
      return
    }
    const assistantRuntime = await callDashboardBridge<AssistantRuntimeStatus>('assistant.getRuntimeStatus', {}, 1200)
    const merged = mergeAssistantStatus(undefined, assistantRuntime.ok && assistantRuntime.data ? assistantRuntime.data : undefined)
    if (merged) {
      setData((current) => ({ ...current, assistant: mergeAssistantStatus(current.assistant, merged) ?? current.assistant }))
    }
  }

  useEffect(() => {
    void loadDashboard()
    const interval = window.setInterval(() => {
      void loadDashboard()
    }, 1000)

    return () => window.clearInterval(interval)
  }, [bridgeState])

  useEffect(() => {
    if (bridgeState !== 'online') {
      return undefined
    }
    const interval = window.setInterval(() => {
      void loadMusicStatus()
    }, 1000)

    return () => window.clearInterval(interval)
  }, [bridgeState])

  useEffect(() => {
    if (bridgeState !== 'online') {
      return undefined
    }
    const interval = window.setInterval(() => {
      void loadAssistantStatus()
    }, 180)

    return () => window.clearInterval(interval)
  }, [bridgeState])

  const runAction = async (method: string, payload: Record<string, unknown> = {}) => {
    const response = await callBridge(method, payload)
    if (!response.ok) {
      setData((current) => ({ ...current, lastError: response.error?.message ?? `${method} failed` }))
      return
    }
    await loadDashboard()
  }

  const sendCommand = async (text = command) => {
    const trimmed = text.trim()
    if (!trimmed) {
      return
    }
    setCommand('')
    await runAction('assistant.sendTextCommand', { text: trimmed })
  }

  return { command, data, runAction, sendCommand, setCommand }
}

function callDashboardBridge<T>(
  method: string,
  payload: Record<string, unknown> = {},
  timeoutMs = 2800,
): Promise<BridgeEnvelope<T>> {
  return new Promise((resolve) => {
    let settled = false
    const timeout = window.setTimeout(() => {
      if (settled) {
        return
      }
      settled = true
      resolve({
        ok: false,
        data: null,
        error: {
          code: 'DASHBOARD_REFRESH_TIMEOUT',
          message: `${method} did not answer during dashboard refresh.`,
        },
        meta: {
          method,
          timestamp: Date.now() / 1000,
          bridgeVersion: 'dashboard-client',
        },
      })
    }, timeoutMs)

    void callBridge<T>(method, payload).then((response) => {
      if (settled) {
        return
      }
      settled = true
      window.clearTimeout(timeout)
      resolve(response)
    })
  })
}

function moduleWarning<T>(label: string, response: BridgeEnvelope<T>) {
  return response.ok ? undefined : `${label}: ${response.error?.message ?? 'module did not answer'}`
}

function FridayCard({
  assistant,
  command,
  onCommandChange,
  onSendCommand,
  onToggleListening,
}: {
  assistant?: AssistantStatus
  command: string
  onCommandChange: (value: string) => void
  onSendCommand: (text?: string) => void
  onToggleListening: () => void
}) {
  const status = assistant?.listening ? 'Слушает' : assistant?.ready === false ? 'Ошибка' : 'Готова'
  const levelCount = 32
  const backendLevels = normalizeLevelCount(assistant?.runtime?.visualizerLevels, levelCount)
  const fallbackLevels = useFridayVisualizerFallback({
    active: true,
    preferredDeviceLabel: assistant?.runtime?.microphone,
  })
  const hasBackendSignal = Boolean(backendLevels?.some((level) => level > 0.02))
  const hasFallbackSignal = Boolean(fallbackLevels?.some((level) => level > 0.02))
  const levels = hasBackendSignal
    ? backendLevels ?? makeSilentLevels(levelCount)
    : hasFallbackSignal
      ? fallbackLevels ?? makeSilentLevels(levelCount)
      : makeSilentLevels(levelCount)
  const readoutSource = hasBackendSignal ? 'backend' : hasFallbackSignal ? 'визуализация' : 'тишина'
  const readoutLevel = hasBackendSignal
    ? Math.round((assistant?.runtime?.audioLevel ?? 0) * 100)
    : Math.round((fallbackLevels ? Math.max(...fallbackLevels) : 0) * 100)
  const microphoneLabel = assistant?.runtime?.microphone ? compactPath(String(assistant.runtime.microphone)) : 'Микрофон'
  const micGlow = 0.16 + readoutLevel / 125
  const micScale = 1 + readoutLevel / 650

  return (
      <Panel className="hh-ref-friday">
      <PanelHeader title="Пятница" subtitle={assistant?.ai?.provider ? `AI: ${assistant.ai.provider}` : 'Голосовой ассистент'} status={status} />
      <p className="hh-ref-audio-readout">
        {microphoneLabel} · {readoutSource} · уровень {readoutLevel}%
      </p>
      <div className="hh-ref-voice">
        <VoiceWave levels={levels} />
        <button
          className="hh-ref-mic"
          onClick={() => {
            onToggleListening()
          }}
          type="button"
          aria-label="Пятница"
          aria-pressed={assistant?.listening ? 'true' : 'false'}
          style={
            assistant?.listening
              ? {
                  transform: `scale(${micScale})`,
                  boxShadow: `0 0 0 1px rgba(230, 95, 85, 0.42), 0 0 ${18 + readoutLevel / 3}px rgba(230, 95, 85, ${micGlow})`,
                  background: '#171111',
                }
              : undefined
          }
        >
          <Mic aria-hidden="true" />
        </button>
        <VoiceWave levels={levels} mirror />
      </div>
      <div className="hh-ref-divider" />
      <p className="hh-ref-section-label">Быстрые команды</p>
      <div className="hh-ref-command-row">
        <button className="primary" onClick={() => onSendCommand('Открой Telegram')} type="button">
          <Send aria-hidden="true" />
          <span>Открыть Telegram</span>
        </button>
        <button onClick={() => onSendCommand('Запусти Discord')} type="button">
          <Gamepad2 aria-hidden="true" />
          <span>Запустить Discord</span>
        </button>
        <button onClick={() => onSendCommand('Активируй рабочий профиль')} type="button">
          <BriefcaseBusiness aria-hidden="true" />
          <span>Рабочий режим</span>
        </button>
      </div>
      <form
        className="hh-ref-input"
        onSubmit={(event) => {
          event.preventDefault()
          onSendCommand(command)
        }}
      >
        <input
          aria-label="Команда Пятнице"
          onChange={(event) => onCommandChange(event.target.value)}
          placeholder="Скажите команду..."
          value={command}
        />
        <button aria-label="Отправить команду" type="submit">
          <Send aria-hidden="true" />
        </button>
      </form>
    </Panel>
  )
}

function MusicCard({ music, onAction }: { music?: MusicStatus; onAction: (method: string, payload?: Record<string, unknown>) => void }) {
  const track = music?.currentTrack
  const title = track?.title || 'A Moment Apart'
  const artist = track?.artist || (track?.path ? 'Local library' : 'ODESZA')
  const duration = music?.durationMs || track?.durationMs || track?.duration_ms || 261000
  const position = music?.positionMs ?? 165000
  const progress = duration ? Math.max(0, Math.min(100, Math.round((position / duration) * 100))) : 0
  const playing = String(music?.state ?? '').toLowerCase().includes('play')
  const musicLevels = useMusicLevels({
    durationMs: duration,
    playing,
    positionMs: position,
    trackKey: track?.path || title,
    visualizer: music?.visualizer,
    volume: music?.volume ?? 70,
  })

  return (
    <Panel className="hh-ref-music">
      <div className="hh-ref-music-top">
        <PanelHeader title="Музыка" subtitle="Локальный плеер" />
        <button className="hh-ref-device" onClick={() => onAction('music.setOutputDevice', { device: music?.outputDevice })} type="button">
          <Volume2 aria-hidden="true" />
          {music?.outputDevice || 'Динамики (Realtek)'}
          <span>⌄</span>
        </button>
      </div>
      <div className="hh-ref-player">
        <div className="hh-ref-album">
          <span />
        </div>
        <div className="hh-ref-track">
          <h3>{title}</h3>
          <p>{artist}</p>
          <span>{track?.path ? compactPath(track.path) : title}</span>
          <div className="hh-ref-progress">
            <small>{formatTime(position)}</small>
            <div>
              <span style={{ width: `${progress}%` }} />
            </div>
            <small>{formatTime(duration)}</small>
          </div>
        </div>
      </div>
      <div className="hh-ref-controls">
        <Shuffle aria-hidden="true" />
        <button className="hh-ref-inline-control" onClick={() => onAction('music.previousTrack')} type="button" aria-label="Previous track">
          <Rewind aria-hidden="true" />
        </button>
        <button type="button" aria-label={playing ? 'Pause' : 'Play'} onClick={() => onAction('music.pauseResume')}>
          {playing ? <Pause aria-hidden="true" /> : <Play aria-hidden="true" />}
        </button>
        <button className="hh-ref-inline-control" onClick={() => onAction('music.nextTrack')} type="button" aria-label="Next track">
          <Play aria-hidden="true" />
        </button>
        <Repeat2 aria-hidden="true" />
      </div>
      <MusicVisualizer levels={musicLevels} />
    </Panel>
  )
}

function ActivityPanel({ items }: { items: ActivityFeedItem[] }) {
  const renderedItems = normalizeActivity(items)

  return (
    <Panel className="hh-ref-activity">
      <h2>{'Последняя активность'}</h2>
      <div className="hh-ref-activity-list">
        {renderedItems.map((item) => (
          <div className="hh-ref-activity-item" key={`${item.title}-${item.time}`}>
            <span className={item.tone}>
              <item.icon aria-hidden="true" />
            </span>
            <div>
              <strong>{item.title}</strong>
              <p>{item.description}</p>
            </div>
            <small>{item.time}</small>
          </div>
        ))}
      </div>
    </Panel>
  )
}

function ProfilesCard({ profiles, onNavigate }: { profiles?: ProfilesStatus; onNavigate: (page: PageId) => void }) {
  const activeProfile = profiles?.activeProfile
  const cpu = percentValue(profiles?.pcLoad?.data?.cpu_percent, 0)
  const gpu = percentValue(profiles?.pcLoad?.data?.gpu_percent, 0)
  const workAppsCount = profiles?.workApps?.ok && Array.isArray(profiles.workApps.data) ? profiles.workApps.data.length : 0
  const steamGamesCount = profiles?.steamGames?.ok && Array.isArray(profiles.steamGames.data) ? profiles.steamGames.data.length : 0
  const modeLabel = activeProfile === 'work'
    ? 'Рабочий'
    : activeProfile === 'game'
      ? 'Игровой'
      : 'Не определён'
  const modeSubtitle = activeProfile
    ? 'Активен сейчас'
    : 'Режим не подтверждён backend'

  return (
    <Panel className="hh-ref-profiles">
      <PanelHeader
        title={'Профили'}
        subtitle={'Управление режимами'}
      />
      <div className="hh-ref-profile-meta">
        <div>
          <span>{'Активный режим'}</span>
          <strong>{modeLabel}</strong>
          <p>{modeSubtitle}</p>
        </div>
        <div>
          <span>{'Нагрузка'}</span>
          <strong>{cpu}% CPU / {gpu}% GPU</strong>
          <p>{`${workAppsCount} рабочих приложений, ${steamGamesCount} игр`}</p>
        </div>
      </div>
      <ModeRow
        icon={BriefcaseBusiness}
        title={'Рабочий'}
        subtitle={
          activeProfile === 'work'
            ? 'Активен сейчас'
            : `Рабочих приложений: ${workAppsCount}`
        }
        active={activeProfile === 'work'}
      />
      <ModeRow
        icon={Gamepad2}
        title={'Игровой'}
        subtitle={
          activeProfile === 'game'
            ? 'Активен сейчас'
            : `Игр в библиотеке: ${steamGamesCount}`
        }
        active={activeProfile === 'game'}
      />
      <div className="hh-ref-summary-grid">
        <SummaryTile label="CPU" value={`${cpu}%`} tone="coral" />
        <SummaryTile label="GPU" value={`${gpu}%`} tone="sand" />
        <SummaryTile label="Рабочие" value={String(workAppsCount)} />
        <SummaryTile label="Игры" value={String(steamGamesCount)} />
      </div>
      <div className="hh-ref-card-bottom">
        <button onClick={() => onNavigate('profiles')} type="button">{'Настроить профили'}</button>
        <ShieldPlus aria-hidden="true" />
      </div>
    </Panel>
  )
}

function NetworkCard({ network, onNavigate }: { network?: NetworkStatus; onNavigate: (page: PageId) => void }) {
  const vpn = network?.vpn?.data
  const zapret = network?.zapret?.data
  const tunnelActive = false
  const zapretServiceState = String(zapret?.service_state ?? '').trim().toLowerCase()
  const zapretActive =
    Boolean(zapret?.process_running) ||
    zapretServiceState === 'running' ||
    zapretServiceState === 'active'
  const zapretStatus = zapretActive ? 'Активен' : 'Отключено'

  return (
    <Panel className="hh-ref-network-card">
      <PanelHeader title="Сеть" subtitle="Сетевые соединения" />
      <ServiceLine icon={Cloud} title="VPN" subtitle={vpn?.active_route || 'WireGuard'} status={vpn?.v2rayn_running ? 'Подключено' : 'Отключено'} active={vpn?.v2rayn_running} />
      <ServiceLine icon={Network} title="Zapret" subtitle="DPI обход" status={zapretStatus} active={zapretActive} />
      <ServiceLine icon={Settings} title="Tunnel" subtitle="Cloudflare Tunnel" status={tunnelActive ? 'Активен' : 'Отключено'} active={tunnelActive} />
      <div className="hh-ref-summary-grid">
        <SummaryTile label="Root" value={vpn?.root ? 'Найден' : 'Нет'} tone={vpn?.root ? 'sand' : 'muted'} />
        <SummaryTile label="Маршрут" value={compactLabel(vpn?.active_route || 'Не выбран')} />
        <SummaryTile label="Zapret" value={compactLabel(zapret?.installed_strategy || 'Не установлен')} />
        <SummaryTile label="Tunnel" value={tunnelActive ? 'On' : 'Off'} tone={tunnelActive ? 'coral' : 'muted'} />
      </div>
      <div className="hh-ref-card-bottom">
        <button onClick={() => onNavigate('network')} type="button">Настройки сети</button>
        <ShieldPlus aria-hidden="true" />
      </div>
    </Panel>
  )
}

function RemoteCard({ remote, onNavigate }: { remote?: RemoteStatus; onNavigate: (page: PageId) => void }) {
  const mobile = remote?.mobileServer
  const connectedClients = Array.isArray(mobile?.connectedClients) ? mobile.connectedClients.length : mobile?.connectedClients

  return (
    <Panel className="hh-ref-remote">
      <PanelHeader title="Mobile Remote" subtitle="Веб-пульт управления" />
      <div className="hh-ref-device-card">
        <Smartphone aria-hidden="true" />
        <div>
          <strong>{connectedClients ? `${connectedClients} client` : 'Mobile server'}</strong>
          <p>{mobile?.localUrl || mobile?.url || '192.168.1.105'}</p>
          <span>{mobile?.running ? 'Подключено' : 'Отключено'}</span>
        </div>
        <span className="dots">⋮</span>
      </div>
      <p className="hh-ref-section-label">Быстрые действия</p>
      <div className="hh-ref-remote-actions">
        <button onClick={() => onNavigate('music')} type="button">
          <Play aria-hidden="true" />
          Медиа
        </button>
        <button onClick={() => onNavigate('remote')} type="button">
          <Monitor aria-hidden="true" />
          Рабочий стол
        </button>
        <button onClick={() => onNavigate('remote')} type="button">
          <Folder aria-hidden="true" />
          Файлы
        </button>
        <button onClick={() => onNavigate('remote')} type="button">
          <TerminalSquare aria-hidden="true" />
          Терминал
        </button>
      </div>
      <div className="hh-ref-summary-grid hh-ref-remote-summary">
        <SummaryTile label="Клиенты" value={String(connectedClients || 0)} tone={connectedClients ? 'coral' : 'muted'} />
        <SummaryTile label="Cloudflare" value={remote?.cloudflareTunnel?.running ? 'On' : 'Off'} tone={remote?.cloudflareTunnel?.running ? 'coral' : 'muted'} />
        <SummaryTile label="Адрес" value={compactLabel(mobile?.localUrl || mobile?.url || 'Локальный')} />
        <SummaryTile label="Статус" value={mobile?.running ? 'Готов' : 'Ожидание'} tone={mobile?.running ? 'sand' : 'muted'} />
      </div>
      <button className="hh-ref-open-remote" onClick={() => onNavigate('remote')} type="button">
        Открыть Remote
        <ExternalLink aria-hidden="true" />
      </button>
    </Panel>
  )
}

function HealthPanel({
  bridgeState,
  lastError,
  moduleWarnings,
}: {
  bridgeState: DashboardPageProps['bridgeState']
  lastError?: string
  moduleWarnings: string[]
}) {
  const ok = bridgeState === 'online'
  const statusText = ok
    ? 'Все системы работают'
    : bridgeState === 'checking'
      ? 'Bridge подключается'
      : 'Bridge требует внимания'
  const warningCount = moduleWarnings.length
  const detailsText = lastError
    ? compactPath(lastError)
    : warningCount
      ? `${warningCount} ${pluralizeRu(warningCount, ['модуль', 'модуля', 'модулей'])} отвеча${warningCount === 1 ? 'ет' : 'ют'} медленно`
      : 'Статусы обновляются через backend'

  return (
    <Panel className="hh-ref-health">
      <div>
        <h2>Здоровье системы</h2>
        <p>
          <span className="hh-ref-status-dot" />
          {statusText}
        </p>
        <p>
          <span className="muted-dot" />
          {detailsText}
        </p>
      </div>
      <ShieldPlus aria-hidden="true" />
    </Panel>
  )
}

function ClimatePanel({ smartLights, fetchedAt }: { smartLights?: SmartLightsStatus; fetchedAt?: number }) {
  const sensor = smartLights?.sensors?.[0]
  const temperature =
    typeof sensor?.temperature === 'number' ? `${sensor.temperature.toFixed(1)}${sensor.unit || '°C'}` : '—'
  const humidity = typeof sensor?.humidity === 'number' ? `${Math.round(sensor.humidity)}%` : '—'
  const battery = typeof sensor?.battery === 'number' ? `${Math.round(sensor.battery)}%` : '—'
  const online = smartLights?.configured && sensor?.online !== false
  const secondsAgo = fetchedAt ? Math.max(0, Math.round((Date.now() - fetchedAt) / 1000)) : null
  const refreshText = online
    ? typeof secondsAgo === 'number'
      ? `Обновлено ${secondsAgo} ${pluralizeRu(secondsAgo, ['секунду', 'секунды', 'секунд'])} назад`
      : 'Показания обновлены'
    : smartLights?.configured
      ? 'Датчик не в сети'
      : 'SmartLife не настроен'

  return (
    <Panel className="hh-ref-climate">
      <div>
        <h2>Климат</h2>
        <p>
          <span className="hh-ref-status-dot" />
          {sensor?.name || 'Датчик SmartLife'}
        </p>
        <p>
          <span className="muted-dot" />
          {refreshText}
        </p>
      </div>
      <div className="hh-ref-climate-metrics">
        <div className="hh-ref-climate-chip">
          <Thermometer aria-hidden="true" />
          <strong>{temperature}</strong>
        </div>
        <div className="hh-ref-climate-chip sand">
          <Droplets aria-hidden="true" />
          <strong>{humidity}</strong>
        </div>
        <div className="hh-ref-climate-battery">Батарея: {battery}</div>
      </div>
    </Panel>
  )
}

function SummaryTile({
  label,
  value,
  tone = 'default',
}: {
  label: string
  value: string
  tone?: 'default' | 'coral' | 'sand' | 'muted'
}) {
  return (
    <div className={`hh-ref-summary-tile ${tone}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  )
}

function pluralizeRu(count: number, forms: [string, string, string]) {
  const abs = Math.abs(count) % 100
  const last = abs % 10
  if (abs > 10 && abs < 20) {
    return forms[2]
  }
  if (last > 1 && last < 5) {
    return forms[1]
  }
  if (last === 1) {
    return forms[0]
  }
  return forms[2]
}

function StatsPanel({ stats, profiles }: { stats?: SystemStats; profiles?: ProfilesStatus }) {
  const cpu = percentValue(stats?.pcLoad?.data?.cpu_percent ?? profiles?.pcLoad?.data?.cpu_percent, 18)
  const memory = percentValue(stats?.memory?.memoryPercent, 42)
  const network = Number(stats?.pcLoad?.data?.network_mbps ?? stats?.network?.mbps ?? 0)
  const disk = percentValue(stats?.disk?.usedPercent, 23)
  const networkLabel = network >= 10 ? `${Math.round(network)} Мбит/с` : `${network.toFixed(1)} Мбит/с`
  const rows = [
    { ...statRows[0], value: `${cpu}%`, values: sparkline(cpu) },
    { ...statRows[1], value: `${memory}%`, values: sparkline(memory) },
    { ...statRows[2], value: networkLabel, values: sparkline(Math.min(100, Math.max(1, network * 2))) },
    { ...statRows[3], value: `${disk}%`, values: sparkline(disk) },
  ]

  return (
    <Panel className="hh-ref-stats">
      <h2>Быстрые показатели</h2>
      <div className="hh-ref-stat-list">
        {rows.map((row) => (
          <div className="hh-ref-stat-row" key={row.label}>
            <row.icon aria-hidden="true" />
            <strong>{row.label}</strong>
            <span>{row.value}</span>
            <MiniGraph tone={row.tone} values={row.values} />
          </div>
        ))}
      </div>
    </Panel>
  )
}

function Panel({ className = '', children }: { className?: string; children: React.ReactNode }) {
  return <section className={`hh-ref-panel ${className}`}>{children}</section>
}

function PanelHeader({ title, subtitle, status }: { title: string; subtitle: string; status?: string }) {
  return (
    <div className="hh-ref-panel-header">
      <div>
        <h2>{title}</h2>
        <p>{subtitle}</p>
      </div>
      {status ? (
        <span className="hh-ref-ready">
          <i />
          {status}
        </span>
      ) : null}
    </div>
  )
}

function ModeRow({
  icon: Icon,
  title,
  subtitle,
  active,
}: {
  icon: typeof BriefcaseBusiness
  title: string
  subtitle: string
  active?: boolean
}) {
  return (
    <div className="hh-ref-mode-row">
      <Icon aria-hidden="true" />
      <div>
        <strong>{title}</strong>
        <p>{subtitle}</p>
      </div>
      <span className={active ? 'toggle on' : 'toggle'} />
    </div>
  )
}

function ServiceLine({
  icon: Icon,
  title,
  subtitle,
  status,
  active,
}: {
  icon: typeof Cloud
  title: string
  subtitle: string
  status: string
  active?: boolean
}) {
  return (
    <div className="hh-ref-service-row">
      <Icon aria-hidden="true" />
      <div>
        <strong>{title}</strong>
        <p>{subtitle}</p>
      </div>
      <span className={active ? 'active' : ''}>{status}</span>
    </div>
  )
}

function makeSilentLevels(count: number) {
  return Array.from({ length: count }, () => 0.08)
}

function useFridayVisualizerFallback({
  active,
  preferredDeviceLabel,
}: {
  active: boolean
  preferredDeviceLabel?: string
}) {
  const [levels, setLevels] = useState<number[] | undefined>(undefined)

  useEffect(() => {
    if (!active || typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
      setLevels(undefined)
      return undefined
    }

    let disposed = false
    let stream: MediaStream | null = null
    let audioContext: AudioContext | null = null
    let analyser: AnalyserNode | null = null
    let source: MediaStreamAudioSourceNode | null = null
    let raf = 0

    const normalizeLabel = (value?: string | null) =>
      String(value ?? '')
        .replace(/^\d+\s*:\s*/, '')
        .trim()
        .toLowerCase()

    const selectDeviceId = async () => {
      const initial = await navigator.mediaDevices.getUserMedia({ audio: true })
      initial.getTracks().forEach((track) => track.stop())
      const devices = await navigator.mediaDevices.enumerateDevices()
      const preferred = normalizeLabel(preferredDeviceLabel)
      const matched = devices.find((device) => device.kind === 'audioinput' && normalizeLabel(device.label).includes(preferred))
      return matched?.deviceId
    }

    const start = async () => {
      try {
        const deviceId = await selectDeviceId()
        if (disposed) {
          return
        }
        stream = await navigator.mediaDevices.getUserMedia({
          audio: deviceId ? { deviceId: { exact: deviceId }, echoCancellation: false, noiseSuppression: false, autoGainControl: false } : true,
        })
        if (disposed) {
          stream.getTracks().forEach((track) => track.stop())
          return
        }
        audioContext = new window.AudioContext()
        await audioContext.resume()
          analyser = audioContext.createAnalyser()
        analyser.fftSize = 1024
        analyser.smoothingTimeConstant = 0.18
        source = audioContext.createMediaStreamSource(stream)
        source.connect(analyser)
        const timeData = new Float32Array(analyser.fftSize)

        const tick = () => {
          if (disposed || !analyser) {
            return
          }
          analyser.getFloatTimeDomainData(timeData)
          const bucketCount = 32
          const bucketSize = Math.max(1, Math.floor(timeData.length / bucketCount))
          const next = Array.from({ length: bucketCount }, (_, index) => {
            const startIndex = index * bucketSize
            const endIndex = Math.min(timeData.length, startIndex + bucketSize)
            let peak = 0
            let total = 0
            for (let i = startIndex; i < endIndex; i += 1) {
              const sample = Math.abs(timeData[i] ?? 0)
              peak = Math.max(peak, sample)
              total += sample * sample
            }
            const rms = Math.sqrt(total / Math.max(1, endIndex - startIndex))
            const envelope = Math.min(1, peak * 5.4 + rms * 8.1)
            const centerDistance = Math.abs(index / Math.max(1, bucketCount - 1) - 0.5)
            const centerBias = 1 - centerDistance * 0.8
            return Math.max(0.03, Math.pow(envelope * centerBias, 0.72))
          })
          setLevels((current) =>
            next.map((level, index) => {
              const previous = current?.[index] ?? 0.03
              const attack = level > previous ? 0.88 : 0.28
              return Math.max(0.03, Math.min(1, previous * (1 - attack) + level * attack))
            }),
          )
          raf = window.requestAnimationFrame(tick)
        }

        tick()
      } catch {
        setLevels(undefined)
      }
    }

    void start()

    return () => {
      disposed = true
      if (raf) {
        window.cancelAnimationFrame(raf)
      }
      source?.disconnect()
      analyser?.disconnect()
      stream?.getTracks().forEach((track) => track.stop())
      void audioContext?.close()
    }
  }, [active, preferredDeviceLabel])

  return levels
}

function useMusicLevels({
  durationMs,
  playing,
  positionMs,
  trackKey,
  visualizer,
  volume,
}: {
  durationMs: number
  playing: boolean
  positionMs: number
  trackKey: string
  visualizer?: MusicStatus['visualizer']
  volume: number
}) {
  const [levels, setLevels] = useState<number[]>(() => normalizeLevelCount(visualizer?.levels, 86) ?? makeMusicFallbackLevels(86, volume, 0, playing))
  const basePositionRef = useRef(positionMs)
  const baseTimeRef = useRef(performance.now())

  useEffect(() => {
    basePositionRef.current = visualizer?.positionMs ?? positionMs
    baseTimeRef.current = performance.now()
  }, [positionMs, trackKey, visualizer?.positionMs])

  useEffect(() => {
    let frame = 0
    let raf = 0
    const tick = () => {
      frame += 1
      const analyzed = visualizer?.trackLevels?.length
        ? sampleTrackLevels({
            count: 86,
            durationMs: visualizer.durationMs || durationMs,
            frame,
            levels: visualizer.trackLevels,
            levelsPerSecond: visualizer.levelsPerSecond,
            playing,
            startMs: basePositionRef.current,
            startTime: baseTimeRef.current,
          })
        : normalizeLevelCount(visualizer?.levels, 86)

      setLevels(analyzed ?? makeMusicFallbackLevels(86, volume, frame, playing))
      raf = window.requestAnimationFrame(tick)
    }
    tick()
    return () => window.cancelAnimationFrame(raf)
  }, [durationMs, playing, trackKey, visualizer, volume])

  return levels
}

function makeMusicFallbackLevels(count: number, volume: number, frame: number, playing: boolean) {
  const energy = playing ? Math.max(0.64, Math.min(1.15, volume / 82)) : 0.82
  const motion = frame
  return Array.from({ length: count }, (_, index) => {
    const bass = Math.sin(index * 0.34 + motion * 0.2) * 0.42
    const mids = Math.sin(index * 1.05 - motion * 0.16) * 0.26
    const sparkle = Math.sin(index * 2.62 + motion * 0.27) * 0.14
    const beat = Math.max(0, Math.sin(motion * 0.31 + index * 0.08)) * 0.22
    const centerLift = 1 - Math.abs(index / Math.max(1, count - 1) - 0.5) * 0.32
    const level = (0.48 + bass + mids + sparkle + beat) * centerLift * energy
    return Math.max(0.18, Math.min(1, level))
  })
}

function normalizeLevelCount(levels: number[] | undefined, count: number) {
  if (!levels?.length) {
    return undefined
  }
  if (levels.length === count) {
    return levels.map((level) => clampLevel(level))
  }
  return Array.from({ length: count }, (_, index) => {
    const sourceIndex = Math.round((index / Math.max(1, count - 1)) * (levels.length - 1))
    return clampLevel(levels[sourceIndex] ?? 0)
  })
}

function sampleTrackLevels({
  count,
  durationMs,
  frame,
  levels,
  levelsPerSecond,
  playing,
  startMs,
  startTime,
}: {
  count: number
  durationMs: number
  frame: number
  levels: number[]
  levelsPerSecond?: number
  playing: boolean
  startMs: number
  startTime: number
}) {
  if (!levels.length) {
    return undefined
  }

  const elapsedMs = playing ? performance.now() - startTime : 0
  const currentMs = Math.max(0, Math.min(durationMs || Number.MAX_SAFE_INTEGER, startMs + elapsedMs))
  const rate = levelsPerSecond && levelsPerSecond > 0 ? levelsPerSecond : levels.length / Math.max(1, (durationMs || 1) / 1000)
  const startIndex = Math.floor((currentMs / 1000) * rate)
  return Array.from({ length: count }, (_, index) => {
    const lookAhead = Math.floor(index * 1.45)
    const pulse = playing ? Math.sin(frame * 0.22 + index * 0.37) * 0.035 : 0
    return clampLevel((levels[startIndex + lookAhead] ?? 0) * 1.18 + pulse)
  })
}

function clampLevel(level: number) {
  return Math.max(0, Math.min(1, Number.isFinite(level) ? level : 0))
}

function VoiceWave({ levels, mirror }: { levels: number[]; mirror?: boolean }) {
  const rendered = shapeVoiceLevels(mirror ? [...levels].reverse() : levels)
  const width = 168
  const height = 68
  const centerY = height / 2
  const step = width / Math.max(1, rendered.length)

  return (
    <svg className="hh-ref-voice-svg live" viewBox={`0 0 ${width} ${height}`} aria-hidden="true" preserveAspectRatio="none">
      <line className="hh-ref-voice-center" x1="0" x2={width} y1={centerY} y2={centerY} />
      {rendered.map((level, index) => {
        const edgeDistance = Math.abs(index / Math.max(1, rendered.length - 1) - 0.5)
        const centerBias = 1 - edgeDistance * 1.28
        const barHeight = Math.max(5, Math.min(60, 5 + level * 54 + centerBias * 7))
        const x = step * index + step * 0.5
        const y1 = centerY - barHeight / 2
        const y2 = centerY + barHeight / 2
        const thickness = 1.8 + level * 1.9 + centerBias * 0.85
        const opacity = 0.34 + level * 0.58 + centerBias * 0.08
        const hot = level > 0.36
        const stroke = hot ? '#ff9b8e' : level > 0.18 ? '#ff766a' : '#d85b52'
        return (
          <line
            key={index}
            opacity={opacity}
            stroke={stroke}
            strokeWidth={thickness}
            x1={x}
            x2={x}
            y1={y1}
            y2={y2}
          />
        )
      })}
    </svg>
  )
}

function shapeVoiceLevels(levels: number[]) {
  return levels.map((level, index, array) => {
    const previous = array[index - 1] ?? level
    const current = level
    const next = array[index + 1] ?? level
    const smoothed = previous * 0.18 + current * 0.64 + next * 0.18
    const edgeDistance = Math.abs(index / Math.max(1, array.length - 1) - 0.5)
    const centerWeight = 1 - edgeDistance * 1.05
    const breathing = 0.04 + centerWeight * 0.04
    const shaped = smoothed * (0.94 + centerWeight * 0.3)
    return clampLevel(Math.max(breathing, shaped))
  })
}

function MusicVisualizer({ levels }: { levels: number[] }) {
  const width = 860
  const height = 42
  const center = height / 2
  const points = levels.map((level, index) => {
    const x = (index / Math.max(1, levels.length - 1)) * width
    const y = center - Math.max(3, Math.min(18, level * 17))
    return { x, y }
  })
  const bottomPoints = points.map((point) => ({ x: point.x, y: center + (center - point.y) * 0.82 }))
  const topLine = smoothPath(points)
  const bottomLine = smoothPath(bottomPoints)
  const ribbonPath = `${topLine} L ${bottomPoints[bottomPoints.length - 1]?.x ?? width} ${bottomPoints[bottomPoints.length - 1]?.y ?? center} ${bottomPoints
    .slice()
    .reverse()
    .map((point, index, array) => {
      if (index === 0) {
        return ''
      }
      const previous = array[index - 1]
      const cx = (previous.x + point.x) / 2
      const cy = (previous.y + point.y) / 2
      return `Q ${previous.x.toFixed(1)} ${previous.y.toFixed(1)} ${cx.toFixed(1)} ${cy.toFixed(1)}`
    })
    .join(' ')} Z`

  return (
    <svg className="hh-ref-music-wave live" viewBox={`0 0 ${width} ${height}`} aria-hidden="true" preserveAspectRatio="none">
      <defs>
        <linearGradient id="hh-music-wave-fill" x1="0%" x2="100%" y1="0%" y2="0%">
          <stop offset="0%" stopColor="#e96359" stopOpacity="0.38" />
          <stop offset="48%" stopColor="#ff756b" stopOpacity="0.82" />
          <stop offset="100%" stopColor="#e96359" stopOpacity="0.38" />
        </linearGradient>
        <linearGradient id="hh-music-wave-stroke" x1="0%" x2="100%" y1="0%" y2="0%">
          <stop offset="0%" stopColor="#d94d45" />
          <stop offset="50%" stopColor="#ff756b" />
          <stop offset="100%" stopColor="#d94d45" />
        </linearGradient>
      </defs>
      <path className="hh-ref-music-ribbon" d={ribbonPath} />
      <path className="hh-ref-music-line top" d={topLine} />
      <path className="hh-ref-music-line bottom" d={bottomLine} />
      <line className="hh-ref-music-center" x1="0" x2={width} y1={center} y2={center} />
    </svg>
  )
}

function smoothPath(points: Array<{ x: number; y: number }>) {
  if (!points.length) {
    return ''
  }

  return points
    .map((point, index) => {
      if (index === 0) {
        return `M ${point.x.toFixed(1)} ${point.y.toFixed(1)}`
      }
      const previous = points[index - 1]
      const cx = (previous.x + point.x) / 2
      const cy = (previous.y + point.y) / 2
      return `Q ${previous.x.toFixed(1)} ${previous.y.toFixed(1)} ${cx.toFixed(1)} ${cy.toFixed(1)}`
    })
    .join(' ')
}

function MiniGraph({ values, tone }: { values: number[]; tone: string }) {
  const points = values.map((value, index) => `${index * 5},${22 - value}`).join(' ')
  return (
    <svg className={`hh-ref-mini ${tone}`} viewBox="0 0 78 24" aria-hidden="true">
      <polyline points={points} />
    </svg>
  )
}

function normalizeActivity(items: ActivityFeedItem[]) {
  if (!items.length) {
    return activityItems
  }

  return items.slice(0, 5).map((item, index) => {
    const kind = `${item.kind ?? item.title ?? ''}`.toLowerCase()
    const icon = kind.includes('music')
      ? Music2
      : kind.includes('network') || kind.includes('vpn')
        ? Cloud
        : kind.includes('profile')
          ? Gamepad2
          : kind.includes('remote')
            ? Smartphone
            : Mic

    return {
      icon,
      title: item.title || activityItems[index]?.title || 'Holy Hub',
      description: item.description || activityItems[index]?.description || 'Событие backend',
      time: formatActivityTime(item.time ?? item.timestamp),
      tone: kind.includes('network') || kind.includes('remote') ? 'sand' : 'coral',
    }
  })
}

function formatActivityTime(value: unknown) {
  if (typeof value === 'string' && value.length <= 5) {
    return value
  }
  if (typeof value === 'string' && /^\d{2}:\d{2}:\d{2}$/.test(value)) {
    return value.slice(0, 5)
  }
  const date = typeof value === 'number' ? new Date(value * 1000) : value ? new Date(String(value)) : new Date()
  if (Number.isNaN(date.getTime())) {
    return '--:--'
  }
  return new Intl.DateTimeFormat('ru-RU', { hour: '2-digit', minute: '2-digit' }).format(date)
}

function formatTime(milliseconds = 0) {
  const totalSeconds = Math.max(0, Math.floor(milliseconds / 1000))
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60
  return `${minutes}:${seconds.toString().padStart(2, '0')}`
}

function percentValue(value: unknown, fallback: number) {
  return typeof value === 'number' && Number.isFinite(value) ? Math.max(0, Math.min(100, Math.round(value))) : fallback
}

function sparkline(seed: number) {
  return Array.from({ length: 16 }, (_, index) => {
    const wave = Math.sin(index * 0.9 + seed / 10) * 5
    const ripple = Math.sin(index * 1.7) * 3
    return Math.max(2, Math.min(20, Math.round(seed / 7 + wave + ripple + 8)))
  })
}

function compactPath(value: string) {
  if (value.length <= 28) {
    return value
  }
  return `...${value.slice(-25)}`
}

function compactLabel(value: string) {
  if (value.length <= 18) {
    return value
  }
  return `${value.slice(0, 15)}…`
}
