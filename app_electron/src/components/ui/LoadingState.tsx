import { cn } from '@/lib/utils'

type LoadingStateProps = {
  label?: string
  className?: string
}

export function LoadingState({ label = 'Загрузка', className }: LoadingStateProps) {
  return (
    <div className={cn('flex min-h-32 min-w-0 items-center justify-center gap-3 rounded-holyMd border border-hh-border bg-hh-panel-soft p-5 text-sm text-hh-text-muted', className)}>
      <span className="size-3 animate-pulse rounded-full bg-hh-coral" aria-hidden="true" />
      <span className="truncate">{label}</span>
    </div>
  )
}
