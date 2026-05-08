import {
  AlertTriangle,
  BriefcaseBusiness,
  Cpu,
  Gamepad2,
  Gauge,
  Play,
  Search,
  ShieldCheck,
  XCircle,
} from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import {
  ActionButton,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  MetricRow,
  ProgressBar,
  SectionHeader,
  StatusChip,
} from '@/components/ui'
import { callBridge } from '@/lib/bridgeClient'

type StatusTone = 'success' | 'warning' | 'danger' | 'neutral' | 'accent'
type ActiveMode = 'work' | 'game' | 'unknown' | 'error'

type WorkApp = {
  app_id?: string
  title?: string
  path?: string
  icon_text?: string
}

type SteamGame = {
  app_id?: string
  name?: string
  install_dir?: string
  library_path?: string
  icon_path?: string
}

type PcLoadStatus = {
  cpu_percent?: number | null
  gpu_percent?: number | null
  miner_warning?: string
  suspicious_processes?: string[]
}

type SafeCall<T> = {
  ok?: boolean
  data?: T
  error?: {
    code?: string
    message?: string
  } | null
}

type ProfilesStatus = {
  pcLoad?: SafeCall<PcLoadStatus>
  workApps?: SafeCall<WorkApp[]>
  steamGames?: SafeCall<SteamGame[]>
  activeProfile?: ActiveMode | null
  note?: string
}

