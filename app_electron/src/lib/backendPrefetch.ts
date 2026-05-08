import { callBridge, type BridgeEnvelope } from '@/lib/bridgeClient'

type PrefetchTask = {
  method: string
  payload?: Record<string, unknown>
}

export type BackendPrefetchResult = {
  total: number
  ok: number
  failed: Array<{
    method: string
    message: string
  }>
}

const SAFE_PREFETCH_TASKS: PrefetchTask[] = [
  { method: 'app.getActivity' },
  { method: 'app.getSystemStats' },
  { method: 'hub.getModules' },
  { method: 'hub.getReadyModules' },
  { method: 'assistant.getStatus' },
  { method: 'assistant.getSettings' },
  { method: 'music.getStatus' },
  { method: 'music.getLibrary', payload: { limit: 600 } },
  { method: 'profiles.getStatus' },
  { method: 'profiles.getWorkApps' },
  { method: 'profiles.getSteamGames' },
  { method: 'network.getStatus' },
  { method: 'network.getVpnRoutes' },
  { method: 'network.getZapretStrategies' },
  { method: 'remote.getStatus' },
  { method: 'camera.getStatus' },
  { method: 'smartLights.getStatus' },
]

async function runPrefetchTask(task: PrefetchTask): Promise<{ task: PrefetchTask; response: BridgeEnvelope }> {
  return {
    task,
    response: await callBridge(task.method, task.payload),
  }
}

export async function prefetchBackendData(concurrency = 4): Promise<BackendPrefetchResult> {
  const queue = [...SAFE_PREFETCH_TASKS]
  const results: Array<{ task: PrefetchTask; response: BridgeEnvelope }> = []

  async function worker() {
    while (queue.length > 0) {
      const task = queue.shift()
      if (!task) {
        return
      }
      results.push(await runPrefetchTask(task))
    }
  }

  await Promise.all(Array.from({ length: Math.max(1, concurrency) }, () => worker()))

  return {
    total: results.length,
    ok: results.filter((result) => result.response.ok).length,
    failed: results
      .filter((result) => !result.response.ok)
      .map((result) => ({
        method: result.task.method,
        message: result.response.error?.message ?? 'Backend prefetch failed.',
      })),
  }
}
