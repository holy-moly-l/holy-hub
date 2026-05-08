import {
  AudioLines,
  Bot,
  Brain,
  Cable,
  Eraser,
  Clock3,
  Code2,
  MessageSquare,
  Mic,
  RefreshCw,
  Send,
  ShieldCheck,
  SlidersHorizontal,
  Volume2,
} from 'lucide-react'
import { useEffect, useMemo, useRef, useState, type ComponentType } from 'react'
import {
  ActionButton,
  Card,
  EmptyState,
  ErrorState,
  ProgressBar,
  SectionHeader,
  StatusChip,
  ToggleRow,
} from '@/components/ui'
import { bridgeAvailable, callBridge } from '@/lib/bridgeClient'

type AssistantState = 'ready' | 'listening' | 'responding' | 'error'
type StatusTone = 'success' | 'warning' | 'danger' | 'neutral' | 'accent'

type AssistantStatus = {
  ready?: boolean
  listening?: boolean
  wakeWord?: string
  ai?: {
    enabled?: boolean
    provider?: string
    model?: string
    hasApiKey?: boolean
  }
  runtime?: {
    voiceLoopAttached?: boolean
    voiceLoopRunning?: boolean
    note?: string
    lastError?: string
    lastHeard?: string
    lastReply?: string
    microphone?: string
  }
}

type AssistantRuntimeStatus = {
  listening?: boolean
  runtime?: AssistantStatus['runtime']
}

type SelectOption = {
  label: string
  value: string
  provider?: string
}

type AssistantOptions = {
  ttsProviders?: SelectOption[]
  ttsVoices?: SelectOption[]
}

type AssistantSettings = {
  ai_provider?: string
  openai_model?: string
  ollama_model?: string
  microphone_device_id?: number | string
  tts_provider?: string
  tts_voice_id?: string
  tts_rate?: number
  tts_volume?: number
  [key: string]: unknown
}

type AssistantCommandResult = {
  implemented?: boolean
  reason?: string
  reply?: string
  messages?: string[]
  normalized?: string
}

type AssistantMessage = {
  id: string
  role: 'assistant' | 'user' | 'system'
  text: string
  time: string
  tone: 'ok' | 'pending' | 'error' | 'info'
}

const scenarioCommands = [
  'Открой Telegram',
  'Запусти Discord',
  'Включи музыку',
  'Сделай свет тёплым',
  'Активируй рабочий профиль',
  'Покажи статус VPN',
]

const initialAssistantMessage: AssistantMessage = {
  id: 'assistant-intro',
  role: 'assistant',
  text: 'Я готова принимать текстовые команды. Напиши задачу внизу или выбери быстрый шаблон.',
  time: timeLabel(),
  tone: 'info',
}

const CHAT_STORAGE_KEY = 'holy-hub-friday-chat-v1'