export function ProfilesPage() {
  const [status, setStatus] = useState<ProfilesStatus | null>(null)
  const [workApps, setWorkApps] = useState<WorkApp[]>([])
  const [steamGames, setSteamGames] = useState<SteamGame[]>([])
  const [gameFilter, setGameFilter] = useState('')
  const [activeMode, setActiveMode] = useState<ActiveMode>('unknown')
  const [isLoading, setIsLoading] = useState(true)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  const loadProfiles = async () => {
    setIsLoading(true)
    setError('')
    setNotice('')

    const [statusResponse, workAppsResponse, steamGamesResponse] = await Promise.all([
      callBridge<ProfilesStatus>('profiles.getStatus'),
      callBridge<WorkApp[]>('profiles.getWorkApps'),
      callBridge<SteamGame[]>('profiles.getSteamGames'),
    ])

    if (!statusResponse.ok || !statusResponse.data) {
      setStatus(null)
      setWorkApps(workAppsResponse.ok && Array.isArray(workAppsResponse.data) ? workAppsResponse.data : [])
      setSteamGames(steamGamesResponse.ok && Array.isArray(steamGamesResponse.data) ? steamGamesResponse.data : [])
      setActiveMode('error')
      setError(statusResponse.error?.message ?? 'Не удалось получить статус профилей.')
      setIsLoading(false)
      return
    }

    const payload = statusResponse.data
    setStatus(payload)
    setWorkApps(
      workAppsResponse.ok && Array.isArray(workAppsResponse.data)
        ? workAppsResponse.data
        : payload.workApps?.ok && payload.workApps.data
          ? payload.workApps.data
          : [],
    )
    setSteamGames(
      steamGamesResponse.ok && Array.isArray(steamGamesResponse.data)
        ? steamGamesResponse.data
        : payload.steamGames?.ok && payload.steamGames.data
          ? payload.steamGames.data
          : [],
    )
    setActiveMode(normalizeActiveMode(payload.activeProfile))
    setIsLoading(false)
  }

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadProfiles()
    }, 0)

    return () => window.clearTimeout(timer)
  }, [])

  const filteredGames = useMemo(() => {
    const query = gameFilter.trim().toLowerCase()
    if (!query) {
      return steamGames
    }
    return steamGames.filter((game) => `${game.name ?? ''} ${game.install_dir ?? ''}`.toLowerCase().includes(query))
  }, [gameFilter, steamGames])

  const load = status?.pcLoad?.data
  const modeMeta = activeModeMeta(activeMode)
  const suspicious = load?.suspicious_processes ?? []
  const minerWarning = load?.miner_warning || 'Данных от backend пока нет.'

  const confirmAndRun = async (message: string, method: string, payload: Record<string, unknown> = {}) => {
    if (!window.confirm(message)) {
      return
    }

    setError('')
    setNotice('')
    const response = await callBridge<{ implemented?: boolean; reason?: string }>(method, { ...payload, confirmed: true })
    if (response.ok && response.data?.implemented === false) {
      setNotice(`Адаптер ещё не подключён: ${response.data.reason ?? `${method} пока недоступен.`}`)
      return
    }
    if (!response.ok) {
      setError(response.error?.message ?? `${method} failed`)
      return
    }
    setNotice(`${method} отправлен в bridge.`)
  }

  return (
    <div className="grid grid-cols-[minmax(0,1fr)_330px] gap-4">
      <div className="grid min-w-0 gap-4">
        <Card tone={activeMode === 'error' ? 'default' : 'accent'}>
          <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-5">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-3xl font-semibold tracking-[0.04em] text-hh-text">Профили ПК</h2>
                <StatusChip label={modeMeta.label} tone={modeMeta.tone} />
                <StatusChip label={status?.pcLoad?.ok ? 'load online' : 'load pending'} tone={status?.pcLoad?.ok ? 'success' : 'warning'} />
              </div>
              <p className="mt-3 max-w-2xl text-sm leading-6 text-hh-text-muted">
                Управление рабочим и игровым режимами через безопасный bridge. Потенциально опасные действия требуют
                подтверждения и не меняют allowlist процессов во frontend.
              </p>
            </div>
            <div className="grid min-w-44 gap-2 rounded-holyMd border border-[var(--hh-coral-border)] bg-hh-bg/50 p-4">
              <span className="text-xs uppercase tracking-[0.14em] text-hh-sand">Active mode</span>
              <span className="text-lg font-semibold text-hh-text">{modeMeta.label}</span>
              <span className="text-xs leading-5 text-hh-text-muted">{status?.note || 'Profile adapter read-only'}</span>
            </div>
          </div>
        </Card>

        {error ? <ErrorState description={error} retryLabel="Повторить" title="Ошибка профилей" onRetry={() => void loadProfiles()} /> : null}
        {notice ? (
          <Card tone="soft">
            <p className="text-sm leading-6 text-hh-text-muted">{notice}</p>
          </Card>
        ) : null}

        <section className="grid grid-cols-2 gap-4">
          <Card>
            <SectionHeader action={<StatusChip label={activeMode === 'work' ? 'active' : 'ready'} tone={activeMode === 'work' ? 'success' : 'neutral'} />} title="Рабочий режим" />
            <div className="mt-5 space-y-4">
              <p className="text-sm leading-6 text-hh-text-muted">
                Запуск рабочего профиля может открыть рабочие приложения и переключить состояние ПК.
              </p>
              <ActionButton
                icon={BriefcaseBusiness}
                onClick={() =>
                  void confirmAndRun(
                    'Активировать рабочий профиль? Это может запустить рабочие приложения через backend.',
                    'profiles.activateWorkProfile',
                  )
                }
                variant="primary"
              >
                Activate work profile
              </ActionButton>
            </div>
          </Card>

          <Card>
            <SectionHeader action={<StatusChip label={activeMode === 'game' ? 'active' : 'ready'} tone={activeMode === 'game' ? 'success' : 'neutral'} />} title="Игровой режим" />
            <div className="mt-5 space-y-4">
              <p className="text-sm leading-6 text-hh-text-muted">
                Игровой профиль может закрывать лишние процессы и готовить систему к игре через backend.
              </p>
              <ActionButton
                icon={Gamepad2}
                onClick={() =>
                  void confirmAndRun(
                    'Активировать игровой профиль? Это может изменить запущенные приложения через backend.',
                    'profiles.activateGameProfile',
                  )
                }
                variant="primary"
              >
                Activate game profile
              </ActionButton>
            </div>
          </Card>
        </section>

        <section className="grid grid-cols-[minmax(0,0.85fr)_minmax(420px,1.15fr)] gap-4">
          <Card>
            <SectionHeader action={<StatusChip label={`${workApps.length} apps`} tone="neutral" />} title="Work apps" />
            <div className="mt-5 space-y-2">
              {isLoading ? (
                <LoadingState label="Читаю рабочие приложения" />
              ) : workApps.length > 0 ? (
                workApps.map((app) => (
                  <WorkAppRow
                    app={app}
                    key={app.app_id || app.title}
                    onLaunch={() =>
                      void confirmAndRun(
                        `Запустить ${app.title || app.app_id}? Действие выполнит backend bridge.`,
                        'profiles.launchWorkApp',
                        { id: app.app_id },
                      )
                    }
                  />
                ))
              ) : (
                <EmptyState description="profiles.getStatus не вернул рабочие приложения." title="Список пуст" />
              )}
            </div>
            <ActionButton
              className="mt-5 w-full"
              icon={Play}
              onClick={() =>
                void confirmAndRun(
                  'Запустить все рабочие приложения? Это действие может открыть несколько программ.',
                  'profiles.activateWorkProfile',
                )
              }
            >
              Launch all work apps
            </ActionButton>
          </Card>

          <Card>
            <SectionHeader action={<StatusChip label={`${filteredGames.length} shown`} tone="neutral" />} title="Steam games" />
            <div className="mt-5 flex h-10 items-center gap-2 rounded-holySm border border-hh-border bg-hh-bg-elevated px-3">
              <Search className="size-4 text-hh-sand" aria-hidden="true" />
              <input
                className="min-w-0 flex-1 bg-transparent text-sm text-hh-text outline-none placeholder:text-hh-text-subtle"
                onChange={(event) => setGameFilter(event.target.value)}
                placeholder="Фильтр по играм..."
                value={gameFilter}
              />
            </div>
            <div className="mt-4 max-h-[480px] overflow-y-auto pr-1">
              {isLoading ? (
                <LoadingState label="Читаю Steam библиотеку" />
              ) : filteredGames.length > 0 ? (
                <div className="grid gap-2">
                  {filteredGames.slice(0, 160).map((game) => (
                    <SteamGameRow
                      game={game}
                      key={game.app_id || game.name}
                      onLaunch={() =>
                        void confirmAndRun(
                          `Запустить игру ${game.name || game.app_id}? Действие выполнит backend bridge.`,
                          'profiles.launchSteamGame',
                          { id: game.app_id },
                        )
                      }
                    />
                  ))}
                </div>
              ) : (
                <EmptyState description="Ничего не найдено по фильтру." title="Игры не найдены" />
              )}
            </div>
          </Card>
        </section>
      </div>

      <aside className="grid content-start gap-4">
        <Card>
          <SectionHeader title="System load" />
          <div className="mt-4 space-y-4">
            <ProgressBar label="CPU" value={percentValue(load?.cpu_percent)} />
            <ProgressBar label="GPU" value={percentValue(load?.gpu_percent)} />
            <MetricRow icon={Cpu} label="CPU" value={formatPercent(load?.cpu_percent)} />
            <MetricRow icon={Gauge} label="GPU" value={formatPercent(load?.gpu_percent)} />
          </div>
        </Card>

        <Card tone={suspicious.length > 0 ? 'accent' : 'default'}>
          <SectionHeader
            action={<StatusChip label={suspicious.length > 0 ? 'warning' : 'clear'} tone={suspicious.length > 0 ? 'warning' : 'success'} />}
            title="Miner / suspicious"
          />
          <div className="mt-4 flex items-start gap-3 rounded-holySm border border-hh-border bg-hh-panel-soft p-3">
            {suspicious.length > 0 ? (
              <AlertTriangle className="mt-0.5 size-4 shrink-0 text-hh-warning" aria-hidden="true" />
            ) : (
              <ShieldCheck className="mt-0.5 size-4 shrink-0 text-hh-success" aria-hidden="true" />
            )}
            <p className="text-xs leading-5 text-hh-text-muted">{minerWarning}</p>
          </div>
          <div className="mt-3 space-y-2">
            {suspicious.length > 0 ? (
              suspicious.map((process) => (
                <div className="rounded-holySm border border-hh-warning/30 bg-hh-warning/10 px-3 py-2 text-xs text-hh-warning" key={process}>
                  {process}
                </div>
              ))
            ) : (
              <p className="text-xs leading-5 text-hh-text-muted">Подозрительные процессы не обнаружены.</p>
            )}
          </div>
        </Card>

        <Card>
          <SectionHeader title="Quick actions" />
          <div className="mt-4 grid gap-2">
            <ActionButton
              icon={BriefcaseBusiness}
              onClick={() =>
                void confirmAndRun(
                  'Активировать рабочий профиль? Это может запустить приложения через backend.',
                  'profiles.activateWorkProfile',
                )
              }
            >
              Work profile
            </ActionButton>
            <ActionButton
              icon={Gamepad2}
              onClick={() =>
                void confirmAndRun(
                  'Активировать игровой профиль? Это может закрывать/переключать приложения через backend.',
                  'profiles.activateGameProfile',
                )
              }
            >
              Game profile
            </ActionButton>
            <ActionButton
              disabled
              icon={XCircle}
              onClick={() => setNotice('closeEverythingExceptAllowed не exposed в bridge. Нужен отдельный безопасный adapter.')}
              variant="danger"
            >
              Close except allowed
            </ActionButton>
          </div>
          <p className="mt-3 text-xs leading-5 text-hh-text-muted">
            Закрытие процессов пока не exposed: frontend не меняет allowlist и не запускает такие действия напрямую.
          </p>
        </Card>

        <Card>
          <SectionHeader title="Bridge notes" />
          <p className="mt-4 text-xs leading-5 text-hh-text-muted">
            Launch/activate methods use backend allowlists and require a confirm dialog before every potentially
            disruptive action.
          </p>
        </Card>
      </aside>
    </div>
  )
}

