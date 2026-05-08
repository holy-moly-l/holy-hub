type HolyHubBridgeEnvelope<T = unknown> = {
  ok: boolean
  data: T | null
  error: null | {
    code: string
    message: string
    details?: unknown
  }
  meta?: Record<string, unknown>
}

type HolyHubBridge = {
  call<T = unknown>(method: string, payload?: Record<string, unknown>): Promise<HolyHubBridgeEnvelope<T>>
  __activityWrapped?: boolean
}

declare global {
  interface Window {
    holyHubBridge?: HolyHubBridge
    holyHubShell?: {
      version: string
    }
  }
}

export {}
