import { Camera, Gamepad2, Home, Lightbulb, Mic, Music2, Network, RefreshCw, Settings, Smartphone } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ActivityLayer, ToastViewport } from '@/components/global/ActivityLayer'
import { AppShell, type SidebarItem } from '@/components/layout'
import { ActionButton } from '@/components/ui'
import { prefetchBackendData } from '@/lib/backendPrefetch'
import { bridgeAvailable, callBridge } from '@/lib/bridgeClient'
import { CameraPage } from '@/pages/CameraPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { FridayPage } from '@/pages/FridayPage'
import { LightsPage } from '@/pages/LightsPage'
import { MusicPage } from '@/pages/MusicPage'
import { NetworkPage } from '@/pages/NetworkPage'
import { ProfilesPage } from '@/pages/ProfilesPage'
import { RemotePage } from '@/pages/RemotePage'
import { SettingsPage } from '@/pages/SettingsPage'
import { useActivity } from '@/state/activity'

type PageId = 'home' | 'friday' | 'music' | 'profiles' | 'network' | 'remote' | 'lights' | 'camera' | 'settings'
type BridgeState = 'checking' | 'online' | 'offline'

const pageMeta: Record<PageId, { label: string; subtitle: string }> = {
  home: { label: 'Главная', subtitle: 'Сводка Holy Hub и быстрые действия' },
  friday: { label: 'Пятница', subtitle: 'Голосовой ассистент и текстовые команды' },
  music: { label: 'Музыка', subtitle: 'Локальный плеер и библиотека' },
  profiles: { label: 'Профили', subtitle: 'Рабочий и игровой режимы ПК' },
  network: { label: 'Сеть', subtitle: 'VPN, Zapret и туннели' },
  remote: { label: 'Remote', subtitle: 'Мобильный пульт и relay-состояние' },
  lights: { label: '\u0421\u0432\u0435\u0442', subtitle: 'SmartLife \u043b\u0430\u043c\u043f\u043e\u0447\u043a\u0438 \u0438 Tuya Cloud \u0443\u043f\u0440\u0430\u0432\u043b\u0435\u043d\u0438\u0435' },
  camera: { label: 'Камера', subtitle: 'Управление музыкой жестами через вебкамеру' },
  settings: { label: 'Настройки', subtitle: 'Параметры приложения и bridge' },
}

const navDefinitions: Array<Omit<SidebarItem, 'active'>> = [
  { id: 'home', label: 'Главная', icon: Home },
  { id: 'friday', label: 'Пятница', icon: Mic },
  { id: 'music', label: 'Музыка', icon: Music2 },
  { id: 'profiles', label: 'Профили', icon: Gamepad2 },
  { id: 'network', label: 'Сеть', icon: Network },
  { id: 'remote', label: 'Remote', icon: Smartphone },
  { id: 'lights', label: '\u0421\u0432\u0435\u0442', icon: Lightbulb },
  { id: 'camera', label: 'Камера', icon: Camera },
  { id: 'settings', label: 'Настройки', icon: Settings },
]

