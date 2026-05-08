import {
  AlertTriangle,
  Bot,
  Brush,
  Cloud,
  ExternalLink,
  KeyRound,
  Lightbulb,
  Mic,
  Music2,
  RefreshCw,
  RotateCcw,
  Save,
  Server,
  Settings2,
  ShieldAlert,
  SlidersHorizontal,
  TerminalSquare,
  Volume2,
} from 'lucide-react'
import type { ComponentType } from 'react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { ActionButton, Card, EmptyState, ErrorState, LoadingState, SectionHeader, StatusChip, ToggleRow } from '@/components/ui'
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

type AssistantSettings = Record<string, unknown>
type SelectOption = { label: string; value: string; provider?: string }
type AssistantOptions = {
  aiProviders?: SelectOption[]
  ttsProviders?: SelectOption[]
  ttsVoices?: SelectOption[]
  voskModels?: SelectOption[]
  microphones?: SelectOption[]
  limits?: {
    ttsRate?: { min?: number; max?: number; step?: number }
    ttsVolume?: { min?: number; max?: number; step?: number }
  }
}

function mergeAssistantOptions(current: AssistantOptions | null, incoming: AssistantOptions | null): AssistantOptions | null {
  if (!current) {
    return incoming
  }
  if (!incoming) {
    return current
  }
  return {
    aiProviders: incoming.aiProviders?.length ? incoming.aiProviders : current.aiProviders,
    ttsProviders: incoming.ttsProviders?.length ? incoming.ttsProviders : current.ttsProviders,
    ttsVoices: incoming.ttsVoices?.length ? incoming.ttsVoices : current.ttsVoices,
    voskModels: incoming.voskModels?.length ? incoming.voskModels : current.voskModels,
    microphones: incoming.microphones?.length ? incoming.microphones : current.microphones,
    limits: incoming.limits ?? current.limits,
  }
}

type MusicStatus = {
  volume?: number | null
  library?: {
    ok?: boolean
    data?: {
      roots?: string[]
      audioFileCount?: number
      truncated?: boolean
    }
  }
  outputDevice?: string
  output_device?: string
}

type RemoteStatus = {
  mobileServer?: {
    running?: boolean
    port?: number | string
  }
  cloudflareTunnel?: {
    running?: boolean
    publicUrl?: string
    lastError?: string
  }
  githubMobileLink?: {
    configured?: boolean
    rawUrl?: string
    htmlUrl?: string
  }
  vpsRelay?: {
    running?: boolean
    serverUrl?: string
    defaultServerUrl?: string
    lastError?: string
  }
}

type DraftSettings = {
  aiProvider: string
  openaiBaseUrl: string
  openaiModel: string
  ollamaBaseUrl: string
  ollamaModel: string
  voskModelPath: string
  microphoneDeviceId: string
  ttsProvider: string
  ttsVoice: string
  ttsRate: string
  ttsVolume: string
  soundcloudToken: string
  smartlifeEndpoint: string
  smartlifeAccessId: string
  smartlifeAccessSecret: string
  smartlifeDevices: string
  theme: string
  density: string
  accentMode: string
  riskyConfirmations: boolean
  debugMode: boolean
}

type SettingsSectionId = 'appearance' | 'assistant' | 'music' | 'lights' | 'remote' | 'safety'

const defaultDraft: DraftSettings = {
  aiProvider: 'openai',
  openaiBaseUrl: '',
  openaiModel: '',
  ollamaBaseUrl: 'http://localhost:11434',
  ollamaModel: '',
  voskModelPath: '',
  microphoneDeviceId: '',
  ttsProvider: 'system',
  ttsVoice: '',
  ttsRate: '',
  ttsVolume: '',
  soundcloudToken: '',
  smartlifeEndpoint: 'https://openapi.tuyaeu.com',
  smartlifeAccessId: '',
  smartlifeAccessSecret: '',
  smartlifeDevices: '',
  theme: 'holy_moly_dark',
  density: 'comfortable',
  accentMode: 'coral',
  riskyConfirmations: true,
  debugMode: false,
}

const settingsSections: Array<{
  id: SettingsSectionId
  title: string
  description: string
  icon: ComponentType<{ className?: string }>
}> = [
  {
    id: 'appearance',
    title: 'Внешний вид',
    description: 'Тема, плотность и визуальный комфорт.',
    icon: Brush,
  },
  {
    id: 'assistant',
    title: 'Пятница',
    description: 'AI, голос, микрофон и TTS.',
    icon: Bot,
  },
  {
    id: 'music',
    title: 'Музыка',
    description: 'Папки библиотеки, вывод и SoundCloud.',
    icon: Music2,
  },
  {
    id: 'lights',
    title: 'Умный свет',
    description: 'Доступ SmartLife / Tuya и список устройств.',
    icon: Lightbulb,
  },
  {
    id: 'remote',
    title: 'Remote',
    description: 'Mobile server, GitHub и статус relay.',
    icon: Cloud,
  },
  {
    id: 'safety',
    title: 'Безопасность',
    description: 'Подтверждения, логи и локальный сброс.',
    icon: ShieldAlert,
  },
]

