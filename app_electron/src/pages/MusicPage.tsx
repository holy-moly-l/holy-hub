import {
  Download,
  FastForward,
  Heart,
  ListMusic,
  Music2,
  Pause,
  Play,
  RefreshCw,
  Rewind,
  Search,
  Shuffle,
  Speaker,
  Volume2,
  Waves,
} from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import {
  ActionButton,
  Card,
  EmptyState,
  ErrorState,
  IconButton,
  LoadingState,
  MetricRow,
  ProgressBar,
  SectionHeader,
  StatusChip,
} from '@/components/ui'
import { callBridge } from '@/lib/bridgeClient'

type StatusTone = 'success' | 'warning' | 'danger' | 'neutral' | 'accent'

type MusicStatus = {
  ready?: boolean
  playerAttached?: boolean
  state?: string
  currentTrack?: MusicTrack | null
  positionMs?: number
  durationMs?: number
  volume?: number | null
  outputDevice?: string
  library?: {
    ok?: boolean
    data?: {
      roots?: string[]
      audioFileCount?: number
      truncated?: boolean
    }
  }
  note?: string
}

type MusicTrack = {
  id?: string
  index?: number
  title?: string
  path?: string
  duration_ms?: number
  durationMs?: number
  artist?: string
  favorite?: boolean
}

type OnlineMusicResult = {
  id?: string
  title?: string
  creator?: string
  source?: string
  duration?: string
  url?: string
  file_name?: string
  download_url?: string
  details_url?: string
  identifier?: string
  license_url?: string
  media_type?: string
}

type OnlineSource = 'youtube' | 'archive_audio' | 'spotiflyer' | 'soundbound' | 'soundcloud'
type DownloadProvider = 'direct' | 'spotiflyer' | 'soundbound'

const previewVisualizer = [18, 32, 24, 44, 30, 52, 22, 38, 58, 34, 20, 46, 28, 54, 36, 24, 42, 60, 30, 48, 26, 40]

