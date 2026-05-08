/* eslint-disable react-refresh/only-export-components */
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from 'react'

export type ActivityKind = 'command' | 'music' | 'network' | 'remote' | 'error' | 'warning' | 'system'
export type ToastTone = 'success' | 'error' | 'warning' | 'info'
export type LogTone = 'ok' | 'error' | 'warning' | 'info'

export type ActivityEvent = {
  id: string
  kind: ActivityKind
  title: string
  description?: string
  time: number
}

export type LogEntry = {
  id: string
  method: string
  tone: LogTone
  message: string
  details?: unknown
  time: number
}

export type ToastMessage = {
  id: string
  tone: ToastTone
  title: string
  description?: string
  time: number
}

type ActivityContextValue = {
  activity: ActivityEvent[]
  logs: LogEntry[]
  toasts: ToastMessage[]
  lastError: LogEntry | null
  recordActivity: (event: Omit<ActivityEvent, 'id' | 'time'>) => void
  recordLog: (entry: Omit<LogEntry, 'id' | 'time'>) => void
  notify: (toast: Omit<ToastMessage, 'id' | 'time'>) => void
  dismissToast: (id: string) => void
  clearLogs: () => void
}

const ActivityContext = createContext<ActivityContextValue | null>(null)

const secretMarkers = ['token', 'secret', 'password', 'api_key', 'apikey', 'authorization', 'key']

export function ActivityProvider({ children }: { children: ReactNode }) {
  const [activity, setActivity] = useState<ActivityEvent[]>([])
  const [logs, setLogs] = useState<LogEntry[]>([])
  const [toasts, setToasts] = useState<ToastMessage[]>([])
  const recentToastRef = useRef<Map<string, number>>(new Map())

  const recordActivity = useCallback((event: Omit<ActivityEvent, 'id' | 'time'>) => {
    setActivity((items) =>
      [
        {
          id: crypto.randomUUID(),
          time: Date.now(),
          ...event,
        },
        ...items,
      ].slice(0, 48),
    )
  }, [])

  const notify = useCallback((toast: Omit<ToastMessage, 'id' | 'time'>) => {
    const dedupeKey = `${toast.tone}:${toast.title}:${toast.description ?? ''}`
    const now = Date.now()
    const lastSeen = recentToastRef.current.get(dedupeKey) ?? 0
    if (now - lastSeen < 5000) {
      return
    }
    recentToastRef.current.set(dedupeKey, now)

    const id = crypto.randomUUID()
    setToasts((items) => [{ id, time: now, ...toast }, ...items].slice(0, 4))
    window.setTimeout(() => {
      setToasts((items) => items.filter((item) => item.id !== id))
    }, toast.tone === 'error' ? 6500 : 4200)
  }, [])

  const recordLog = useCallback(
    (entry: Omit<LogEntry, 'id' | 'time'>) => {
      const logEntry: LogEntry = {
        id: crypto.randomUUID(),
        time: Date.now(),
        ...entry,
        details: sanitizeForLog(entry.details),
      }
      setLogs((items) => [logEntry, ...items].slice(0, 80))

      if (entry.tone === 'error') {
        recordActivity({
          kind: 'error',
          title: entry.method,
          description: entry.message,
        })
        if (shouldNotifyError(entry.method)) {
          notify({
            tone: 'error',
            title: 'Backend error',
            description: entry.message,
          })
        }
      }
    },
    [notify, recordActivity],
  )

  const dismissToast = useCallback((id: string) => {
    setToasts((items) => items.filter((item) => item.id !== id))
  }, [])

  const clearLogs = useCallback(() => {
    setLogs([])
  }, [])

  const value = useMemo<ActivityContextValue>(
    () => ({
      activity,
      logs,
      toasts,
      lastError: logs.find((entry) => entry.tone === 'error') ?? null,
      recordActivity,
      recordLog,
      notify,
      dismissToast,
      clearLogs,
    }),
    [activity, clearLogs, dismissToast, logs, notify, recordActivity, recordLog, toasts],
  )

  return <ActivityContext.Provider value={value}>{children}</ActivityContext.Provider>
}

export function useActivity() {
  const value = useContext(ActivityContext)
  if (!value) {
    throw new Error('useActivity must be used inside ActivityProvider')
  }
  return value
}

function isActionMethod(method: string) {
  return !method.endsWith('.getStatus') && !method.startsWith('app.get') && !method.startsWith('hub.get') && !method.includes('getSettings')
}

function shouldNotifyError(method: string) {
  return isActionMethod(method)
}

export function sanitizeForLog(value: unknown, depth = 0): unknown {
  if (depth > 6) {
    return '[Max depth]'
  }
  if (Array.isArray(value)) {
    return value.slice(0, 80).map((item) => sanitizeForLog(item, depth + 1))
  }
  if (!value || typeof value !== 'object') {
    return value
  }

  const safe: Record<string, unknown> = {}
  for (const [key, item] of Object.entries(value as Record<string, unknown>)) {
    const lowered = key.toLowerCase()
    if (secretMarkers.some((marker) => lowered.includes(marker))) {
      safe[key] = item ? '***' : item
      continue
    }
    safe[key] = sanitizeForLog(item, depth + 1)
  }
  return safe
}