export function SettingsPage({ bridgeState }: { bridgeState: 'checking' | 'online' | 'offline' }) {
  const [assistantSettings, setAssistantSettings] = useState<AssistantSettings>({})
  const [assistantOptions, setAssistantOptions] = useState<AssistantOptions | null>(null)
  const [musicStatus, setMusicStatus] = useState<MusicStatus | null>(null)
  const [remoteStatus, setRemoteStatus] = useState<RemoteStatus | null>(null)
  const [draft, setDraft] = useState<DraftSettings>(defaultDraft)
  const [isLoading, setIsLoading] = useState(true)
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')
  const [logs, setLogs] = useState<LogEntry[]>([])
  const [activeSection, setActiveSection] = useState<SettingsSectionId>('assistant')

  const appendLog = useCallback((method: string, response: BridgeEnvelope<unknown>) => {
    const statusValue: LogEntry['status'] = response.ok
      ? response.data && typeof response.data === 'object' && 'implemented' in response.data
        ? 'pending'
        : 'ok'
      : 'error'
    const message = response.ok
      ? response.data && typeof response.data === 'object' && 'reason' in response.data
        ? String(response.data.reason)
        : 'Вызов bridge завершён.'
      : response.error?.message ?? 'Ошибка вызова bridge.'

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

  const loadSettings = useCallback(async () => {
    setIsLoading(true)
    setError('')

    const [assistantResponse, initialOptionsResponse, musicResponse, remoteResponse] = await Promise.all([
      callBridge<AssistantSettings>('assistant.getSettings'),
      callBridge<AssistantOptions>('assistant.getOptions'),
      callBridge<MusicStatus>('music.getStatus'),
      callBridge<RemoteStatus>('remote.getStatus'),
    ])

    let optionsResponse = initialOptionsResponse
    const hasMicrophoneOptions = Boolean(initialOptionsResponse.ok && initialOptionsResponse.data?.microphones?.length)
    if (!hasMicrophoneOptions) {
      const retryOptionsResponse = await callBridge<AssistantOptions>('assistant.getOptions')
      appendLog('assistant.getOptions.retry', retryOptionsResponse)
      if (retryOptionsResponse.ok && retryOptionsResponse.data) {
        optionsResponse = retryOptionsResponse
      }
    }

    appendLog('assistant.getSettings', assistantResponse)
    appendLog('assistant.getOptions', optionsResponse)
    appendLog('music.getStatus', musicResponse)
    appendLog('remote.getStatus', remoteResponse)

    if (assistantResponse.ok && assistantResponse.data) {
      const settings = assistantResponse.data
      setAssistantSettings(settings)
      setDraft((current) => ({ ...current, ...settingsToDraft(settings) }))
    } else {
      setAssistantSettings({})
      setError(assistantResponse.error?.message ?? 'Не удалось прочитать настройки ассистента.')
    }

    setAssistantOptions((current) =>
      mergeAssistantOptions(current, optionsResponse.ok && optionsResponse.data ? optionsResponse.data : null),
    )
    setMusicStatus(musicResponse.ok && musicResponse.data ? musicResponse.data : null)
    setRemoteStatus(remoteResponse.ok && remoteResponse.data ? remoteResponse.data : null)
    setIsLoading(false)
  }, [appendLog])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadSettings()
    }, 0)

    return () => window.clearTimeout(timer)
  }, [loadSettings])

  const musicFolders = musicStatus?.library?.data?.roots ?? []
  const musicCount = musicStatus?.library?.data?.audioFileCount ?? 0
  const outputDevice = musicStatus?.outputDevice || musicStatus?.output_device || 'ожидается настройка backend'
  const remoteLink = remoteStatus?.githubMobileLink?.rawUrl || remoteStatus?.githubMobileLink?.htmlUrl || remoteStatus?.cloudflareTunnel?.publicUrl || ''
  const backendTone = bridgeState === 'online' ? 'success' : bridgeState === 'checking' ? 'warning' : 'danger'
  const secretKeys = useMemo(() => Object.keys(assistantSettings).filter(isSecretKey), [assistantSettings])
  const hasSoundCloudToken = assistantSettings.soundcloud_oauth_token === '***' || Boolean(draft.soundcloudToken.trim())
  const aiProviderOptions = withCurrentOption(assistantOptions?.aiProviders, draft.aiProvider)
  const selectedTtsProvider = draft.ttsProvider || inferTtsProvider(draft.ttsVoice, defaultDraft.ttsProvider)
  const ttsProviderOptions = withCurrentOption(assistantOptions?.ttsProviders, selectedTtsProvider)
  const filteredTtsVoiceOptions = withCurrentOption(
    (assistantOptions?.ttsVoices ?? []).filter((option) => !option.provider || option.provider === selectedTtsProvider),
    draft.ttsVoice,
    draft.ttsVoice ? shortOptionLabel(draft.ttsVoice) : 'Выберите голос',
  )
  const voskModelOptions = withCurrentOption(assistantOptions?.voskModels, draft.voskModelPath, draft.voskModelPath || 'Автоопределение')
  const microphoneOptions = withCurrentOption(assistantOptions?.microphones, draft.microphoneDeviceId, draft.microphoneDeviceId || 'Системный по умолчанию')
  const ttsRateMin = assistantOptions?.limits?.ttsRate?.min ?? 120
  const ttsRateMax = assistantOptions?.limits?.ttsRate?.max ?? 190
  const ttsRateStep = assistantOptions?.limits?.ttsRate?.step ?? 1
  const ttsVolumeMin = assistantOptions?.limits?.ttsVolume?.min ?? 20
  const ttsVolumeMax = assistantOptions?.limits?.ttsVolume?.max ?? 100
  const ttsVolumeStep = assistantOptions?.limits?.ttsVolume?.step ?? 1
  const hasUnsavedVoiceDraft = Boolean(
    draft.aiProvider !== getString(assistantSettings, 'ai_provider', defaultDraft.aiProvider) ||
      draft.openaiBaseUrl !== getString(assistantSettings, 'openai_base_url', '') ||
      draft.openaiModel !== getString(assistantSettings, 'openai_model', '') ||
      draft.ollamaBaseUrl !== getString(assistantSettings, 'ollama_base_url', defaultDraft.ollamaBaseUrl) ||
      draft.ollamaModel !== getString(assistantSettings, 'ollama_model', '') ||
      draft.voskModelPath !== getString(assistantSettings, 'vosk_model_path', '') ||
      draft.microphoneDeviceId !== getString(assistantSettings, 'microphone_device_id', '') ||
      draft.ttsProvider !== getString(assistantSettings, 'tts_provider', defaultDraft.ttsProvider) ||
      draft.ttsVoice !== getString(assistantSettings, 'tts_voice_id', '') ||
      draft.ttsRate !== getString(assistantSettings, 'tts_rate', '') ||
      draft.ttsVolume !== getString(assistantSettings, 'tts_volume', '')
  )

  const updateDraft = (key: keyof DraftSettings, value: string | boolean) => {
    setDraft((current) => ({ ...current, [key]: value }))
  }

  const updateTtsProvider = (value: string) => {
    setDraft((current) => {
      const matchingVoice = (assistantOptions?.ttsVoices ?? []).find((option) => option.provider === value)?.value ?? ''
      const keepCurrentVoice =
        current.ttsVoice &&
        (assistantOptions?.ttsVoices ?? []).some((option) => option.value === current.ttsVoice && option.provider === value)
      return {
        ...current,
        ttsProvider: value,
        ttsVoice: keepCurrentVoice ? current.ttsVoice : matchingVoice,
      }
    })
  }

  const saveAssistant = async () => {
    setIsSaving(true)
    setError('')
    const payload = {
      ai_provider: draft.aiProvider,
      openai_base_url: draft.openaiBaseUrl,
      openai_model: draft.openaiModel,
      ollama_base_url: draft.ollamaBaseUrl,
      ollama_model: draft.ollamaModel,
      vosk_model_path: draft.voskModelPath,
      microphone_device_id: draft.microphoneDeviceId || undefined,
      tts_provider: draft.ttsProvider,
      tts_voice_id: draft.ttsVoice,
      tts_rate: draft.ttsRate ? Number(draft.ttsRate) : undefined,
      tts_volume: draft.ttsVolume ? Number(draft.ttsVolume) : undefined,
      soundcloud_oauth_token: draft.soundcloudToken || undefined,
      smartlife_endpoint: draft.smartlifeEndpoint,
      smartlife_access_id: draft.smartlifeAccessId,
      smartlife_access_secret: draft.smartlifeAccessSecret || undefined,
      smartlife_devices: draft.smartlifeDevices,
    }
    const response = await callBridge<{ implemented?: boolean; reason?: string }>('assistant.updateSettings', payload)
    appendLog('assistant.updateSettings', response)
    if (!response.ok) {
      setError(response.error?.message ?? 'Не удалось сохранить настройки ассистента.')
    }
    setIsSaving(false)
  }

  const resetUiState = () => {
    setDraft((current) => ({
      ...current,
      theme: defaultDraft.theme,
      density: defaultDraft.density,
      accentMode: defaultDraft.accentMode,
      riskyConfirmations: true,
      debugMode: false,
    }))
  }

  return (
    <div className="grid min-w-0 gap-4">
      <Card tone="accent">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="text-3xl font-semibold tracking-[0.04em] text-hh-text">Настройки</h2>
              <StatusChip label={bridgeState === 'online' ? 'Backend онлайн' : 'Backend офлайн'} tone={backendTone} />
              <StatusChip label={hasUnsavedVoiceDraft ? 'Есть несохранённые изменения' : 'Синхронизировано'} tone={hasUnsavedVoiceDraft ? 'warning' : 'success'} />
            </div>
            <p className="mt-3 max-w-3xl text-sm leading-6 text-hh-text-muted">
              Единое место для настроек голоса, музыки, SmartLife и Remote. Секреты остаются скрытыми, backend остаётся источником
              истины, а страница теперь показывает по одному смысловому разделу за раз вместо перегруженного полотна.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <ActionButton disabled={isSaving} icon={Save} onClick={() => void saveAssistant()} variant="primary">
              {isSaving ? 'Сохраняю...' : 'Сохранить изменения'}
            </ActionButton>
            <ActionButton icon={RefreshCw} onClick={() => void loadSettings()}>
              Обновить
            </ActionButton>
            <ActionButton icon={RotateCcw} onClick={resetUiState} variant="ghost">
              Сбросить UI
            </ActionButton>
          </div>
        </div>
      </Card>

      {error ? <ErrorState description={error} retryLabel="Повторить" title="Ошибка настроек" onRetry={() => void loadSettings()} /> : null}

      <div className="grid grid-cols-[260px_minmax(0,1fr)_320px] gap-4">
        <aside className="grid content-start gap-4">
          <Card>
            <SectionHeader description="Структура как в хорошем desktop-приложении" title="Разделы" />
            <div className="mt-4 grid gap-2">
              {settingsSections.map((section) => (
                <SettingsNavButton
                  active={activeSection === section.id}
                  description={section.description}
                  icon={section.icon}
                  key={section.id}
                  onClick={() => setActiveSection(section.id)}
                  title={section.title}
                />
              ))}
            </div>
          </Card>

          <Card>
            <SectionHeader title="Краткая сводка" />
            <div className="mt-4 space-y-2">
              <StatusLine label="Bridge backend" ok={bridgeState === 'online'} warningWhenFalse />
              <StatusLine label="Настройки ассистента" ok={Object.keys(assistantSettings).length > 0} warningWhenFalse />
              <StatusLine label="Статус музыки" ok={Boolean(musicStatus)} warningWhenFalse />
              <StatusLine label="Статус Remote" ok={Boolean(remoteStatus)} warningWhenFalse />
            </div>
          </Card>
        </aside>

        <div className="grid min-w-0 gap-4">
          {activeSection === 'appearance' ? (
            <Card>
              <SectionHeader action={<StatusChip label={draft.theme} tone="accent" />} description="Тема, плотность и акцент" title="Внешний вид" />
              <div className="mt-5 grid gap-3 md:grid-cols-2">
                <SelectField
                  icon={Brush}
                  label="Тема"
                  onChange={(value) => updateDraft('theme', value)}
                  options={[{ label: 'holy_moly_dark', value: 'holy_moly_dark' }]}
                  value={draft.theme}
                />
                <SelectField
                  icon={SlidersHorizontal}
                  label="Плотность"
                  onChange={(value) => updateDraft('density', value)}
                  options={[
                    { label: 'Комфортно', value: 'comfortable' },
                    { label: 'Компактно', value: 'compact' },
                  ]}
                  value={draft.density}
                />
                <SelectField
                  icon={Settings2}
                  label="Акцент"
                  onChange={(value) => updateDraft('accentMode', value)}
                  options={[
                    { label: 'Коралл', value: 'coral' },
                    { label: 'Песочный', value: 'sand' },
                  ]}
                  value={draft.accentMode}
                />
              </div>
              <div className="mt-5 grid gap-3 md:grid-cols-3">
                <SettingsPreviewTile label="Тема окна" value="Тёмная holy theme" />
                <SettingsPreviewTile label="Плотность" value={draft.density === 'compact' ? 'Компактно' : 'Комфортно'} />
                <SettingsPreviewTile label="Акцент" value={draft.accentMode} />
              </div>
            </Card>
          ) : null}

          {activeSection === 'assistant' ? (
            <Card>
              <SectionHeader action={<StatusChip label={draft.aiProvider} tone="neutral" />} description="AI provider, голосовой стек и TTS" title="Пятница" />
              {isLoading ? (
                <LoadingState label="Читаю настройки ассистента" />
              ) : (
                <>
                  <div className="mt-5 grid gap-3 md:grid-cols-2">
                    <SelectField icon={Bot} label="Провайдер AI" onChange={(value) => updateDraft('aiProvider', value)} options={aiProviderOptions} value={draft.aiProvider} />
                    <SelectField icon={Mic} label="Микрофон" onChange={(value) => updateDraft('microphoneDeviceId', value)} options={microphoneOptions} value={draft.microphoneDeviceId} />
                    <SettingsField icon={Server} label="Базовый URL OpenAI" onChange={(value) => updateDraft('openaiBaseUrl', value)} value={draft.openaiBaseUrl} />
                    <SettingsField icon={Bot} label="Модель OpenAI" onChange={(value) => updateDraft('openaiModel', value)} value={draft.openaiModel} />
                    <SettingsField icon={Server} label="Базовый URL Ollama" onChange={(value) => updateDraft('ollamaBaseUrl', value)} value={draft.ollamaBaseUrl} />
                    <SettingsField icon={Bot} label="Модель Ollama" onChange={(value) => updateDraft('ollamaModel', value)} value={draft.ollamaModel} />
                    <SelectField icon={Mic} label="Модель Vosk" onChange={(value) => updateDraft('voskModelPath', value)} options={voskModelOptions} value={draft.voskModelPath} />
                  </div>

                  <div className="mt-6 rounded-holyMd border border-hh-border bg-hh-panel-soft p-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <h3 className="text-sm font-semibold text-hh-text">Голосовой вывод</h3>
                        <p className="mt-1 text-xs leading-5 text-hh-text-muted">Выбирай provider и голос из найденных вариантов, без ручного ввода строк.</p>
                      </div>
                      <StatusChip label={draft.ttsVoice ? 'Голос выбран' : 'Выбери голос'} tone={draft.ttsVoice ? 'success' : 'warning'} />
                    </div>
                    <div className="mt-4 grid gap-3 md:grid-cols-2">
                      <SelectField icon={Volume2} label="Провайдер TTS" onChange={updateTtsProvider} options={ttsProviderOptions} value={selectedTtsProvider} />
                      <SelectField icon={Volume2} label="Голос TTS" onChange={(value) => updateDraft('ttsVoice', value)} options={filteredTtsVoiceOptions} value={draft.ttsVoice} />
                    </div>
                    <div className="mt-4 grid gap-3 md:grid-cols-2">
                      <RangeField icon={SlidersHorizontal} label="Скорость TTS" max={ttsRateMax} min={ttsRateMin} onChange={(value) => updateDraft('ttsRate', String(value))} step={ttsRateStep} value={toRangeNumber(draft.ttsRate, 150)} valueLabel={"" + toRangeNumber(draft.ttsRate, 150)} />
                      <RangeField icon={Volume2} label="Громкость TTS" max={ttsVolumeMax} min={ttsVolumeMin} onChange={(value) => updateDraft('ttsVolume', String(value / 100))} step={ttsVolumeStep} value={toRangeNumber(draft.ttsVolume, 92)} valueLabel={"" + toRangeNumber(draft.ttsVolume, 92) + "%"} />
                    </div>
                  </div>
                </>
              )}
            </Card>
          ) : null}

          {activeSection === 'music' ? (
            <Card>
              <SectionHeader action={<StatusChip label={String(musicCount) + ' треков'} tone="neutral" />} description="Папки, устройство вывода и доступ к SoundCloud" title="Музыка" />
              <div className="mt-5 grid gap-3 md:grid-cols-2">
                <SettingsPreviewTile label="Папки" value={String(musicFolders.length)} />
                <SettingsPreviewTile label="Устройство вывода" value={outputDevice} />
                <SettingsPreviewTile label="Размер библиотеки" value={String(musicCount) + ' локальных треков'} />
                <SettingsPreviewTile label="Токен SoundCloud" value={hasSoundCloudToken ? 'Настроен' : 'Отсутствует'} />
              </div>
              <div className="mt-5 grid gap-3 rounded-holyMd border border-hh-border bg-hh-panel-soft p-4">
                <SettingsField icon={KeyRound} label={hasSoundCloudToken ? 'Токен SoundCloud OAuth сохранён' : 'Токен SoundCloud OAuth'} onChange={(value) => updateDraft('soundcloudToken', value)} placeholder={hasSoundCloudToken ? 'Токен уже сохранён. Введи новый, чтобы заменить.' : 'Вставь токен SoundCloud OAuth'} type="password" value={draft.soundcloudToken} />
                <div className="flex flex-wrap gap-2">
                  <ActionButton icon={ExternalLink} onClick={() => window.open('https://developers.soundcloud.com/docs/api#authentication', '_blank', 'noopener,noreferrer')}>
                    Открыть гайд по API SoundCloud
                  </ActionButton>
                  <ActionButton disabled={isSaving} icon={Save} onClick={() => void saveAssistant()} variant="primary">
                    Сохранить настройки музыки
                  </ActionButton>
                </div>
              </div>
              <div className="mt-5 max-h-56 overflow-y-auto rounded-holyMd border border-hh-border bg-hh-bg-elevated p-4">
                {musicFolders.length > 0 ? (
                  <div className="grid gap-2">
                    {musicFolders.map((folder) => (
                      <p className="break-all text-xs leading-5 text-hh-text-muted" key={folder}>
                        {folder}
                      </p>
                    ))}
                  </div>
                ) : (
                  <EmptyState description="music.getStatus пока не вернул список папок." title="Папки библиотеки не найдены" />
                )}
              </div>
            </Card>
          ) : null}

          {activeSection === 'lights' ? (
            <Card>
              <SectionHeader action={<StatusChip label={draft.smartlifeAccessId ? 'Настроено' : 'Не заполнено'} tone={draft.smartlifeAccessId ? 'success' : 'warning'} />} description="Доступ SmartLife / Tuya и охват ламп" title="Умный свет" />
              <div className="mt-5 grid gap-3 md:grid-cols-2">
                <SettingsField icon={Cloud} label="Endpoint Tuya" onChange={(value) => updateDraft('smartlifeEndpoint', value)} placeholder="https://openapi.tuyaeu.com" value={draft.smartlifeEndpoint} />
                <SettingsField icon={KeyRound} label="Access ID" onChange={(value) => updateDraft('smartlifeAccessId', value)} placeholder="Tuya Cloud Access ID" value={draft.smartlifeAccessId} />
                <SettingsField icon={KeyRound} label={assistantSettings.smartlife_access_secret === '***' ? 'Access Secret сохранён' : 'Access Secret'} onChange={(value) => updateDraft('smartlifeAccessSecret', value)} placeholder={assistantSettings.smartlife_access_secret === '***' ? 'Секрет уже сохранён. Введи новый, чтобы заменить.' : 'Tuya Cloud Access Secret'} type="password" value={draft.smartlifeAccessSecret} />
                <SettingsField icon={Lightbulb} label="ID ламп в группе" onChange={(value) => updateDraft('smartlifeDevices', value)} placeholder="id1, id2, id3" value={draft.smartlifeDevices} />
              </div>
              <div className="mt-5 flex flex-wrap gap-2">
                <ActionButton icon={ExternalLink} onClick={() => window.open('https://developer.tuya.com/en/docs/iot/api-request?id=Ka4a8uuo1j4t4', '_blank', 'noopener,noreferrer')}>
                  Открыть документацию Tuya
                </ActionButton>
                <ActionButton disabled={isSaving} icon={Save} onClick={() => void saveAssistant()} variant="primary">
                  Сохранить SmartLife
                </ActionButton>
              </div>
              <p className="mt-4 text-xs leading-5 text-hh-text-muted">
                Access Secret хранится только в backend settings. Эти ID устройств точно задают, какие лампы разрешено менять групповыми командами.
              </p>
            </Card>
          ) : null}

          {activeSection === 'remote' ? (
            <Card>
              <SectionHeader action={<StatusChip label={remoteStatus?.cloudflareTunnel?.running ? 'Tunnel запущен' : 'Tunnel остановлен'} tone={remoteStatus?.cloudflareTunnel?.running ? 'success' : 'warning'} />} description="Mobile server, ссылка GitHub и диагностика relay" title="Remote" />
              <div className="mt-5 grid gap-3 md:grid-cols-2">
                <SettingsPreviewTile label="Порт Mobile server" value={remoteStatus?.mobileServer?.port ? String(remoteStatus.mobileServer.port) : 'Неизвестно'} />
                <SettingsPreviewTile label="GitHub gist" value={remoteStatus?.githubMobileLink?.configured ? 'Настроен' : 'Не настроен'} />
                <SettingsPreviewTile label="VPS relay" value={remoteStatus?.vpsRelay?.serverUrl || remoteStatus?.vpsRelay?.defaultServerUrl || 'Не настроен'} />
                <SettingsPreviewTile label="URL Cloudflare" value={remoteStatus?.cloudflareTunnel?.publicUrl || 'Не опубликован'} />
              </div>
              <div className="mt-5 grid gap-3 md:grid-cols-3">
                <SecretField label="Токен GitHub" value={secretKeys.includes('github_token') ? '***' : ''} />
                <SecretField label="ID / URL gist" value={remoteLink ? maskUrl(remoteLink) : ''} />
                <SecretField label="Секрет VPS relay" value="" />
              </div>
              {remoteStatus?.cloudflareTunnel?.lastError || remoteStatus?.vpsRelay?.lastError ? (
                <div className="mt-5">
                  <ErrorState description={remoteStatus.cloudflareTunnel?.lastError || remoteStatus.vpsRelay?.lastError} title="Диагностика Remote" />
                </div>
              ) : null}
            </Card>
          ) : null}

          {activeSection === 'safety' ? (
            <Card>
              <SectionHeader description="Подтверждения, диагностика и локальный сброс" title="Безопасность" />
              <div className="mt-5 grid gap-4 md:grid-cols-[minmax(0,1fr)_minmax(280px,360px)]">
                <div className="grid gap-3">
                  <ToggleRow checked={draft.riskyConfirmations} icon={ShieldAlert} onToggle={() => updateDraft('riskyConfirmations', !draft.riskyConfirmations)} title="Подтверждать рискованные действия" description="Запуск, остановка, установка и публикация остаются с confirm-диалогами." />
                  <ToggleRow checked={draft.debugMode} icon={TerminalSquare} onToggle={() => updateDraft('debugMode', !draft.debugMode)} title="Логи / режим отладки" description="Держит bridge-диагностику видимой для разбора проблем." />
                </div>
                <div className="rounded-holyMd border border-hh-border bg-hh-panel-soft p-4">
                  <div className="flex items-start gap-3">
                    <AlertTriangle className="mt-0.5 size-5 shrink-0 text-hh-warning" aria-hidden="true" />
                    <div className="min-w-0">
                      <h3 className="text-sm font-semibold text-hh-text">Сброс локального состояния UI</h3>
                      <p className="mt-1 text-sm leading-5 text-hh-text-muted">
                        Сбрасывает только локальные draft-поля и визуальные предпочтения. Backend settings, секреты и adapters не трогает.
                      </p>
                      <ActionButton className="mt-4" icon={RotateCcw} onClick={resetUiState} variant="danger">
                        Сбросить UI
                      </ActionButton>
                    </div>
                  </div>
                </div>
              </div>
            </Card>
          ) : null}
        </div>

        <aside className="grid content-start gap-4">
          <Card>
            <SectionHeader title="Статус раздела" />
            <div className="mt-4 grid gap-3">
              <SettingsPreviewTile label="Активный раздел" value={settingsSections.find((section) => section.id === activeSection)?.title || 'Настройки'} />
              <SettingsPreviewTile label="Источник настроек" value={Object.keys(assistantSettings).length ? 'Файл backend' : 'Значения по умолчанию'} />
              <SettingsPreviewTile label="Секреты" value={secretKeys.length ? (String(secretKeys.length) + ' скрыто') : 'Секреты не обнаружены'} />
              <SettingsPreviewTile label="Устройство вывода" value={outputDevice} />
            </div>
          </Card>

          <Card>
            <SectionHeader title="Лог bridge" />
            <div className="mt-4 max-h-[520px] overflow-y-auto pr-1">
              {isLoading && logs.length === 0 ? <LoadingState label="Читаю настройки" /> : null}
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
                <EmptyState description="Здесь будут появляться чтения и сохранения через bridge." title="Лог пуст" />
              ) : null}
            </div>
          </Card>
        </aside>
      </div>
    </div>
  )
}
function SettingsNavButton({
  active,
  description,
  icon: Icon,
  onClick,
  title,
}: {
  active?: boolean
  description: string
  icon: ComponentType<{ className?: string }>
  onClick: () => void
  title: string
}) {
  return (
    <button
      className={[
        'grid gap-1 rounded-holyMd border px-3 py-3 text-left transition-colors',
        active
          ? 'border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)]'
          : 'border-hh-border bg-hh-panel-soft hover:bg-hh-panel-hover',
      ].join(' ')}
      onClick={onClick}
      type="button"
    >
      <span className="flex items-center gap-2 text-sm font-semibold text-hh-text">
        <Icon className={active ? 'size-4 text-hh-coral' : 'size-4 text-hh-sand'} />
        {title}
      </span>
      <span className="text-xs leading-5 text-hh-text-muted">{description}</span>
    </button>
  )
}