export function FridayPage() {
  const [assistantState, setAssistantState] = useState<AssistantState>('ready')
  const [status, setStatus] = useState<AssistantStatus | null>(null)
  const [settings, setSettings] = useState<AssistantSettings | null>(null)
  const [assistantOptions, setAssistantOptions] = useState<AssistantOptions | null>(null)
  const [command, setCommand] = useState('')
  const [messages, setMessages] = useState<AssistantMessage[]>([initialAssistantMessage])
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [isSending, setIsSending] = useState(false)
  const [isSavingTts, setIsSavingTts] = useState(false)
  const [ttsDraftProvider, setTtsDraftProvider] = useState('system')
  const [ttsDraftVoice, setTtsDraftVoice] = useState('')
  const [ttsDraftDirty, setTtsDraftDirty] = useState(false)
  const messageListRef = useRef<HTMLDivElement | null>(null)
  const didBootstrapRef = useRef(false)

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(CHAT_STORAGE_KEY)
      if (!raw) {
        return
      }
      const parsed = JSON.parse(raw)
      if (!Array.isArray(parsed) || !parsed.length) {
        return
      }
      const sanitized = parsed
        .filter((item): item is AssistantMessage => Boolean(item && typeof item === 'object'))
        .map((item) => ({
          id: String(item.id || crypto.randomUUID()),
          role:
            item.role === 'assistant' || item.role === 'user' || item.role === 'system'
              ? item.role
              : 'system',
          text: String(item.text || ''),
          time: String(item.time || timeLabel()),
          tone:
            item.tone === 'ok' || item.tone === 'pending' || item.tone === 'error' || item.tone === 'info'
              ? item.tone
              : 'info',
        }))
        .filter((item) => item.text.trim())
      if (sanitized.length) {
        setMessages(sanitized)
      }
    } catch {}
  }, [])

  useEffect(() => {
    try {
      window.localStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(messages.slice(-80)))
    } catch {}
  }, [messages])

  useEffect(() => {
    const container = messageListRef.current
    if (!container) {
      return
    }
    container.scrollTop = container.scrollHeight
  }, [messages])

  useEffect(() => {
    void loadAssistant()
  }, [])

  useEffect(() => {
    const interval = window.setInterval(() => {
      if (ttsDraftDirty || isSending || isSavingTts) {
        return
      }
      void loadAssistant({ background: true })
    }, 2200)
    return () => window.clearInterval(interval)
  }, [ttsDraftDirty, isSending, isSavingTts, status])

  const provider = normalizeProvider(status?.ai?.provider ?? settings?.ai_provider)
  const ttsRate = numericSetting(settings?.tts_rate, 150)
  const ttsVolume = numericSetting(settings?.tts_volume, 0.9)
  const stateMeta = assistantStateMeta(assistantState)
  const voiceActive = Boolean(status?.runtime?.voiceLoopRunning || status?.listening)
  const showChatBootstrap = isLoading && !status && !error

  const selectedTtsProvider = ttsDraftDirty
    ? ttsDraftProvider
    : inferTtsProvider(String(settings?.tts_voice_id ?? ''), String(settings?.tts_provider ?? 'system'))
  const selectedTtsVoice = ttsDraftDirty ? ttsDraftVoice : String(settings?.tts_voice_id ?? '')

  const ttsProviderOptions = useMemo(
    () => withCurrentOption(assistantOptions?.ttsProviders, selectedTtsProvider, 'Системный'),
    [assistantOptions?.ttsProviders, selectedTtsProvider],
  )

  const filteredTtsVoiceOptions = useMemo(
    () =>
      withCurrentOption(
        (assistantOptions?.ttsVoices ?? []).filter((option) => !option.provider || option.provider === selectedTtsProvider),
        selectedTtsVoice,
        selectedTtsVoice ? shortOptionLabel(selectedTtsVoice) : 'Выберите голос',
      ),
    [assistantOptions?.ttsVoices, selectedTtsProvider, selectedTtsVoice],
  )

  const ttsStatus = selectedTtsVoice ? 'Настроен' : 'Не выбран'

  async function loadAssistant(options?: { background?: boolean }) {
    const background = Boolean(options?.background)
    if (!background) {
      setIsLoading(true)
    }
    setError('')

    const [statusResponse, runtimeResponse, settingsResponse, optionsResponse] = await Promise.all([
      callBridge<AssistantStatus>('assistant.getStatus'),
      callBridge<AssistantRuntimeStatus>('assistant.getRuntimeStatus'),
      callBridge<AssistantSettings>('assistant.getSettings'),
      callBridge<AssistantOptions>('assistant.getOptions'),
    ])

    if (statusResponse.ok && statusResponse.data) {
      const statusData = mergeAssistantStatus(statusResponse.data, runtimeResponse.ok ? runtimeResponse.data : null)
      setStatus(statusData)
      setAssistantState(statusData?.listening ? 'listening' : 'ready')
      if (!didBootstrapRef.current) {
        didBootstrapRef.current = true
        setMessages((items) => [
          ...items,
          {
            id: 'assistant-runtime-note',
            role: 'system',
            text: statusData?.listening
              ? 'Пятница уже слушает. Можно говорить или отправлять короткие команды как в чате.'
              : 'Bridge подключён. Чат готов к работе.',
            time: timeLabel(),
            tone: 'info',
          },
        ])
      }
    } else if (!background) {
      setAssistantState('error')
      setError(statusResponse.error?.message ?? 'Не удалось получить статус ассистента.')
    }

    if (settingsResponse.ok && settingsResponse.data) {
      setSettings(settingsResponse.data)
      if (!ttsDraftDirty) {
        setTtsDraftProvider(
          inferTtsProvider(
            String(settingsResponse.data.tts_voice_id ?? ''),
            String(settingsResponse.data.tts_provider ?? 'system'),
          ),
        )
        setTtsDraftVoice(String(settingsResponse.data.tts_voice_id ?? ''))
      }
    } else if (!background && statusResponse.ok) {
      setError(settingsResponse.error?.message ?? 'Не удалось получить настройки ассистента.')
    }

    if (optionsResponse.ok && optionsResponse.data) {
      setAssistantOptions(optionsResponse.data)
    }

    if (!background) {
      setIsLoading(false)
    } else if (isLoading) {
      setIsLoading(false)
    }
  }

  async function sendCommand(text = command) {
    const trimmed = text.trim()
    if (!trimmed) {
      setNotice('Введите команду или выберите быстрый шаблон выше.')
      return
    }

    setAssistantState('responding')
    setIsSending(true)
    setNotice('')
    setError('')
    setCommand('')

    const userMessage: AssistantMessage = {
      id: crypto.randomUUID(),
      role: 'user',
      text: trimmed,
      time: timeLabel(),
      tone: 'ok',
    }
    const pendingReplyId = crypto.randomUUID()
    const pendingMessage: AssistantMessage = {
      id: pendingReplyId,
      role: 'assistant',
      text: 'Пятница печатает…',
      time: timeLabel(),
      tone: 'pending',
    }

    setMessages((items) => [...items, userMessage, pendingMessage])

    const response = await callBridge<AssistantCommandResult>('assistant.sendTextCommand', { text: trimmed })
    const assistantReply =
      response.ok && response.data
        ? response.data.reply || response.data.messages?.filter(Boolean).at(-1) || ''
        : ''

    const fallbackReply = response.ok
      ? response.data?.implemented === false
        ? `Командный адаптер ещё не подключён: ${response.data.reason ?? 'sendAssistantTextCommand пока недоступен.'}`
        : 'Команда передана в bridge.'
      : response.error?.message ?? 'Bridge вернул ошибку.'

    const nextText = assistantReply || fallbackReply
    const nextTone: AssistantMessage['tone'] = response.ok
      ? response.data?.implemented === false
        ? 'pending'
        : 'ok'
      : 'error'

    setMessages((items) =>
      items.map((item) =>
        item.id === pendingReplyId
          ? {
              ...item,
              text: nextText,
              tone: nextTone,
              time: timeLabel(),
            }
          : item,
      ),
    )

    if (!response.ok) {
      setError(nextText)
    }
    setAssistantState(response.ok ? (voiceActive ? 'listening' : 'ready') : 'error')
    setIsSending(false)
  }

  async function saveSettingsPreview() {
    setNotice('')
    setError('')
    const response = await callBridge<{ implemented?: boolean; reason?: string }>('assistant.updateSettings', {
      tts_rate: ttsRate,
      tts_volume: ttsVolume,
    })

    if (response.ok && response.data?.implemented === false) {
      setNotice(`Адаптер настроек ещё не подключён: ${response.data.reason ?? 'updateAssistantSettings пока недоступен.'}`)
      return
    }

    if (!response.ok) {
      setError(response.error?.message ?? 'Не удалось обновить настройки.')
      return
    }

    setNotice('Настройки отправлены в bridge.')
  }

  function updateQuickTtsProvider(value: string) {
    const matchingVoice = (assistantOptions?.ttsVoices ?? []).find((option) => option.provider === value)?.value ?? ''
    const keepCurrentVoice =
      Boolean(ttsDraftVoice) &&
      (assistantOptions?.ttsVoices ?? []).some((option) => option.value === ttsDraftVoice && option.provider === value)

    setTtsDraftProvider(value)
    setTtsDraftVoice(keepCurrentVoice ? ttsDraftVoice : matchingVoice)
    setTtsDraftDirty(true)
  }

  function resetQuickTtsDraft() {
    const providerValue = inferTtsProvider(String(settings?.tts_voice_id ?? ''), String(settings?.tts_provider ?? 'system'))
    setTtsDraftProvider(providerValue)
    setTtsDraftVoice(String(settings?.tts_voice_id ?? ''))
    setTtsDraftDirty(false)
    setNotice('Черновик TTS возвращён к сохранённому значению.')
  }

  async function saveQuickTts() {
    const providerToSave = ttsDraftProvider || 'system'
    const voiceToSave = ttsDraftVoice
    setIsSavingTts(true)
    setNotice('')
    setError('')

    const response = await callBridge('assistant.updateSettings', {
      tts_provider: providerToSave,
      tts_voice_id: voiceToSave,
    })

    if (!response.ok) {
      setError(response.error?.message ?? 'Не удалось сохранить выбор TTS.')
      setIsSavingTts(false)
      return
    }

    setSettings((current) => ({
      ...(current ?? {}),
      tts_provider: providerToSave,
      tts_voice_id: voiceToSave,
    }))
    setTtsDraftDirty(false)
    await loadAssistant({ background: true })
    setNotice('TTS обновлён.')
    setIsSavingTts(false)
  }

  async function toggleListening() {
    setNotice('')
    setError('')
    const response = await callBridge<AssistantStatus>('assistant.toggleListening')
    if (!response.ok || !response.data) {
      setError(response.error?.message ?? 'Не удалось переключить микрофон Пятницы.')
      return
    }
    setStatus(response.data)
    setAssistantState(response.data.listening ? 'listening' : 'ready')
    setNotice(response.data.listening ? 'Голосовой режим включён.' : 'Голосовой режим выключен.')
  }

  function clearChat() {
    const cleared: AssistantMessage[] = [
      {
        id: crypto.randomUUID(),
        role: 'assistant',
        text: 'Чат очищен. Можем начать заново.',
        time: timeLabel(),
        tone: 'info',
      },
    ]
    setMessages(cleared)
    setNotice('История чата очищена.')
  }

  return (
    <div className="grid h-full min-h-0 min-w-0 grid-cols-[minmax(0,1fr)_312px] items-start gap-3 overflow-x-hidden overflow-y-hidden xl:grid-cols-[minmax(0,1fr)_328px] xl:gap-4">
      <div className="grid min-h-0 min-w-0 auto-rows-max content-start gap-3 overflow-hidden xl:gap-4">
        <div className="grid gap-4">
          <Card className="py-4">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-3">
                  <h2 className="text-2xl font-semibold tracking-[0.04em] text-hh-text">Пятница</h2>
                  <StatusChip label={stateMeta.label} tone={stateMeta.tone} />
                  <StatusChip label={provider} tone="neutral" />
                  <StatusChip label={voiceActive ? 'Микрофон включён' : 'Микрофон выключен'} tone={voiceActive ? 'accent' : 'neutral'} />
                </div>
                <p className="mt-2 text-sm text-hh-text-muted">
                  Чат и голосовой режим ассистента.
                </p>
              </div>
              <div className="flex min-w-0 flex-wrap items-center gap-3">
                <div className="min-w-0 rounded-holySm border border-hh-border bg-hh-panel-soft px-3 py-2 text-right">
                  <div className="text-[11px] uppercase tracking-[0.12em] text-hh-sand">AI provider</div>
                  <div className="mt-1 text-base font-semibold text-hh-text">{provider}</div>
                  <div className="truncate text-xs text-hh-text-muted">
                    {status?.ai?.model || settings?.openai_model || settings?.ollama_model || 'Модель не определена'}
                  </div>
                </div>
                <ActionButton icon={voiceActive ? AudioLines : Mic} onClick={() => void toggleListening()} variant={voiceActive ? 'primary' : 'secondary'}>
                  {voiceActive ? 'Выключить микрофон' : 'Включить микрофон'}
                </ActionButton>
              </div>
            </div>
          </Card>

          {error ? <ErrorState description={error} onRetry={() => void loadAssistant()} retryLabel="Повторить проверку" title="Ошибка ассистента" /> : null}
          {notice ? (
            <Card className="py-3" tone="soft">
              <div className="flex items-start gap-3 text-sm text-hh-text-muted">
                <ShieldCheck className="mt-0.5 size-4 shrink-0 text-hh-warning" aria-hidden="true" />
                <span>{notice}</span>
              </div>
            </Card>
          ) : null}
        </div>

        <Card className="flex h-[470px] min-h-0 flex-col overflow-hidden xl:h-[500px]">
          <SectionHeader
            action={
              <div className="flex items-center gap-2">
                <StatusChip dot={false} label={showChatBootstrap ? 'Подключаю' : 'Чат готов'} tone={showChatBootstrap ? 'warning' : 'success'} />
                <ActionButton icon={voiceActive ? AudioLines : Mic} onClick={() => void toggleListening()} variant={voiceActive ? 'primary' : 'secondary'}>
                  {voiceActive ? 'Микрофон вкл' : 'Микрофон выкл'}
                </ActionButton>
                <ActionButton icon={Eraser} onClick={clearChat}>
                  Очистить
                </ActionButton>
                <ActionButton icon={RefreshCw} onClick={() => void loadAssistant()}>
                  Обновить
                </ActionButton>
              </div>
            }
            title="Чат с Пятницей"
          />

          <div className="mt-4 flex min-h-0 flex-1 flex-col overflow-hidden rounded-holyMd border border-hh-border bg-hh-bg-elevated" ref={messageListRef}>
            <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-4 py-4">
              {showChatBootstrap ? (
                <EmptyState
                  className="my-auto"
                  description="Читаю статусы ассистента и поднимаю чат."
                  icon={MessageSquare}
                  title="Подключаю Пятницу"
                />
              ) : messages.length ? (
                messages.map((message) => <ChatMessageBubble key={message.id} message={message} />)
              ) : (
                <EmptyState
                  className="my-auto"
                  description="Напиши первую команду или выбери быстрый шаблон выше."
                  icon={MessageSquare}
                  title="Чат пока пуст"
                />
              )}
            </div>

            <div className="border-t border-hh-border bg-hh-panel/55 px-4 py-4">
              <div className="grid gap-3">
                {assistantState === 'responding' ? (
                  <div className="flex items-center gap-2 text-xs text-hh-coral">
                    <AudioLines className="size-4" aria-hidden="true" />
                    <span>Пятница печатает…</span>
                  </div>
                ) : null}
                <textarea
                  className="min-h-20 resize-none rounded-holySm border border-hh-border bg-hh-panel-soft px-4 py-3 text-sm leading-6 text-hh-text outline-none transition-colors placeholder:text-hh-text-subtle focus:border-[var(--hh-coral-border)]"
                  onChange={(event) => setCommand(event.target.value)}
                  onKeyDown={(event) => {
                    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
                      void sendCommand()
                    }
                  }}
                  placeholder="Напиши команду для Пятницы. Например: сделай свет тёплым и включи музыку."
                  value={command}
                />
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-2 text-xs text-hh-text-subtle">
                    <Clock3 className="size-4" aria-hidden="true" />
                    <span>Ctrl+Enter отправляет сообщение</span>
                  </div>
                  <ActionButton disabled={isSending} icon={Send} onClick={() => void sendCommand()} variant="primary">
                    Отправить
                  </ActionButton>
                </div>
                <div className="border-t border-hh-border pt-3">
                  <div className="mb-2 text-[11px] uppercase tracking-[0.12em] text-hh-text-subtle">Сценарии</div>
                  <div className="flex flex-wrap gap-2">
                    {scenarioCommands.map((item) => (
                      <button
                        className="max-w-full truncate rounded-holySm border border-hh-border bg-hh-panel-soft px-3 py-2 text-xs text-hh-text-muted transition-colors hover:border-hh-border-strong hover:text-hh-text"
                        key={item}
                        onClick={() => setCommand(item)}
                        type="button"
                      >
                        {item}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </Card>

      </div>

      <aside className="grid min-h-0 min-w-0 content-start gap-3 overflow-y-auto pr-1 xl:gap-4">
        <Card className="min-w-0">
          <SectionHeader title="Статус" />
          <div className="mt-5 space-y-2">
            <StatusRow icon={Bot} label="Runtime" tone={stateMeta.tone} value={stateMeta.label} />
            <StatusRow icon={Brain} label="AI" tone={status?.ai?.enabled ? 'success' : 'warning'} value={provider} />
            <StatusRow icon={Mic} label="Кодовое слово" tone="neutral" value={status?.wakeWord || 'пятница'} />
            <StatusRow icon={Volume2} label="TTS" tone={selectedTtsVoice ? 'success' : 'warning'} value={ttsStatus} />
            <StatusRow icon={AudioLines} label="Микрофон" tone={voiceActive ? 'accent' : 'neutral'} value={status?.runtime?.microphone || 'Системный по умолчанию'} />
          </div>
        </Card>

        <Card className="min-w-0">
          <SectionHeader title="Быстрые настройки" />
          <div className="mt-5 space-y-3">
            <div className="rounded-holySm border border-hh-border bg-hh-panel-soft p-3">
              <div className="mb-3 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.12em] text-hh-sand">
                  <Volume2 className="size-4" aria-hidden="true" />
                  <span>Быстрый выбор TTS</span>
                </div>
                <StatusChip dot={false} label={isSavingTts ? 'Сохраняю' : ttsDraftDirty ? 'Есть изменения' : 'Готово'} tone={isSavingTts ? 'warning' : ttsDraftDirty ? 'accent' : 'neutral'} />
              </div>
              <div className="grid gap-2">
                <select
                  className="h-10 rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none"
                  onChange={(event) => updateQuickTtsProvider(event.target.value)}
                  value={selectedTtsProvider}
                >
                  {ttsProviderOptions.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
                <select
                  className="h-10 rounded-holySm border border-hh-border bg-hh-bg-elevated px-3 text-sm text-hh-text outline-none"
                  onChange={(event) => {
                    setTtsDraftVoice(event.target.value)
                    setTtsDraftDirty(true)
                  }}
                  value={selectedTtsVoice}
                >
                  {filteredTtsVoiceOptions.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
                <div className="grid gap-2">
                  <ActionButton className="w-full" disabled={isSavingTts || !ttsDraftDirty} icon={Volume2} onClick={() => void saveQuickTts()} variant="secondary">
                    Применить
                  </ActionButton>
                  <ActionButton className="w-full" disabled={isSavingTts || !ttsDraftDirty} icon={RefreshCw} onClick={resetQuickTtsDraft}>
                    Сбросить
                  </ActionButton>
                </div>
              </div>
            </div>
            <InfoRow icon={Mic} label="Кодовое слово" value={status?.wakeWord || 'пятница'} />
            <InfoRow icon={Brain} label="Provider" value={provider} />
            <InfoRow icon={Volume2} label="TTS voice" value={shortVoiceName(selectedTtsVoice)} />
            <ProgressBar label="Скорость речи" value={rateToPercent(ttsRate)} />
            <ProgressBar label="Громкость TTS" value={Math.round(ttsVolume * 100)} />
            <ActionButton className="w-full" icon={SlidersHorizontal} onClick={() => void saveSettingsPreview()}>
              Сохранить preview
            </ActionButton>
          </div>
        </Card>

        <Card className="min-w-0">
          <SectionHeader title="Безопасность" />
          <div className="mt-4 space-y-3">
            <ToggleRow checked description="Renderer вызывает только allowlisted bridge methods." icon={ShieldCheck} title="Bridge allowlist" />
            <ToggleRow description="Произвольный PowerShell наружу не открыт." icon={Code2} title="Shell locked" />
            <ToggleRow checked={bridgeAvailable()} description="В web preview ожидается offline." icon={Cable} title="Electron preload" />
          </div>
        </Card>

      </aside>
    </div>
  )
}

function ChatMessageBubble({ message }: { message: AssistantMessage }) {
  const isUser = message.role === 'user'
  const isSystem = message.role === 'system'
  const bubbleClassName = isUser
    ? 'ml-auto border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)] text-hh-text'
    : message.tone === 'error'
      ? 'border-hh-danger/35 bg-hh-danger/10 text-hh-text'
      : message.tone === 'pending'
        ? 'border-hh-warning/25 bg-hh-warning/10 text-hh-text'
        : 'border-hh-border bg-hh-panel-soft text-hh-text'

  const iconClassName = isUser ? 'text-hh-coral' : isSystem ? 'text-hh-sand' : 'text-hh-text-muted'

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div className={`max-w-[85%] rounded-holyMd border px-4 py-3 shadow-[0_10px_30px_rgba(0,0,0,0.14)] ${bubbleClassName}`}>
        <div className="mb-2 flex items-center gap-2 text-xs">
          {isUser ? <Mic className={`size-4 ${iconClassName}`} aria-hidden="true" /> : <Bot className={`size-4 ${iconClassName}`} aria-hidden="true" />}
          <span className="font-medium text-hh-text">{isUser ? 'Ты' : isSystem ? 'Система' : 'Пятница'}</span>
          <span className="text-hh-text-subtle">{message.time}</span>
        </div>
        <p className="whitespace-pre-wrap break-words text-sm leading-6">{message.text}</p>
      </div>
    </div>
  )
}

function StatusRow({
  label,
  value,
  icon: Icon,
  tone,
}: {
  label: string
  value: string
  icon: ComponentType<{ className?: string }>
  tone: StatusTone
}) {
  return (
    <div className="flex min-w-0 items-center justify-between gap-2 rounded-holySm border border-hh-border bg-hh-panel-soft px-3 py-2">
      <div className="flex min-w-0 items-center gap-2">
        <Icon className="size-4 shrink-0 text-hh-sand" aria-hidden="true" />
        <span className="truncate text-xs text-hh-text-muted xl:text-sm">{label}</span>
      </div>
      <StatusChip className="max-w-32 xl:max-w-40" dot={false} label={value} tone={tone} />
    </div>
  )
}

function InfoRow({
  label,
  value,
  icon: Icon,
}: {
  label: string
  value: string
  icon: ComponentType<{ className?: string }>
}) {
  return (
    <div className="rounded-holySm border border-hh-border bg-hh-panel-soft px-3 py-2.5">
      <div className="flex items-start gap-2">
        <Icon className="mt-0.5 size-4 shrink-0 text-hh-sand" aria-hidden="true" />
        <div className="min-w-0">
          <div className="text-[11px] uppercase tracking-[0.08em] text-hh-text-subtle">{label}</div>
          <div className="mt-1 break-words text-sm font-semibold leading-5 text-hh-text">{value || 'Не задано'}</div>
        </div>
      </div>
    </div>
  )
}

function mergeAssistantStatus(base: AssistantStatus | null, runtime: AssistantRuntimeStatus | null): AssistantStatus | null {
  if (!base && !runtime) {
    return null
  }
  return {
    ...(base ?? {}),
    listening: runtime?.listening ?? base?.listening,
    runtime: {
      ...(base?.runtime ?? {}),
      ...(runtime?.runtime ?? {}),
    },
  }
}

function assistantStateMeta(state: AssistantState): { label: string; tone: StatusTone } {
  if (state === 'listening') {
    return { label: 'Слушает', tone: 'accent' }
  }
  if (state === 'responding') {
    return { label: 'Отвечает', tone: 'warning' }
  }
  if (state === 'error') {
    return { label: 'Ошибка', tone: 'danger' }
  }
  return { label: 'Готова', tone: 'success' }
}

function normalizeProvider(provider: unknown) {
  const value = String(provider || '').trim().toLowerCase()
  if (value === 'openai') {
    return 'OpenAI'
  }
  if (value === 'ollama') {
    return 'Ollama'
  }
  return value || 'Provider unknown'
}

function numericSetting(value: unknown, defaultValue: number) {
  return typeof value === 'number' && Number.isFinite(value) ? value : defaultValue
}

function rateToPercent(rate: number) {
  return Math.max(0, Math.min(100, Math.round(((rate - 120) / 70) * 100)))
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

function shortVoiceName(value: unknown) {
  const voice = String(value || '').trim()
  if (!voice) {
    return 'Не выбран'
  }
  const parts = voice.split('\\')
  return parts.at(-1)?.replace('TTS_MS_', '') || 'Настроен'
}

function timeLabel() {
  return new Intl.DateTimeFormat('ru-RU', { hour: '2-digit', minute: '2-digit' }).format(new Date())
}
