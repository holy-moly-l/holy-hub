import {
  AlertTriangle,
  Bell,
  CheckCircle2,
  ChevronDown,
  CircleAlert,
  CircleHelp,
  Info,
  ListMusic,
  Mic,
  Network,
  RefreshCw,
  ServerCrash,
  Smartphone,
  TerminalSquare,
  X,
} from 'lucide-react'
import type { ComponentType } from 'react'
import { ActionButton, EmptyState, IconButton, StatusChip } from '@/components/ui'
import { cn } from '@/lib/utils'
import { type ActivityEvent, type LogEntry, type ToastMessage, useActivity } from '@/state/activity'

type BridgeState = 'checking' | 'online' | 'offline'

const activityIcons: Record<ActivityEvent['kind'], ComponentType<{ className?: string }>> = {
  command: Mic,
  music: ListMusic,
  network: Network,
  remote: Smartphone,
  error: CircleAlert,
  warning: AlertTriangle,
  system: Info,
}

const toastIcons: Record<ToastMessage['tone'], ComponentType<{ className?: string }>> = {
  success: CheckCircle2,
  error: CircleAlert,
  warning: AlertTriangle,
  info: Info,
}

const toastClasses: Record<ToastMessage['tone'], string> = {
  success: 'border-hh-success/35 bg-hh-success/10 text-hh-success',
  error: 'border-hh-danger/35 bg-hh-danger/10 text-hh-danger',
  warning: 'border-hh-warning/35 bg-hh-warning/10 text-hh-warning',
  info: 'border-hh-border bg-hh-panel text-hh-text',
}

export function ActivityLayer({ bridgeState, onReconnect }: { bridgeState: BridgeState; onReconnect: () => void }) {
  const { activity, clearLogs, lastError, logs } = useActivity()
  const latestActivity = activity.slice(0, 8)
  const latestLogs = logs.slice(0, 8)

  return (
    <div className="fixed bottom-4 right-4 z-popover grid w-[320px] gap-2" data-testid="activity-layer">
      <details className="rounded-holyMd border border-hh-border bg-hh-panel/95 shadow-hh-panel backdrop-blur">
        <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 px-4 py-3">
          <span className="flex min-w-0 items-center gap-2">
            <Bell className="size-4 text-hh-sand" aria-hidden="true" />
            <span className="truncate text-sm font-semibold text-hh-text">Activity & logs</span>
          </span>
          <span className="flex shrink-0 items-center gap-2">
            <StatusChip dot={false} label={lastError ? 'error' : `${latestActivity.length}/${latestLogs.length}`} tone={lastError ? 'danger' : 'neutral'} />
            <ChevronDown className="size-4 text-hh-text-subtle" aria-hidden="true" />
          </span>
        </summary>

        <div className="grid max-h-[520px] gap-3 overflow-y-auto border-t border-hh-border p-3">
          {bridgeState !== 'online' ? <ReconnectPanel bridgeState={bridgeState} onReconnect={onReconnect} /> : null}

          <section className="rounded-holySm border border-hh-border bg-hh-bg-elevated/70">
            <header className="flex min-h-10 items-center justify-between gap-3 border-b border-hh-border px-3">
              <span className="flex min-w-0 items-center gap-2">
                <Bell className="size-4 text-hh-sand" aria-hidden="true" />
                <span className="truncate text-sm font-semibold text-hh-text">Activity feed</span>
              </span>
              <StatusChip dot={false} label={`${latestActivity.length} events`} tone="neutral" />
            </header>
            <div className="p-3">
              {latestActivity.length > 0 ? (
                <div className="grid max-h-60 gap-2 overflow-y-auto pr-1">
                  {latestActivity.map((item) => (
                    <ActivityRow event={item} key={item.id} />
                  ))}
                </div>
              ) : (
                <EmptyState
                  className="min-h-28"
                  description="Здесь будут последние команды, music/network/remote события и warnings/errors."
                  icon={Bell}
                  title="Событий пока нет"
                />
              )}
            </div>
          </section>

          <section className="rounded-holySm border border-hh-border bg-hh-bg-elevated/70">
            <header className="flex min-h-10 items-center justify-between gap-3 border-b border-hh-border px-3">
              <span className="flex min-w-0 items-center gap-2">
                <TerminalSquare className="size-4 text-hh-sand" aria-hidden="true" />
                <span className="truncate text-sm font-semibold text-hh-text">Log panel</span>
              </span>
              <StatusChip dot={false} label={lastError ? 'last error' : `${latestLogs.length} logs`} tone={lastError ? 'danger' : 'neutral'} />
            </header>
            <div className="p-3">
              {lastError ? <LastError entry={lastError} /> : null}
              {latestLogs.length > 0 ? (
                <div className="mt-3 grid max-h-60 gap-2 overflow-y-auto pr-1">
                  {latestLogs.map((entry) => (
                    <LogRow entry={entry} key={entry.id} />
                  ))}
                </div>
              ) : (
                <EmptyState className="min-h-28" description="Bridge-вызовы появятся здесь после действий в UI." icon={TerminalSquare} title="Логи пусты" />
              )}
              <ActionButton className="mt-3 w-full" icon={X} onClick={clearLogs} variant="ghost">
                Clear logs
              </ActionButton>
            </div>
          </section>
        </div>
      </details>
    </div>
  )
}