function SettingsPreviewTile({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-holyMd border border-hh-border bg-hh-panel-soft px-4 py-3">
      <div className="text-[11px] uppercase tracking-[0.14em] text-hh-text-subtle">{label}</div>
      <div className="mt-2 truncate text-sm font-semibold text-hh-text">{value}</div>
    </div>
  )
}

function SettingsField({
  icon: Icon,
  label,
  onChange,
  placeholder,
  type = 'text',
  value,
}: {
  icon: ComponentType<{ className?: string }>
  label: string
  onChange: (value: string) => void
  placeholder?: string
  type?: string
  value: string
}) {
  return (
    <label className="grid gap-2 rounded-holySm border border-hh-border bg-hh-panel-soft p-3">
      <span className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.12em] text-hh-sand">
        <Icon className="size-4" aria-hidden="true" />
        {label}
      </span>
      <input
        className="h-10 rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none placeholder:text-hh-text-subtle"
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        type={type}
        value={value}
      />
    </label>
  )
}

function SelectField({
  icon: Icon,
  label,
  onChange,
  options,
  value,
}: {
  icon: ComponentType<{ className?: string }>
  label: string
  onChange: (value: string) => void
  options: Array<string | SelectOption>
  value: string
}) {
  return (
    <label className="grid gap-2 rounded-holySm border border-hh-border bg-hh-panel-soft p-3">
      <span className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.12em] text-hh-sand">
        <Icon className="size-4" aria-hidden="true" />
        {label}
      </span>
      <select
        className="h-10 rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none"
        onChange={(event) => onChange(event.target.value)}
        value={value}
      >
        {options.map((option) => (
          <option key={typeof option === 'string' ? option : option.value} value={typeof option === 'string' ? option : option.value}>
            {typeof option === 'string' ? option : option.label}
          </option>
        ))}
      </select>
    </label>
  )
}