function WorkAppRow({ app, onLaunch }: { app: WorkApp; onLaunch: () => void }) {
  return (
    <div className="grid grid-cols-[40px_minmax(0,1fr)] items-center gap-3 rounded-holySm border border-hh-border bg-hh-panel-soft p-3">
      <div className="flex size-10 items-center justify-center rounded-holySm border border-hh-border bg-hh-bg-elevated text-xs font-semibold text-hh-sand">
        {app.icon_text || 'APP'}
      </div>
      <div className="min-w-0">
        <p className="truncate text-sm font-semibold text-hh-text">{app.title || app.app_id || 'Work app'}</p>
        <p className="mt-1 truncate text-xs text-hh-text-muted">{app.path || 'path unavailable'}</p>
      </div>
      <ActionButton className="col-span-2 w-full" icon={Play} onClick={onLaunch}>
        Launch
      </ActionButton>
    </div>
  )
}

function SteamGameRow({ game, onLaunch }: { game: SteamGame; onLaunch: () => void }) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 rounded-holySm border border-hh-border bg-hh-panel-soft p-3">
      <div className="min-w-0">
        <p className="truncate text-sm font-semibold text-hh-text">{game.name || game.app_id || 'Steam game'}</p>
        <p className="mt-1 truncate text-xs text-hh-text-muted">{game.library_path || game.install_dir || 'library unavailable'}</p>
      </div>
      <ActionButton icon={Play} onClick={onLaunch}>
        Launch
      </ActionButton>
    </div>
  )
}

function normalizeActiveMode(value: unknown): ActiveMode {
  if (value === 'work' || value === 'game') {
    return value
  }
  if (value === 'error') {
    return 'error'
  }
  return 'unknown'
}

function activeModeMeta(mode: ActiveMode): { label: string; tone: StatusTone } {
  if (mode === 'work') {
    return { label: 'Рабочий', tone: 'success' }
  }
  if (mode === 'game') {
    return { label: 'Игровой', tone: 'accent' }
  }
  if (mode === 'error') {
    return { label: 'Ошибка', tone: 'danger' }
  }
  return { label: 'Unknown', tone: 'warning' }
}

function percentValue(value: number | null | undefined) {
  if (typeof value !== 'number' || Number.isNaN(value)) {
    return 0
  }
  return Math.max(0, Math.min(100, Math.round(value)))
}

function formatPercent(value: number | null | undefined) {
  if (typeof value !== 'number' || Number.isNaN(value)) {
    return '—'
  }
  return `${Math.round(value)}%`
}
