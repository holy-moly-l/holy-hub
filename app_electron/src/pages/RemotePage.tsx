import {
  AlertTriangle,
  Check,
  Clipboard,
  Cloud,
  Code2,
  ExternalLink,
  Globe2,
  Link2,
  Play,
  Power,
  QrCode,
  RefreshCw,
  Server,
  Smartphone,
  StopCircle,
  Wifi,
} from 'lucide-react'
import type { ComponentType } from 'react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { ActionButton, Card, EmptyState, ErrorState, LoadingState, SectionHeader, StatusChip } from '@/components/ui'
import { callBridge } from '@/lib/bridgeClient'
import type { BridgeEnvelope } from '@/lib/bridgeClient'

type StatusTone = 'success' | 'warning' | 'danger' | 'neutral' | 'accent'

type LogEntry = {
  id: string
  method: string
  status: 'ok' | 'error' | 'pending'
  message: string
  details?: unknown
}

type MobileServerStatus = {
  attached?: boolean
  running?: boolean
  localUrl?: string
  url?: string
  pairCode?: string
  port?: number | string
  connectedClients?: number | string | Array<unknown>
  note?: string
}

type CloudflareTunnelStatus = {
  attached?: boolean
  running?: boolean
  publicUrl?: string
  url?: string
  lastOutput?: string
  lastError?: string
}

type GithubMobileLinkStatus = {
  configured?: boolean
  rawUrl?: string
  htmlUrl?: string
  gistId?: string
  lastError?: string
}

type VpsRelayStatus = {
  attached?: boolean
  running?: boolean
  serverUrl?: string
  defaultServerUrl?: string
  lastOkTime?: string
  lastError?: string
}

type RemoteStatus = {
  mobileServer?: MobileServerStatus
  cloudflareTunnel?: CloudflareTunnelStatus
  githubMobileLink?: GithubMobileLinkStatus
  vpsRelay?: VpsRelayStatus
}

const defaultStatus: RemoteStatus = {
  mobileServer: {
    attached: false,
    running: false,
    localUrl: '',
    pairCode: '',
    port: '',
    connectedClients: 0,
    note: 'MobileMusicServer lifecycle adapter is pending.',
  },
  cloudflareTunnel: {
    attached: false,
    running: false,
    publicUrl: '',
    lastOutput: '',
    lastError: '',
  },
  githubMobileLink: {
    configured: false,
    rawUrl: '',
    htmlUrl: '',
  },
  vpsRelay: {
    attached: false,
    running: false,
    serverUrl: '',
    lastOkTime: '',
    lastError: '',
  },
}