function RangeField({
  icon: Icon,
  label,
  max,
  min,
  onChange,
  step,
  value,
  valueLabel,
}: {
  icon: ComponentType<{ className?: string }>
  label: string
  max: number
  min: number
  onChange: (value: number) => void
  step: number
  value: number
  valueLabel: string
}) {
  return (
    <label className="grid gap-3 rounded-holySm border border-hh-border bg-hh-panel-soft p-3">
      <span className="flex items-center justify-between gap-3 text-xs font-semibold uppercase tracking-[0.12em] text-hh-sand">
        <span className="flex min-w-0 items-center gap-2">
          <Icon className="size-4 shrink-0" aria-hidden="true" />
          <span className="truncate">{label}</span>
        </span>
        <span className="shrink-0 text-hh-text">{valueLabel}</span>
      </span>
      <input
        className="accent-[var(--hh-coral)]"
        max={max}
        min={min}
        onChange={(event) => onChange(Number(event.target.value))}
        step={step}
        type="range"
        value={value}
      />
    </label>
  )
}

function SecretField({ label, value }: { label: string; value: string }) {
  return (
    <label className="grid gap-2 rounded-holySm border border-hh-border bg-hh-panel-soft p-3">
      <span className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.12em] text-hh-sand">
        <KeyRound className="size-4" aria-hidden="true" />
        {label}
      </span>
      <input
        className="h-10 rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none"
        readOnly
        type="password"
        value={value ? '********' : ''}
      />
    </label>
  )
}