export function ToastViewport() {
  const { dismissToast, toasts } = useActivity()

  return (
    <div className="fixed right-4 top-24 z-modal grid w-[340px] gap-2" data-testid="toast-viewport">
      {toasts.map((toast) => (
        <ToastCard key={toast.id} onDismiss={() => dismissToast(toast.id)} toast={toast} />
      ))}
    </div>
  )
}

function ReconnectPanel({ bridgeState, onReconnect }: { bridgeState: BridgeState; onReconnect: () => void }) {
  return (
    <div className="rounded-holySm border border-hh-danger/35 bg-hh-danger/10 p-3">
      <div className="flex items-center gap-3">
        <ServerCrash className="size-5 shrink-0 text-hh-danger" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-sm font-semibold text-hh-text">{bridgeState === 'checking' ? 'Backend reconnecting' : 'Backend недоступен'}</h3>
          <p className="truncate text-xs text-hh-text-muted">UI работает, bridge actions ждут подключения.</p>
        </div>
        <ActionButton className="h-8 px-2.5" icon={RefreshCw} onClick={onReconnect} variant="danger">
          Reconnect
        </ActionButton>
      </div>
    </div>
  )
}

function ActivityRow({ event }: { event: ActivityEvent }) {
  const Icon = activityIcons[event.kind] ?? CircleHelp
  return (
    <div className="grid min-h-12 grid-cols-[20px_minmax(0,1fr)_auto] items-start gap-3 rounded-holySm border border-hh-border bg-hh-panel-soft p-3">
      <Icon className={cn('mt-0.5 size-4', event.kind === 'error' ? 'text-hh-danger' : event.kind === 'warning' ? 'text-hh-warning' : 'text-hh-sand')} aria-hidden="true" />
      <div className="min-w-0">
        <p className="truncate text-sm font-semibold text-hh-text">{event.title}</p>
        {event.description ? <p className="mt-1 line-clamp-2 text-xs leading-4 text-hh-text-muted">{event.description}</p> : null}
      </div>
      <span className="text-[11px] text-hh-text-subtle">{formatTime(event.time)}</span>
    </div>
  )
}

function LastError({ entry }: { entry: LogEntry }) {
  return (
    <details className="rounded-holySm border border-hh-danger/35 bg-hh-danger/10 p-3">
      <summary className="cursor-pointer text-sm font-semibold text-hh-text">Last backend error: {entry.method}</summary>
      <p className="mt-2 text-xs leading-5 text-hh-text-muted">{entry.message}</p>
      <pre className="mt-3 max-h-44 overflow-auto rounded-holySm bg-hh-bg-elevated p-3 text-[11px] leading-5 text-hh-text-muted">
        {JSON.stringify(entry.details ?? {}, null, 2)}
      </pre>
    </details>
  )
}

function LogRow({ entry }: { entry: LogEntry }) {
  return (
    <details className="rounded-holySm border border-hh-border bg-hh-panel-soft p-3">
      <summary className="flex min-h-7 cursor-pointer list-none items-center justify-between gap-3">
        <span className="truncate text-sm font-semibold text-hh-text">{entry.method}</span>
        <StatusChip dot={false} label={entry.tone} tone={logTone(entry.tone)} />
      </summary>
      <p className="mt-2 text-xs leading-5 text-hh-text-muted">{entry.message}</p>
      <pre className="mt-3 max-h-44 overflow-auto rounded-holySm bg-hh-bg-elevated p-3 text-[11px] leading-5 text-hh-text-muted">
        {JSON.stringify(entry.details ?? {}, null, 2)}
      </pre>
    </details>
  )
}

function ToastCard({ onDismiss, toast }: { onDismiss: () => void; toast: ToastMessage }) {
  const Icon = toastIcons[toast.tone]
  return (
    <div className={cn('rounded-holyMd border p-3 shadow-hh-panel backdrop-blur', toastClasses[toast.tone])}>
      <div className="flex items-start gap-3">
        <Icon className="mt-0.5 size-5 shrink-0" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-hh-text">{toast.title}</p>
          {toast.description ? <p className="mt-1 text-xs leading-5 text-hh-text-muted">{toast.description}</p> : null}
        </div>
        <IconButton className="size-7" icon={X} label="Закрыть уведомление" onClick={onDismiss} />
      </div>
    </div>
  )
}

function logTone(tone: LogEntry['tone']) {
  if (tone === 'ok') {
    return 'success'
  }
  if (tone === 'error') {
    return 'danger'
  }
  if (tone === 'warning') {
    return 'warning'
  }
  return 'neutral'
}

function formatTime(time: number) {
  return new Intl.DateTimeFormat('ru-RU', {
    hour: '2-digit',
    minute: '2-digit',
  }).format(time)
}