function App() {
  const [activePage, setActivePage] = useState<PageId>('home')
  const [bridgeState, setBridgeState] = useState<BridgeState>('checking')
  const [bridgeMessage, setBridgeMessage] = useState('Проверка bridge')
  const lastPrefetchAt = useRef(0)
  const { notify, recordActivity, recordLog } = useActivity()

  const navItems = useMemo(
    () => navDefinitions.map((item) => ({ ...item, active: item.id === activePage })),
    [activePage],
  )

  const warmBackend = useCallback(async () => {
    const now = Date.now()
    if (now - lastPrefetchAt.current < 15000) {
      return
    }
    lastPrefetchAt.current = now
    const startedAt = performance.now()
    const result = await prefetchBackendData()
    const durationMs = Math.round(performance.now() - startedAt)

    recordActivity({
      kind: 'system',
      title: 'Backend preloaded',
      description: `${result.ok}/${result.total} safe endpoints read in ${durationMs} ms.`,
    })

    if (result.failed.length > 0) {
      recordLog({
        method: 'backend.prefetch',
        tone: 'warning',
        message: `${result.failed.length} backend prefetch calls need attention.`,
        details: result.failed,
      })
    }
  }, [recordActivity, recordLog])

  const checkBackend = useCallback(async () => {
    if (!bridgeAvailable()) {
      setBridgeState('offline')
      setBridgeMessage('Backend недоступен в web preview')
      recordLog({
        method: 'app.getAppStatus',
        tone: 'error',
        message: 'Backend недоступен в web preview.',
      })
      return
    }

    setBridgeState('checking')
    setBridgeMessage('Проверка bridge')

    try {
      const response = await callBridge('app.getAppStatus')
      if (response.ok) {
        setBridgeState('online')
        setBridgeMessage('Backend online')
        recordActivity({
          kind: 'system',
          title: 'Backend online',
          description: 'Bridge connection restored.',
        })
        notify({
          tone: 'success',
          title: 'Backend online',
          description: 'Holy Hub bridge подключен.',
        })
        void warmBackend()
        return
      }
      setBridgeState('offline')
      setBridgeMessage(response.error?.message ?? 'Backend offline')
      recordLog({
        method: 'app.getAppStatus',
        tone: 'error',
        message: response.error?.message ?? 'Backend offline',
        details: response,
      })
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Backend offline'
      setBridgeState('offline')
      setBridgeMessage(message)
      recordLog({
        method: 'app.getAppStatus',
        tone: 'error',
        message,
        details: { error: message },
      })
    }
  }, [notify, recordActivity, recordLog, warmBackend])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void checkBackend()
    }, 0)

    return () => window.clearTimeout(timer)
  }, [checkBackend])

  const handleNavigate = (id: string) => {
    const pageId = id as PageId
    setActivePage(pageId)
    recordActivity({
      kind: 'system',
      title: `Open ${pageMeta[pageId]?.label ?? id}`,
      description: pageMeta[pageId]?.subtitle,
    })
  }

  const currentPage = pageMeta[activePage]
  const backendTone = bridgeState === 'online' ? 'success' : bridgeState === 'checking' ? 'warning' : 'danger'

  return (
    <>
      <AppShell
        backendStatus={bridgeMessage}
        backendStatusTone={backendTone}
        navItems={navItems}
        onNavigate={handleNavigate}
        subtitle={currentPage.subtitle}
        title="HOLY HUB"
        topBarActions={
          <ActionButton icon={RefreshCw} onClick={() => void checkBackend()}>
            Обновить
          </ActionButton>
        }
      >
        <PageContent activePage={activePage} bridgeState={bridgeState} onNavigate={setActivePage} />
      </AppShell>
      <ActivityLayer bridgeState={bridgeState} onReconnect={() => void checkBackend()} />
      <ToastViewport />
    </>
  )
}

type PageContentProps = {
  activePage: PageId
  bridgeState: BridgeState
  onNavigate: (page: PageId) => void
}

function PageContent({ activePage, bridgeState, onNavigate }: PageContentProps) {
  if (activePage === 'home') {
    return <DashboardPage bridgeState={bridgeState} onNavigate={onNavigate} />
  }

  if (activePage === 'friday') {
    return <FridayPage />
  }

  if (activePage === 'music') {
    return <MusicPage />
  }

  if (activePage === 'profiles') {
    return <ProfilesPage />
  }

  if (activePage === 'network') {
    return <NetworkPage />
  }

  if (activePage === 'remote') {
    return <RemotePage />
  }

  if (activePage === 'lights') {
    return <LightsPage />
  }

  if (activePage === 'camera') {
    return <CameraPage />
  }

  return <SettingsPage bridgeState={bridgeState} />
}

export default App