function StatusLine({ label, ok, warningWhenFalse = false }: { label: string; ok: boolean; warningWhenFalse?: boolean }) {
  const tone: StatusTone = ok ? 'success' : warningWhenFalse ? 'warning' : 'danger'
  return (
    <div className="flex items-center justify-between gap-3 rounded-holySm border border-hh-border bg-hh-panel-soft px-3 py-2">
      <span className="truncate text-sm text-hh-text-muted">{label}</span>
      <StatusChip dot={false} label={ok ? 'готово' : 'нет данных'} tone={tone} />
    </div>
  )
}

function withCurrentOption(options: SelectOption[] | undefined, currentValue: string, fallbackLabel?: string): SelectOption[] {
  const normalized = [...(options ?? [])]
  if (!normalized.length) {
    return [{ label: fallbackLabel || currentValue || 'Недоступно', value: currentValue }]
  }
  if (currentValue && !normalized.some((option) => option.value === currentValue)) {
    normalized.unshift({ label: fallbackLabel || shortOptionLabel(currentValue), value: currentValue })
  }
  return normalized
}

function inferTtsProvider(voiceValue: string, fallback: string) {
  if (!voiceValue) {
    return fallback
  }
  if (voiceValue.startsWith('edge-tts:')) {
    return 'edge-tts'
  }
  if (voiceValue.startsWith('silero:')) {
    return 'silero'
  }
  if (voiceValue.startsWith('piper:')) {
    return 'piper'
  }
  return 'system'
}

