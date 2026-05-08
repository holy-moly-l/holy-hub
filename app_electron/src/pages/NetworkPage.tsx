import {
  AlertTriangle,
  Cable,
  FolderSearch,
  Network,
  Play,
  Power,
  RefreshCw,
  Route,
  Search,
  Server,
  Shield,
  ShieldOff,
  TerminalSquare,
  Trash2,
  Wifi,
} from 'lucide-react'
import type { ComponentType } from 'react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  ActionButton,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  SectionHeader,
  StatusChip,
} from '@/components/ui'
import { callBridge } from '@/lib/bridgeClient'
import type { BridgeEnvelope } from '@/lib/bridgeClient'

type StatusTone = 'success' | 'warning' | 'danger' | 'neutral' | 'accent'

type VpnStatus = {
  root?: string | null
  exe_path?: string | null
  v2rayn_running?: boolean
  core_processes?: string[]
  tun_enabled?: boolean
  tun_adapter_status?: string
  system_proxy?: string
  active_route?: string
}

type ZapretStatus = {
  root?: string | null
  service_state?: string
  windivert_state?: string
  process_running?: boolean
  installed_strategy?: string
}

type NetworkStatus = {
  vpn?: SafeCall<VpnStatus>
  zapret?: SafeCall<ZapretStatus>
}

type SafeCall<T> = {
  ok?: boolean
  data?: T
  error?: {
    code?: string
    message?: string
  } | null
}

type VpnRoute = {
  route_id?: string
  remarks?: string
  enabled?: boolean
}

type ZapretStrategy = {
  id?: string
  index?: number
  filename?: string
  display_name?: string
}

type LogEntry = {
  id: string
  method: string
  status: 'ok' | 'error' | 'pending'
  message: string
  details?: unknown
}