export function RemotePage() {
  const [status, setStatus] = useState<RemoteStatus>(defaultStatus)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [logs, setLogs] = useState<LogEntry[]>([])
  const [copied, setCopied] = useState(false)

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

  const loadRemote = useCallback(async () => {
    setIsLoading(true)
    setError('')

    const response = await callBridge<RemoteStatus>('remote.getStatus')
    appendLog('remote.getStatus', response)

    if (response.ok && response.data) {
      setStatus({ ...defaultStatus, ...response.data })
    } else {
      setStatus(defaultStatus)
      setError(response.error?.message ?? 'Не удалось получить статус Remote.')
    }

    setIsLoading(false)
  }, [appendLog])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadRemote()
    }, 0)

    return () => window.clearTimeout(timer)
  }, [loadRemote])

  const mobileServer = status.mobileServer ?? defaultStatus.mobileServer
  const cloudflareTunnel = status.cloudflareTunnel ?? defaultStatus.cloudflareTunnel
  const githubMobileLink = status.githubMobileLink ?? defaultStatus.githubMobileLink
  const vpsRelay = status.vpsRelay ?? defaultStatus.vpsRelay

  const mobileLocalUrl = mobileServer?.localUrl || mobileServer?.url || ''
  const cloudflareUrl = cloudflareTunnel?.publicUrl || cloudflareTunnel?.url || ''
  const relayUrl = vpsRelay?.serverUrl || vpsRelay?.defaultServerUrl || ''
  const mobileLink = useMemo(
    () => githubMobileLink?.rawUrl || githubMobileLink?.htmlUrl || cloudflareUrl || mobileLocalUrl || relayUrl || '',
    [cloudflareUrl, githubMobileLink?.htmlUrl, githubMobileLink?.rawUrl, mobileLocalUrl, relayUrl],
  )

  const connectedClients = Array.isArray(mobileServer?.connectedClients)
    ? mobileServer.connectedClients.length
    : mobileServer?.connectedClients ?? 0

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

  const copyMobileLink = async () => {
    if (!mobileLink) {
      return
    }
    try {
      await navigator.clipboard.writeText(mobileLink)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1600)
    } catch (copyError) {
      setError(copyError instanceof Error ? copyError.message : 'Не удалось скопировать ссылку.')
    }
  }

  const openMobileLink = () => {
    if (mobileLink) {
      window.open(mobileLink, '_blank', 'noopener,noreferrer')
    }
  }

  return (
    <div className="grid grid-cols-[minmax(0,1fr)_340px] gap-4">
      <div className="grid min-w-0 gap-4">
        <Card tone="accent">
          <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-5">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-3xl font-semibold tracking-[0.04em] text-hh-text">Remote</h2>
                <StatusChip label={mobileServer?.running ? 'Mobile server running' : 'Mobile server stopped'} tone={mobileServer?.running ? 'success' : 'warning'} />
                <StatusChip label={cloudflareTunnel?.running ? 'Tunnel running' : 'Tunnel stopped'} tone={cloudflareTunnel?.running ? 'success' : 'neutral'} />
              </div>
              <p className="mt-3 max-w-2xl text-sm leading-6 text-hh-text-muted">
                Mobile Access показывает состояние локального сервера, Cloudflare Tunnel, GitHub mobile link и VPS relay. Renderer
                не меняет relay flow и вызывает только allowlisted bridge methods.
              </p>
            </div>
            <div className="grid min-w-48 gap-2 rounded-holyMd border border-[var(--hh-coral-border)] bg-hh-bg/50 p-4">
              <span className="text-xs uppercase tracking-[0.14em] text-hh-sand">Mobile link</span>
              <span className="truncate text-lg font-semibold text-hh-text">{mobileLink ? 'Ready' : 'Not published'}</span>
              <span className="text-xs leading-5 text-hh-text-muted">copy/open available when URL exists</span>
            </div>
          </div>
        </Card>

        {error ? <ErrorState description={error} retryLabel="Повторить" title="Ошибка Remote" onRetry={() => void loadRemote()} /> : null}

        <section className="grid grid-cols-2 gap-4">
          <Card>
            <SectionHeader
              action={<StatusChip label={mobileServer?.running ? 'running' : 'stopped'} tone={mobileServer?.running ? 'success' : 'warning'} />}
              description="Local MobileMusicServer"
              title="Mobile server"
            />
            <div className="mt-5 space-y-2">
              <RemoteMetricRow icon={Wifi} label="Status" value={mobileServer?.running ? 'running' : 'stopped'} />
              <RemoteMetricRow icon={Globe2} label="Local URL" value={mobileLocalUrl || 'not available'} />
              <RemoteMetricRow icon={Code2} label="Pair code" value={mobileServer?.pairCode ? String(mobileServer.pairCode) : 'not issued'} />
              <RemoteMetricRow icon={Server} label="Port" value={mobileServer?.port ? String(mobileServer.port) : 'unknown'} />
              <RemoteMetricRow icon={Smartphone} label="Clients" value={String(connectedClients)} />
            </div>
            {!mobileServer?.attached ? (
              <EmptyState
                className="mt-5"
                description={mobileServer?.note || 'Сервер пока не привязан к shared runtime. Нужен backend lifecycle adapter.'}
                icon={Smartphone}
                title="Mobile server adapter pending"
              />
            ) : null}
            <div className="mt-5 flex flex-wrap gap-2">
              <ActionButton
                icon={Play}
                onClick={() => void confirmAndRun('Запустить Local MobileMusicServer через bridge?', 'remote.startMobileServer')}
                variant="primary"
              >
                Start server
              </ActionButton>
              <ActionButton
                icon={StopCircle}
                onClick={() => void confirmAndRun('Остановить Local MobileMusicServer через bridge?', 'remote.stopMobileServer')}
                variant="danger"
              >
                Stop server
              </ActionButton>
            </div>
          </Card>

          <Card>
            <SectionHeader
              action={<StatusChip label={cloudflareTunnel?.running ? 'running' : 'stopped'} tone={cloudflareTunnel?.running ? 'success' : 'warning'} />}
              description="Cloudflare quick tunnel"
              title="Cloudflare Tunnel"
            />
            <div className="mt-5 space-y-2">
              <RemoteMetricRow icon={Cloud} label="Status" value={cloudflareTunnel?.running ? 'running' : 'stopped'} />
              <RemoteMetricRow icon={Globe2} label="Public URL" value={cloudflareUrl || 'not published'} />
            </div>
            <LogPanel
              className="mt-5"
              emptyText="Tunnel output пока не доступен."
              error={cloudflareTunnel?.lastError}
              output={cloudflareTunnel?.lastOutput}
              title="Tunnel output"
            />
            <div className="mt-5 flex flex-wrap gap-2">
              <ActionButton
                icon={Play}
                onClick={() => void confirmAndRun('Запустить Cloudflare Tunnel через bridge?', 'remote.startCloudflareTunnel')}
                variant="primary"
              >
                Start tunnel
              </ActionButton>
              <ActionButton
                icon={Power}
                onClick={() => void confirmAndRun('Остановить Cloudflare Tunnel через bridge?', 'remote.stopCloudflareTunnel')}
                variant="danger"
              >
                Stop tunnel
              </ActionButton>
            </div>
          </Card>
        </section>

        <section className="grid grid-cols-2 gap-4">
          <Card>
            <SectionHeader
              action={<StatusChip label={githubMobileLink?.configured ? 'configured' : 'not configured'} tone={githubMobileLink?.configured ? 'success' : 'warning'} />}
              description="GitHub Gist mobile link"
              title="GitHub Mobile Link"
            />
            <div className="mt-5 space-y-2">
              <RemoteMetricRow icon={Code2} label="Gist" value={githubMobileLink?.configured ? 'configured' : 'not configured'} />
              <RemoteMetricRow icon={Link2} label="Raw URL" value={githubMobileLink?.rawUrl || 'not available'} />
              <RemoteMetricRow icon={ExternalLink} label="HTML URL" value={githubMobileLink?.htmlUrl || 'not available'} />
            </div>
            {githubMobileLink?.lastError ? (
              <ErrorState description={githubMobileLink.lastError} title="GitHub publish error" />
            ) : null}
            <div className="mt-5 flex flex-wrap gap-2">
              <ActionButton
                icon={Code2}
                onClick={() => void confirmAndRun('Publish/update GitHub mobile link? Это изменит remote gist через backend adapter.', 'remote.publishGitHubMobileLink')}
                variant="primary"
              >
                Publish link
              </ActionButton>
            </div>
          </Card>

          <Card>
            <SectionHeader
              action={<StatusChip label={vpsRelay?.running ? 'running' : 'stopped'} tone={vpsRelay?.running ? 'success' : 'warning'} />}
              description="VPS Relay client"
              title="VPS Relay"
            />
            <div className="mt-5 space-y-2">
              <RemoteMetricRow icon={Server} label="Status" value={vpsRelay?.running ? 'running' : 'stopped'} />
              <RemoteMetricRow icon={Globe2} label="Server URL" value={relayUrl || 'not configured'} />
              <RemoteMetricRow icon={Check} label="Last OK" value={vpsRelay?.lastOkTime || 'never'} />
            </div>
            <LogPanel
              className="mt-5"
              emptyText="Relay output пока не доступен."
              error={vpsRelay?.lastError}
              output=""
              title="Relay diagnostics"
            />
            <div className="mt-5 flex flex-wrap gap-2">
              <ActionButton
                icon={Play}
                onClick={() => void confirmAndRun('Запустить VPS Relay client через bridge?', 'remote.startVpsRelay')}
                variant="primary"
              >
                Start relay
              </ActionButton>
              <ActionButton
                icon={StopCircle}
                onClick={() => void confirmAndRun('Остановить VPS Relay client через bridge?', 'remote.stopVpsRelay')}
                variant="danger"
              >
                Stop relay
              </ActionButton>
            </div>
          </Card>
        </section>

        <Card>
          <SectionHeader
            action={<StatusChip label={mobileLink ? 'link ready' : 'waiting for link'} tone={mobileLink ? 'success' : 'warning'} />}
            description="QR / link section"
            title="Mobile access link"
          />
          <div className="mt-5 grid grid-cols-[220px_minmax(0,1fr)] gap-5">
            <div className="flex min-h-52 items-center justify-center rounded-holyMd border border-dashed border-hh-border bg-hh-panel-soft p-5 text-center">
              <div>
                <QrCode className="mx-auto size-12 text-hh-sand" aria-hidden="true" />
                <h3 className="mt-3 text-sm font-semibold text-hh-text">QR preview pending</h3>
                <p className="mt-2 text-xs leading-5 text-hh-text-muted">QR-библиотека пока не подключена. Ссылка доступна рядом.</p>
              </div>
            </div>
            <div className="min-w-0">
              <div className="rounded-holySm border border-hh-border bg-hh-bg-elevated p-4">
                <span className="text-xs uppercase tracking-[0.14em] text-hh-sand">Mobile link</span>
                <p className="mt-2 break-all text-sm font-semibold leading-6 text-hh-text">{mobileLink || 'URL пока не опубликован.'}</p>
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                <ActionButton disabled={!mobileLink} icon={copied ? Check : Clipboard} onClick={() => void copyMobileLink()} variant="primary">
                  {copied ? 'Copied' : 'Copy link'}
                </ActionButton>
                <ActionButton disabled={!mobileLink} icon={ExternalLink} onClick={openMobileLink}>
                  Open link
                </ActionButton>
                <ActionButton icon={RefreshCw} onClick={() => void loadRemote()}>
                  Refresh remote
                </ActionButton>
              </div>
            </div>
          </div>
        </Card>
      </div>

      <aside className="grid content-start gap-4">
        <Card>
          <SectionHeader title="Summary" />
          <div className="mt-4 space-y-2">
            <StatusLine label="Mobile server" ok={Boolean(mobileServer?.running)} warningWhenFalse />
            <StatusLine label="Cloudflare tunnel" ok={Boolean(cloudflareTunnel?.running)} warningWhenFalse />
            <StatusLine label="GitHub gist" ok={Boolean(githubMobileLink?.configured)} />
            <StatusLine label="VPS relay" ok={Boolean(vpsRelay?.running)} warningWhenFalse />
          </div>
          <ActionButton className="mt-5 w-full" icon={RefreshCw} onClick={() => void loadRemote()}>
            Refresh Remote
          </ActionButton>
        </Card>

        <Card>
          <SectionHeader title="Action safety" />
          <div className="mt-4 flex items-start gap-3 rounded-holySm border border-hh-border bg-hh-panel-soft p-3">
            <AlertTriangle className="mt-0.5 size-4 shrink-0 text-hh-warning" aria-hidden="true" />
            <p className="text-xs leading-5 text-hh-text-muted">
              Start/stop/publish actions require confirmation and are sent through Python bridge only. Renderer does not own process lifecycle.
            </p>
          </div>
        </Card>

        <Card>
          <SectionHeader title="Bridge log" />
          <div className="mt-4 max-h-[520px] overflow-y-auto pr-1">
            {isLoading && logs.length === 0 ? <LoadingState label="Читаю Remote status" /> : null}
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
            ) : !isLoading ? (
              <EmptyState description="Здесь появятся stdout/error/JSON детали bridge-вызовов." title="Лог пуст" />
            ) : null}
          </div>
        </Card>
      </aside>
    </div>
  )
}