export function MusicPage() {
  const [status, setStatus] = useState<MusicStatus | null>(null)
  const [library, setLibrary] = useState<MusicTrack[]>([])
  const [selectedTrackId, setSelectedTrackId] = useState('')
  const [filter, setFilter] = useState('')
  const [onlineQuery, setOnlineQuery] = useState('')
  const [onlineSource, setOnlineSource] = useState<OnlineSource>('archive_audio')
  const [downloadProvider, setDownloadProvider] = useState<DownloadProvider>('direct')
  const [onlineResults, setOnlineResults] = useState<OnlineMusicResult[]>([])
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [isSearching, setIsSearching] = useState(false)
  const [localVolume, setLocalVolume] = useState(72)
  const [localPosition, setLocalPosition] = useState(0)

  const loadMusic = async () => {
    setIsLoading(true)
    setError('')
    setNotice('')

    const [statusResponse, libraryResponse] = await Promise.all([
      callBridge<MusicStatus>('music.getStatus'),
      callBridge<MusicTrack[] | { implemented?: boolean; reason?: string }>('music.getLibrary'),
    ])

    if (statusResponse.ok && statusResponse.data) {
      setStatus(statusResponse.data)
      setLocalVolume(normalizeVolume(statusResponse.data.volume))
      setLocalPosition(msToPercent(statusResponse.data.positionMs, statusResponse.data.durationMs))
    } else {
      setError(statusResponse.error?.message ?? 'Не удалось получить статус музыки.')
    }

    if (libraryResponse.ok && Array.isArray(libraryResponse.data)) {
      setLibrary(libraryResponse.data)
      setSelectedTrackId(trackKey(libraryResponse.data[0]))
    } else {
      const reason =
        libraryResponse.ok && libraryResponse.data && 'reason' in libraryResponse.data
          ? libraryResponse.data.reason
          : 'music.getLibrary пока недоступен.'
      setLibrary([])
      setSelectedTrackId('')
      setNotice(`Библиотека недоступна: ${reason}`)
    }

    setIsLoading(false)
  }

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadMusic()
    }, 0)

    return () => window.clearTimeout(timer)
  }, [])

  const selectedTrack = useMemo(
    () => library.find((track) => trackKey(track) === selectedTrackId) ?? library[0] ?? null,
    [library, selectedTrackId],
  )

  const filteredLibrary = useMemo(() => {
    const query = filter.trim().toLowerCase()
    if (!query) {
      return library
    }
    return library.filter((track) => `${track.title ?? ''} ${track.path ?? ''}`.toLowerCase().includes(query))
  }, [filter, library])

  const playerState = normalizePlayerState(status?.state)
  const durationMs = trackDuration(selectedTrack, status?.durationMs)
  const positionMs = Math.round((durationMs * localPosition) / 100)
  const outputDevice = status?.outputDevice || 'Default output'
  const volume = normalizeVolume(status?.volume ?? localVolume)

  const runMusicAction = async (method: string, payload: Record<string, unknown> = {}) => {
    setError('')
    setNotice('')
    const response = await callBridge<{ implemented?: boolean; reason?: string }>(method, payload)
    if (response.ok && response.data?.implemented === false) {
      setNotice(`Адаптер ещё не подключён: ${response.data.reason ?? `${method} пока недоступен.`}`)
      return
    }
    if (!response.ok) {
      setError(response.error?.message ?? `${method} failed`)
      return
    }
    setNotice(`${method} отправлен в bridge.`)
  }

  const playSelected = async (track = selectedTrack) => {
    if (!track) {
      setNotice('Выберите трек из библиотеки.')
      return
    }
    await runMusicAction('music.playTrack', {
      id: track.id,
      index: track.index,
      path: track.path,
    })
  }

  const searchOnline = async () => {
    const query = onlineQuery.trim()
    if (!query) {
      setNotice('Введите запрос для онлайн-поиска.')
      return
    }
    setIsSearching(true)
    setError('')
    setNotice('')

    const response = await callBridge<OnlineMusicResult[] | { implemented?: boolean; reason?: string }>('music.searchOnline', {
      query,
      source: onlineSource,
    })

    if (response.ok && Array.isArray(response.data)) {
      setOnlineResults(response.data)
    } else {
      const reason =
        response.ok && response.data && 'reason' in response.data
          ? response.data.reason
          : 'searchOnlineMusic пока недоступен.'
      setOnlineResults([])
      setNotice(`Онлайн-поиск недоступен: ${reason}`)
    }

    setIsSearching(false)
  }

  const downloadResult = async (result: OnlineMusicResult) => {
    const title = result.title || result.file_name || 'выбранный трек'
    const providerLabel =
      downloadProvider === 'spotiflyer' ? 'SpotiFlyer' : downloadProvider === 'soundbound' ? 'Soundbound' : 'Holy Hub'
    if (!window.confirm(`Скачать "${title}" через ${providerLabel} в локальную папку музыки Holy Hub?`)) {
      return
    }
    await runMusicAction('music.downloadOnline', {
      result,
      source: onlineSource,
      provider: downloadProvider,
    })
  }

  return (
    <div className="grid grid-cols-[minmax(0,1fr)_330px] gap-4">
      <div className="grid min-w-0 gap-4">
        <Card tone="accent">
          <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-5">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-3xl font-semibold tracking-[0.04em] text-hh-text">Музыка</h2>
                <StatusChip label={playerState.label} tone={playerState.tone} />
                <StatusChip label={status?.playerAttached ? 'runtime attached' : 'adapter pending'} tone={status?.playerAttached ? 'success' : 'warning'} />
              </div>
              <p className="mt-3 max-w-2xl text-sm leading-6 text-hh-text-muted">
                Electron UI показывает плеер, библиотеку, онлайн-поиск и визуализацию. Воспроизведение, загрузка и поиск
                вызываются только через bridge/API, без прямого доступа renderer к music backend.
              </p>
            </div>
            <div className="grid min-w-44 gap-2 rounded-holyMd border border-[var(--hh-coral-border)] bg-hh-bg/50 p-4">
              <span className="text-xs uppercase tracking-[0.14em] text-hh-sand">Library</span>
              <span className="text-lg font-semibold text-hh-text">{status?.library?.data?.audioFileCount ?? library.length}</span>
              <span className="text-xs leading-5 text-hh-text-muted">local tracks detected</span>
            </div>
          </div>
        </Card>

        {error ? <ErrorState description={error} retryLabel="Повторить" title="Ошибка музыки" onRetry={() => void loadMusic()} /> : null}
        {notice ? (
          <Card tone="soft">
            <p className="text-sm leading-6 text-hh-text-muted">{notice}</p>
          </Card>
        ) : null}

        <section className="grid grid-cols-[minmax(0,1fr)_300px] gap-4">
          <Card>
            <SectionHeader action={<StatusChip label={outputDevice} tone="neutral" />} description="Current track" title="Сейчас играет" />
            <div className="mt-5 grid grid-cols-[132px_minmax(0,1fr)] gap-5">
              <div className="aspect-square rounded-holyMd border border-hh-border bg-hh-bg-elevated p-3">
                <div className="flex h-full items-center justify-center rounded-holySm border border-hh-border bg-hh-panel-soft">
                  <Music2 className="size-12 text-hh-coral" aria-hidden="true" />
                </div>
              </div>
              <div className="min-w-0">
                <p className="truncate text-2xl font-semibold text-hh-text">{selectedTrack?.title || 'Трек не выбран'}</p>
                <p className="mt-1 truncate text-sm text-hh-text-muted">{selectedTrack?.path || 'Локальная библиотека ожидает adapter'}</p>
                <div className="mt-5">
                  <ProgressBar label={`${formatTime(positionMs)} / ${formatTime(durationMs)}`} value={localPosition} />
                  <input
                    aria-label="Seek"
                    className="mt-3 w-full accent-[var(--hh-coral)]"
                    max={100}
                    min={0}
                    onChange={(event) => {
                      const value = Number(event.target.value)
                      setLocalPosition(value)
                      void runMusicAction('music.seek', { position: value })
                    }}
                    type="range"
                    value={localPosition}
                  />
                </div>
              </div>
            </div>

            <div className="mt-6 flex flex-wrap items-center gap-2">
              <IconButton icon={Rewind} label="Предыдущий трек" onClick={() => void runMusicAction('music.previousTrack')} />
              <ActionButton icon={playerState.isPlaying ? Pause : Play} onClick={() => void runMusicAction('music.pauseResume')} variant="primary">
                {playerState.isPlaying ? 'Пауза' : 'Play'}
              </ActionButton>
              <IconButton icon={FastForward} label="Следующий трек" onClick={() => void runMusicAction('music.nextTrack')} />
              <IconButton icon={Heart} label="Избранное" />
              <ActionButton icon={Speaker} onClick={() => void runMusicAction('music.setOutputDevice', { device: outputDevice })}>
                Выход
              </ActionButton>
            </div>
          </Card>

          <Card>
            <SectionHeader description="level visualization" title="Visualizer" />
            <div className="mt-5 flex h-32 items-end gap-1 rounded-holyMd border border-hh-border bg-hh-bg-elevated p-4">
              {previewVisualizer.map((height, index) => (
                <span
                  className="flex-1 rounded-t-[2px] bg-hh-coral"
                  key={index}
                  style={{ height: `${height}%`, opacity: 0.42 + (index % 5) * 0.1 }}
                />
              ))}
            </div>
            <div className="mt-5 space-y-4">
              <div className="flex items-center justify-between gap-3 text-sm">
                <span className="flex items-center gap-2 text-hh-text-muted">
                  <Volume2 className="size-4 text-hh-sand" aria-hidden="true" />
                  Volume
                </span>
                <span className="font-semibold text-hh-text">{volume}%</span>
              </div>
              <input
                aria-label="Volume"
                className="w-full accent-[var(--hh-coral)]"
                max={100}
                min={0}
                onChange={(event) => {
                  const value = Number(event.target.value)
                  setLocalVolume(value)
                  void runMusicAction('music.setVolume', { value })
                }}
                type="range"
                value={volume}
              />
            </div>
          </Card>
        </section>

        <section className="grid grid-cols-1 gap-4">
          <Card>
            <SectionHeader
              action={<StatusChip label={`${filteredLibrary.length} shown`} tone="neutral" />}
              description="scroll list for long local libraries"
              title="Library"
            />
            <div className="mt-5 grid grid-cols-[minmax(0,1fr)_auto] gap-2">
              <div className="flex h-10 min-w-0 items-center gap-2 rounded-holySm border border-hh-border bg-hh-bg-elevated px-3">
                <Search className="size-4 text-hh-sand" aria-hidden="true" />
                <input
                  className="min-w-0 flex-1 bg-transparent text-sm text-hh-text outline-none placeholder:text-hh-text-subtle"
                  onChange={(event) => setFilter(event.target.value)}
                  placeholder="Фильтр по трекам..."
                  value={filter}
                />
              </div>
              <ActionButton icon={RefreshCw} onClick={() => void loadMusic()}>
                Обновить
              </ActionButton>
            </div>
            <div className="mt-4 max-h-[420px] overflow-y-auto pr-1">
              {isLoading ? (
                <LoadingState label="Читаю библиотеку" />
              ) : filteredLibrary.length > 0 ? (
                <div className="grid gap-2">
                  {filteredLibrary.slice(0, 120).map((track) => {
                    const key = trackKey(track)
                    const selected = key === selectedTrackId
                    return (
                      <button
                        className={`grid grid-cols-[minmax(0,1fr)_auto] gap-3 rounded-holySm border px-3 py-3 text-left transition-colors ${
                          selected
                            ? 'border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)]'
                            : 'border-hh-border bg-hh-panel-soft hover:bg-hh-panel-hover'
                        }`}
                        key={key}
                        onDoubleClick={() => void playSelected(track)}
                        onClick={() => setSelectedTrackId(key)}
                        type="button"
                      >
                        <span className="min-w-0">
                          <span className="block truncate text-sm font-semibold text-hh-text">{track.title || 'Без названия'}</span>
                          <span className="mt-1 block truncate text-xs text-hh-text-muted">{track.path || 'path unavailable'}</span>
                        </span>
                        <span className="flex items-center gap-2">
                          {track.favorite ? <Heart className="size-4 text-hh-coral" aria-hidden="true" /> : null}
                          <span className="text-xs text-hh-text-subtle">{formatTime(trackDuration(track))}</span>
                        </span>
                      </button>
                    )
                  })}
                </div>
              ) : (
                <EmptyState description="music.getLibrary пока не вернул локальные треки." title="Библиотека пуста" />
              )}
            </div>
          </Card>

          <Card>
            <SectionHeader description="YouTube / Internet Archive" title="Online search" />
            <div className="mt-5 grid gap-3">
              <div className="flex h-10 items-center gap-2 rounded-holySm border border-hh-border bg-hh-bg-elevated px-3">
                <Search className="size-4 text-hh-sand" aria-hidden="true" />
                <input
                  className="min-w-0 flex-1 bg-transparent text-sm text-hh-text outline-none placeholder:text-hh-text-subtle"
                  onChange={(event) => setOnlineQuery(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') {
                      void searchOnline()
                    }
                  }}
                  placeholder="Найти музыку онлайн..."
                  value={onlineQuery}
                />
              </div>
              <div className="grid grid-cols-[1fr_1fr_1fr_1fr_1fr_auto] gap-2">
                <button
                  className={`rounded-holySm border px-3 py-2 text-sm ${
                    onlineSource === 'archive_audio'
                      ? 'border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)] text-hh-coral-hover'
                      : 'border-hh-border bg-hh-panel-soft text-hh-text-muted'
                  }`}
                  onClick={() => setOnlineSource('archive_audio')}
                  type="button"
                >
                  Archive
                </button>
                <button
                  className={`rounded-holySm border px-3 py-2 text-sm ${
                    onlineSource === 'youtube'
                      ? 'border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)] text-hh-coral-hover'
                      : 'border-hh-border bg-hh-panel-soft text-hh-text-muted'
                  }`}
                  onClick={() => setOnlineSource('youtube')}
                  type="button"
                >
                  YouTube
                </button>
                <button
                  className={`rounded-holySm border px-3 py-2 text-sm ${
                    onlineSource === 'spotiflyer'
                      ? 'border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)] text-hh-coral-hover'
                      : 'border-hh-border bg-hh-panel-soft text-hh-text-muted'
                  }`}
                  onClick={() => {
                    setOnlineSource('spotiflyer')
                    setDownloadProvider('spotiflyer')
                  }}
                  type="button"
                >
                  SpotiFlyer
                </button>
                <button
                  className={`rounded-holySm border px-3 py-2 text-sm ${
                    onlineSource === 'soundbound'
                      ? 'border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)] text-hh-coral-hover'
                      : 'border-hh-border bg-hh-panel-soft text-hh-text-muted'
                  }`}
                  onClick={() => {
                    setOnlineSource('soundbound')
                    setDownloadProvider('soundbound')
                  }}
                  type="button"
                >
                  Soundbound
                </button>
                <button
                  className={`rounded-holySm border px-3 py-2 text-sm ${
                    onlineSource === 'soundcloud'
                      ? 'border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)] text-hh-coral-hover'
                      : 'border-hh-border bg-hh-panel-soft text-hh-text-muted'
                  }`}
                  onClick={() => {
                    setOnlineSource('soundcloud')
                    setDownloadProvider('direct')
                  }}
                  type="button"
                >
                  SoundCloud
                </button>
                <IconButton icon={Search} label="Искать онлайн" onClick={() => void searchOnline()} />
              </div>
              <div className="grid grid-cols-3 gap-2">
                {(['direct', 'spotiflyer', 'soundbound'] as const).map((provider) => (
                  <button
                    className={`rounded-holySm border px-3 py-2 text-xs ${
                      downloadProvider === provider
                        ? 'border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)] text-hh-coral-hover'
                        : 'border-hh-border bg-hh-panel-soft text-hh-text-muted'
                    }`}
                    key={provider}
                    onClick={() => setDownloadProvider(provider)}
                    type="button"
                  >
                    {provider === 'direct' ? 'Direct' : provider === 'spotiflyer' ? 'SpotiFlyer' : 'Soundbound'}
                  </button>
                ))}
              </div>
            </div>
            <div className="mt-4 max-h-[360px] overflow-y-auto pr-1">
              {isSearching ? (
                <LoadingState label="Ищу онлайн" />
              ) : onlineResults.length > 0 ? (
                <div className="grid gap-2">
                  {onlineResults.map((result, index) => (
                    <div className="rounded-holySm border border-hh-border bg-hh-panel-soft p-3" key={result.id || index}>
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-semibold text-hh-text">{result.title || 'Без названия'}</p>
                          <p className="mt-1 truncate text-xs text-hh-text-muted">{result.creator || result.source || onlineSource}</p>
                        </div>
                        <IconButton icon={Download} label="Скачать" onClick={() => void downloadResult(result)} />
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState description="Введите запрос. Если backend search ещё не подключён, появится аккуратное уведомление без тестовых результатов." title="Нет результатов" />
              )}
            </div>
          </Card>
        </section>
      </div>

      <aside className="grid content-start gap-4">
        <Card>
          <SectionHeader title="Music status" />
          <div className="mt-4 space-y-2">
            <MetricRow icon={ListMusic} label="Tracks" value={String(status?.library?.data?.audioFileCount ?? library.length)} />
            <MetricRow icon={Speaker} label="Output" value={outputDevice} />
            <MetricRow icon={Volume2} label="Volume" value={`${volume}%`} />
            <MetricRow icon={Waves} label="Visualizer" value="preview" />
          </div>
        </Card>

        <Card>
          <SectionHeader title="Selected track" />
          <div className="mt-4 space-y-3">
            <p className="text-base font-semibold leading-6 text-hh-text">{selectedTrack?.title || 'Трек не выбран'}</p>
            <p className="line-clamp-3 text-xs leading-5 text-hh-text-muted">{selectedTrack?.path || 'Выберите трек из библиотеки.'}</p>
            <ActionButton className="w-full" icon={Play} onClick={() => void playSelected()} variant="primary">
              Play selected
            </ActionButton>
            <ActionButton className="w-full" icon={Shuffle} onClick={() => setSelectedTrackId(trackKey(library[Math.floor(Math.random() * Math.max(1, library.length))]))}>
              Random local
            </ActionButton>
          </div>
        </Card>

        <Card>
          <SectionHeader title="Bridge notes" />
          <p className="mt-4 text-xs leading-5 text-hh-text-muted">
            Playback/search/download endpoints stay behind the bridge until a shared music runtime adapter is connected.
            UI shows empty or pending states and never calls music backend directly.
          </p>
        </Card>
      </aside>
    </div>
  )
}

function normalizePlayerState(state: unknown): { label: string; isPlaying: boolean; tone: StatusTone } {
  const value = String(state || '').toLowerCase()
  if (value.includes('play')) {
    return { label: 'Playing', isPlaying: true, tone: 'success' }
  }
  if (value.includes('pause')) {
    return { label: 'Paused', isPlaying: false, tone: 'warning' }
  }
  return { label: 'Stopped', isPlaying: false, tone: 'neutral' }
}

function normalizeVolume(value: unknown) {
  if (typeof value !== 'number' || Number.isNaN(value)) {
    return 72
  }
  return Math.max(0, Math.min(100, Math.round(value <= 1 ? value * 100 : value)))
}

function msToPercent(positionMs = 0, durationMs = 0) {
  if (!durationMs) {
    return 0
  }
  return Math.max(0, Math.min(100, Math.round((positionMs / durationMs) * 100)))
}

function trackDuration(track: MusicTrack | null | undefined, defaultDuration = 0) {
  return Math.max(0, Number(track?.durationMs ?? track?.duration_ms ?? defaultDuration ?? 0))
}

function trackKey(track: MusicTrack | null | undefined) {
  if (!track) {
    return ''
  }
  return String(track.id ?? track.path ?? track.index ?? track.title ?? '')
}

function formatTime(milliseconds = 0) {
  const totalSeconds = Math.max(0, Math.floor(milliseconds / 1000))
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60
  return `${minutes}:${seconds.toString().padStart(2, '0')}`
}