export function NetworkPage() {
  const [status, setStatus] = useState<NetworkStatus | null>(null)
  const [routes, setRoutes] = useState<VpnRoute[]>([])
  const [strategies, setStrategies] = useState<ZapretStrategy[]>([])
  const [selectedRouteId, setSelectedRouteId] = useState('')
  const [selectedStrategyId, setSelectedStrategyId] = useState('')
  const [routeFilter, setRouteFilter] = useState('')
  const [strategyFilter, setStrategyFilter] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [logs, setLogs] = useState<LogEntry[]>([])

  const appendLog = useCallback((method: string, response: BridgeEnvelope<unknown>) => {
    const statusValue: LogEntry['status'] = response.ok
      ? response.data && typeof response.data === 'object' && 'implemented' in response.data
        ? 'pending'
        : 'ok'
      : 'error'
    const message = response.ok
      ? response.data && typeof response.data === 'object' && 'reason' in response.data
        ? String(response.data.reason)
        : 'Bridge call completed.'
      : response.error?.message ?? 'Bridge call failed.'
    setLogs((items) =>
      [
        {
          id: crypto.randomUUID(),
          method,
          status: statusValue,
          message,
          details: response,
        },
        ...items,
      ].slice(0, 24),
    )
  }, [])

  const loadNetwork = useCallback(async () => {
    setIsLoading(true)
    setError('')

    const [statusResponse, routesResponse, strategiesResponse] = await Promise.all([
      callBridge<NetworkStatus>('network.getStatus'),
      callBridge<VpnRoute[] | { implemented?: boolean; reason?: string }>('network.getVpnRoutes'),
      callBridge<ZapretStrategy[] | { implemented?: boolean; reason?: string }>('network.getZapretStrategies'),
    ])

    appendLog('network.getStatus', statusResponse)
    appendLog('network.getVpnRoutes', routesResponse)
    appendLog('network.getZapretStrategies', strategiesResponse)

    if (statusResponse.ok && statusResponse.data) {
      setStatus(statusResponse.data)
    } else {
      setStatus(null)
      setError(statusResponse.error?.message ?? 'Не удалось получить статус сети.')
    }

    const routeList = Array.isArray(routesResponse.data) ? routesResponse.data : []
    const strategyList = Array.isArray(strategiesResponse.data) ? strategiesResponse.data : []
    setRoutes(routeList)
    setStrategies(strategyList)
    setSelectedRouteId(routeKey(routeList[0]))
    setSelectedStrategyId(strategyKey(strategyList[0]))
    setIsLoading(false)
  }, [appendLog])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadNetwork()
    }, 0)

    return () => window.clearTimeout(timer)
  }, [loadNetwork])

  const vpn = status?.vpn?.data
  const zapret = status?.zapret?.data
  const selectedRoute = routes.find((routeItem) => routeKey(routeItem) === selectedRouteId) ?? routes[0]
  const selectedStrategy = strategies.find((strategy) => strategyKey(strategy) === selectedStrategyId) ?? strategies[0]

  const filteredRoutes = useMemo(() => {
    const query = routeFilter.trim().toLowerCase()
    if (!query) {
      return routes
    }
    return routes.filter((item) => `${item.remarks ?? ''} ${item.route_id ?? ''}`.toLowerCase().includes(query))
  }, [routeFilter, routes])

  const filteredStrategies = useMemo(() => {
    const query = strategyFilter.trim().toLowerCase()
    if (!query) {
      return strategies
    }
    return strategies.filter((item) => `${item.display_name ?? ''} ${item.filename ?? ''}`.toLowerCase().includes(query))
  }, [strategyFilter, strategies])

  const confirmAndRun = async (message: string, method: string, payload: Record<string, unknown> = {}) => {
    if (!window.confirm(message)) {
      return
    }

    setError('')
    const response = await callBridge<{ implemented?: boolean; reason?: string }>(method, { ...payload, confirmed: true })
    appendLog(method, response)
    if (!response.ok) {
      setError(response.error?.message ?? `${method} failed`)
    }
  }

  return (
    <div className="grid grid-cols-[minmax(0,1fr)_340px] gap-4">
      <div className="grid min-w-0 gap-4">
        <Card tone="accent">
          <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-5">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-3xl font-semibold tracking-[0.04em] text-hh-text">Сеть</h2>
                <StatusChip label={vpn?.root ? 'VPN root найден' : 'VPN root missing'} tone={vpn?.root ? 'success' : 'warning'} />
                <StatusChip label={zapret?.root ? 'Zapret root найден' : 'Zapret root missing'} tone={zapret?.root ? 'success' : 'warning'} />
              </div>
              <p className="mt-3 max-w-2xl text-sm leading-6 text-hh-text-muted">
                Управление V2RayN и Zapret через Python bridge. Renderer не запускает процессы, не меняет сервисы и не
                выполняет shell-команды напрямую.
              </p>
            </div>
            <div className="grid min-w-48 gap-2 rounded-holyMd border border-[var(--hh-coral-border)] bg-hh-bg/50 p-4">
              <span className="text-xs uppercase tracking-[0.14em] text-hh-sand">Network status</span>
              <span className="text-lg font-semibold text-hh-text">{status?.vpn?.ok || status?.zapret?.ok ? 'Bridge data' : 'Pending'}</span>
              <span className="text-xs leading-5 text-hh-text-muted">confirm required for actions</span>
            </div>
          </div>
        </Card>

        {error ? <ErrorState description={error} retryLabel="Повторить" title="Ошибка сети" onRetry={() => void loadNetwork()} /> : null}

        <section className="grid grid-cols-2 gap-4">
          <Card>
            <SectionHeader
              action={<StatusChip label={vpn?.v2rayn_running ? 'running' : 'stopped'} tone={vpn?.v2rayn_running ? 'success' : 'warning'} />}
              description="VPN / V2RayN"
              title="V2RayN"
            />
            <div className="mt-5 space-y-2">
              <NetworkMetricRow icon={FolderSearch} label="Root" value={vpn?.root ? 'найден' : 'не найден'} />
              <NetworkMetricRow icon={Play} label="v2rayN" value={vpn?.v2rayn_running ? 'running' : 'stopped'} />
              <NetworkMetricRow icon={Server} label="Core" value={vpn?.core_processes?.length ? vpn.core_processes.join(', ') : 'none'} />
              <NetworkMetricRow icon={Wifi} label="TUN" value={vpn?.tun_enabled ? vpn?.tun_adapter_status || 'enabled' : 'disabled'} />
              <NetworkMetricRow icon={Network} label="System proxy" value={vpn?.system_proxy || 'unknown'} />
              <NetworkMetricRow icon={Route} label="Active route" value={vpn?.active_route || 'none'} />
            </div>
            {!vpn?.root ? (
              <EmptyState
                className="mt-5"
                description="Проверьте расположение v2rayN. Frontend не ищет и не скачивает его самостоятельно."
                icon={FolderSearch}
                title="V2RayN root не найден"
              />
            ) : null}
            <div className="mt-5 flex flex-wrap gap-2">
              <ActionButton
                icon={Play}
                onClick={() =>
                  void confirmAndRun('Запустить v2rayN через bridge? Это действие должно быть реализовано backend adapter.', 'network.startV2rayN')
                }
              >
                Start v2rayN
              </ActionButton>
              <ActionButton
                icon={Power}
                onClick={() =>
                  void confirmAndRun(`Включить выбранный VPN route: ${selectedRoute?.remarks || selectedRouteId}?`, 'network.enableVpn', {
                    route: selectedRoute,
                  })
                }
                variant="primary"
              >
                Enable route
              </ActionButton>
              <ActionButton
                icon={ShieldOff}
                onClick={() => void confirmAndRun('Отключить VPN через bridge?', 'network.disableVpn')}
                variant="danger"
              >
                Disable VPN
              </ActionButton>
            </div>
          </Card>

          <Card>
            <SectionHeader
              action={<StatusChip label={zapret?.process_running ? 'running' : 'stopped'} tone={zapret?.process_running ? 'success' : 'warning'} />}
              description="Zapret / WinDivert"
              title="Zapret"
            />
            <div className="mt-5 space-y-2">
              <NetworkMetricRow icon={FolderSearch} label="Root" value={zapret?.root ? 'найден' : 'не найден'} />
              <NetworkMetricRow icon={Shield} label="Service" value={zapret?.service_state || 'unknown'} />
              <NetworkMetricRow icon={Cable} label="WinDivert" value={zapret?.windivert_state || 'unknown'} />
              <NetworkMetricRow icon={TerminalSquare} label="Process" value={zapret?.process_running ? 'running' : 'stopped'} />
              <NetworkMetricRow icon={Route} label="Strategy" value={zapret?.installed_strategy || 'none'} />
            </div>
            {!zapret?.root ? (
              <EmptyState
                className="mt-5"
                description="Проверьте папку Zapret. Установка и удаление сервисов доступны только через backend adapter."
                icon={FolderSearch}
                title="Zapret root не найден"
              />
            ) : null}
            <div className="mt-5 flex flex-wrap gap-2">
              <ActionButton
                icon={Shield}
                onClick={() =>
                  void confirmAndRun(`Установить выбранную Zapret strategy: ${strategyName(selectedStrategy)}?`, 'network.installZapretStrategy', {
                    id: selectedStrategy?.id ?? selectedStrategy?.index,
                    strategy: selectedStrategy,
                  })
                }
                variant="primary"
              >
                Install strategy
              </ActionButton>
              <ActionButton
                icon={Trash2}
                onClick={() => void confirmAndRun('Удалить сервисы Zapret через bridge?', 'network.removeZapretServices')}
                variant="danger"
              >
                Remove services
              </ActionButton>
            </div>
          </Card>
        </section>

        <section className="grid grid-cols-2 gap-4">
          <Card>
            <SectionHeader action={<StatusChip label={`${filteredRoutes.length} routes`} tone="neutral" />} title="VPN routes" />
            <FilterBox onChange={setRouteFilter} placeholder="Фильтр routes..." value={routeFilter} />
            <div className="mt-4 max-h-[390px] overflow-y-auto pr-1">
              {isLoading ? (
                <LoadingState label="Читаю VPN routes" />
              ) : filteredRoutes.length > 0 ? (
                <div className="grid gap-2">
                  {filteredRoutes.map((routeItem) => {
                    const key = routeKey(routeItem)
                    const selected = key === selectedRouteId
                    return (
                      <button
                        className={`rounded-holySm border p-3 text-left transition-colors ${
                          selected
                            ? 'border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)]'
                            : 'border-hh-border bg-hh-panel-soft hover:bg-hh-panel-hover'
                        }`}
                        key={key}
                        onClick={() => setSelectedRouteId(key)}
                        type="button"
                      >
                        <div className="flex items-center justify-between gap-3">
                          <span className="truncate text-sm font-semibold text-hh-text">{routeItem.remarks || routeItem.route_id || 'Route'}</span>
                          <StatusChip dot={false} label={routeItem.enabled ? 'active' : 'ready'} tone={routeItem.enabled ? 'success' : 'neutral'} />
                        </div>
                        <p className="mt-1 truncate text-xs text-hh-text-muted">{routeItem.route_id || 'id unavailable'}</p>
                      </button>
                    )
                  })}
                </div>
              ) : (
                <EmptyState description="network.getVpnRoutes пока не вернул маршруты." title="Routes не найдены" />
              )}
            </div>
          </Card>

          <Card>
            <SectionHeader action={<StatusChip label={`${filteredStrategies.length} strategies`} tone="neutral" />} title="Zapret strategies" />
            <FilterBox onChange={setStrategyFilter} placeholder="Фильтр strategies..." value={strategyFilter} />
            <div className="mt-4 max-h-[390px] overflow-y-auto pr-1">
              {isLoading ? (
                <LoadingState label="Читаю Zapret strategies" />
              ) : filteredStrategies.length > 0 ? (
                <div className="grid gap-2">
                  {filteredStrategies.map((strategy) => {
                    const key = strategyKey(strategy)
                    const selected = key === selectedStrategyId
                    return (
                      <button
                        className={`rounded-holySm border p-3 text-left transition-colors ${
                          selected
                            ? 'border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)]'
                            : 'border-hh-border bg-hh-panel-soft hover:bg-hh-panel-hover'
                        }`}
                        key={key}
                        onClick={() => setSelectedStrategyId(key)}
                        type="button"
                      >
                        <div className="flex items-center justify-between gap-3">
                          <span className="truncate text-sm font-semibold text-hh-text">{strategyName(strategy)}</span>
                          <StatusChip dot={false} label={strategy.index === undefined ? 'pending' : String(strategy.index)} tone="neutral" />
                        </div>
                        <p className="mt-1 truncate text-xs text-hh-text-muted">{strategy.filename || 'filename unavailable'}</p>
                      </button>
                    )
                  })}
                </div>
              ) : (
                <EmptyState description="network.getZapretStrategies пока не вернул стратегии." title="Strategies не найдены" />
              )}
            </div>
          </Card>
        </section>
      </div>

      <aside className="grid content-start gap-4">
        <Card>
          <SectionHeader title="Summary" />
          <div className="mt-4 space-y-2">
            <StatusLine label="VPN root" ok={Boolean(vpn?.root)} />
            <StatusLine label="v2rayN running" ok={Boolean(vpn?.v2rayn_running)} warningWhenFalse />
            <StatusLine label="Zapret root" ok={Boolean(zapret?.root)} />
            <StatusLine label="Zapret process" ok={Boolean(zapret?.process_running)} warningWhenFalse />
          </div>
          <ActionButton className="mt-5 w-full" icon={RefreshCw} onClick={() => void loadNetwork()}>
            Refresh network
          </ActionButton>
        </Card>

        <Card>
          <SectionHeader title="Action safety" />
          <div className="mt-4 flex items-start gap-3 rounded-holySm border border-hh-border bg-hh-panel-soft p-3">
            <AlertTriangle className="mt-0.5 size-4 shrink-0 text-hh-warning" aria-hidden="true" />
            <p className="text-xs leading-5 text-hh-text-muted">
              Enable/disable/install/remove actions always ask for confirmation and go through Python bridge only.
            </p>
          </div>
        </Card>

        <Card>
          <SectionHeader title="Bridge log" />
          <div className="mt-4 max-h-[520px] overflow-y-auto pr-1">
            {logs.length > 0 ? (
              <div className="grid gap-2">
                {logs.map((entry) => (
                  <details className="rounded-holySm border border-hh-border bg-hh-panel-soft p-3" key={entry.id}>
                    <summary className="cursor-pointer text-sm font-semibold text-hh-text">
                      {entry.method} · {entry.status}
                    </summary>
                    <p className="mt-2 text-xs leading-5 text-hh-text-muted">{entry.message}</p>
                    <pre className="mt-3 max-h-44 overflow-auto rounded-holySm bg-hh-bg-elevated p-3 text-[11px] leading-5 text-hh-text-muted">
                      {JSON.stringify(entry.details ?? {}, null, 2)}
                    </pre>
                  </details>
                ))}
              </div>
            ) : (
              <EmptyState description="Здесь появятся stdout/error/JSON детали bridge-вызовов." title="Лог пуст" />
            )}
          </div>
        </Card>
      </aside>
    </div>
  )

}