function RemoteMetricRow({ icon: Icon, label, value }: { icon: ComponentType<{ className?: string }>; label: string; value: string }) {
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

function StatusLine({ label, ok, warningWhenFalse = false }: { label: string; ok: boolean; warningWhenFalse?: boolean }) {
  const tone: StatusTone = ok ? 'success' : warningWhenFalse ? 'warning' : 'danger'
  return (
    <div className="flex items-center justify-between gap-3 rounded-holySm border border-hh-border bg-hh-panel-soft px-3 py-2">
      <span className="truncate text-sm text-hh-text-muted">{label}</span>
      <StatusChip dot={false} label={ok ? 'ok' : 'missing'} tone={tone} />
    </div>
  )
}

function LogPanel({
  className,
  emptyText,
  error,
  output,
  title,
}: {
  className?: string
  emptyText: string
  error?: string
  output?: string
  title: string
}) {
  const hasContent = Boolean(error || output)
  return (
    <details className={`rounded-holySm border border-hh-border bg-hh-panel-soft p-3 ${className ?? ''}`} open={Boolean(error)}>
      <summary className="cursor-pointer text-sm font-semibold text-hh-text">{title}</summary>
      {hasContent ? (
        <pre className="mt-3 max-h-40 overflow-auto rounded-holySm bg-hh-bg-elevated p-3 text-[11px] leading-5 text-hh-text-muted">
          {error ? `ERROR: ${error}\n\n` : ''}
          {output || ''}
        </pre>
      ) : (
        <p className="mt-2 text-xs leading-5 text-hh-text-muted">{emptyText}</p>
      )}
    </details>
  )
}
