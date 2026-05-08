import { contextBridge, ipcRenderer } from 'electron'

contextBridge.exposeInMainWorld('holyHubShell', {
  version: 'setup-shell',
})

contextBridge.exposeInMainWorld('holyHubBridge', {
  call(method: string, payload: Record<string, unknown> = {}) {
    return ipcRenderer.invoke('holy-hub:bridge-call', method, payload)
  },
})