function FilterBox({ onChange, placeholder, value }: { onChange: (value: string) => void; placeholder: string; value: string }) {
  return (
    <div className="mt-5 flex h-10 items-center gap-2 rounded-holySm border border-hh-border bg-hh-bg-elevated px-3">
      <Search className="size-4 text-hh-sand" aria-hidden="true" />
      <input
        className="min-w-0 flex-1 bg-transparent text-sm text-hh-text outline-none placeholder:text-hh-text-subtle"
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        value={value}
      />
    </div>
  )
}

function StatusLine({ label, ok, warningWhenFalse = false }: { label: string; ok: boolean; warningWhenFalse?: boolean }) {
  const tone: StatusTone = ok ? 'success' : warningWhenFalse ? 'warning' : 'danger'
  return (
    <div className="flex items-center justify-between gap-3 rounded-holySm border border-hh-border bg-hh-panel-soft px-3 py-2">
      <span className="truncate text-sm text-hh-text-muted">{label}</span>
      <StatusChip dot={false} label={ok ? 'ok' : 'missing'} tone={tone} />
    </div>
  )
}

function NetworkMetricRow({ icon: Icon, label, value }: { icon: ComponentType<{ className?: string }>; label: string; value: string }) {
  return (
    <div className="flex h-11 items-center justify-between gap-3 rounded-holySm px-2">
      <div className="flex min-w-0 items-center gap-3">
        <Icon className="size-4 shrink-0 text-hh-sand" aria-hidden="true" />
        <span className="truncate text-sm text-hh-text-muted">{label}</span>
      </div>
      <span className="min-w-0 truncate text-right text-sm font-semibold text-hh-text">{value}</span>
    </div>
  )
}

function routeKey(routeItem: VpnRoute | undefined) {
  return String(routeItem?.route_id ?? routeItem?.remarks ?? '')
}

function strategyKey(strategy: ZapretStrategy | undefined) {
  return String(strategy?.id ?? strategy?.index ?? strategy?.filename ?? '')
}

function strategyName(strategy: ZapretStrategy | undefined) {
  return strategy?.display_name || strategy?.filename || 'Strategy'
}