function shortOptionLabel(value: string) {
  if (!value) {
    return 'Не выбрано'
  }
  const parts = value.split(/[\\/]/)
  return parts.at(-1) || value
}

function toRangeNumber(value: string, fallback: number) {
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : fallback
}

function settingsToDraft(settings: AssistantSettings): Partial<DraftSettings> {
  return {
    aiProvider: getString(settings, 'ai_provider', defaultDraft.aiProvider),
    openaiBaseUrl: getString(settings, 'openai_base_url', ''),
    openaiModel: getString(settings, 'openai_model', ''),
    ollamaBaseUrl: getString(settings, 'ollama_base_url', defaultDraft.ollamaBaseUrl),
    ollamaModel: getString(settings, 'ollama_model', ''),
    voskModelPath: getString(settings, 'vosk_model_path', ''),
    microphoneDeviceId: getString(settings, 'microphone_device_id', ''),
    ttsProvider: getString(settings, 'tts_provider', defaultDraft.ttsProvider),
    ttsVoice: getString(settings, 'tts_voice_id', ''),
    ttsRate: getString(settings, 'tts_rate', ''),
    ttsVolume: getString(settings, 'tts_volume', ''),
    soundcloudToken: getString(settings, 'soundcloud_oauth_token', '') === '***' ? '' : getString(settings, 'soundcloud_oauth_token', ''),
    smartlifeEndpoint: getString(settings, 'smartlife_endpoint', defaultDraft.smartlifeEndpoint),
    smartlifeAccessId: getString(settings, 'smartlife_access_id', ''),
    smartlifeAccessSecret: getString(settings, 'smartlife_access_secret', '') === '***' ? '' : getString(settings, 'smartlife_access_secret', ''),
    smartlifeDevices: smartlifeDevicesToText(settings.smartlife_devices),
  }
}

function smartlifeDevicesToText(value: unknown) {
  if (Array.isArray(value)) {
    return value
      .map((item) => {
        if (typeof item === 'string') {
          return item
        }
        if (item && typeof item === 'object' && 'id' in item) {
          return String(item.id)
        }
        return ''
      })
      .filter(Boolean)
      .join(', ')
  }
  return typeof value === 'string' ? value : ''
}

function getString(settings: AssistantSettings, key: string, defaultValue: string) {
  const value = settings[key]
  if (value === undefined || value === null) {
    return defaultValue
  }
  return String(value)
}

function isSecretKey(key: string) {
  const lowered = key.toLowerCase()
  return lowered.includes('token') || lowered.includes('secret') || lowered.includes('password') || lowered.includes('api_key')
}

function maskUrl(value: string) {
  if (value.length <= 16) {
    return '***'
  }
  return `${value.slice(0, 10)}...${value.slice(-6)}`
}




