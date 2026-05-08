export type BridgeEnvelope<T = unknown> = {
  ok: boolean
  data: T | null
  error: null | {
    code: string
    message: string
    details?: unknown
  }
  meta?: Record<string, unknown>
}

export function bridgeAvailable() {
  return Boolean(window.holyHubBridge)
}

export async function callBridge<T>(method: string, payload?: Record<string, unknown>): Promise<BridgeEnvelope<T>> {
  if (!window.holyHubBridge) {
    return {
      ok: false,
      data: null,
      error: {
        code: 'BRIDGE_UNAVAILABLE',
        message: 'Bridge недоступен в web preview.',
      },
      meta: {
        method,
        timestamp: Date.now() / 1000,
        bridgeVersion: 'web-preview',
      },
    }
  }

  return window.holyHubBridge.call<T>(method, payload)
}
