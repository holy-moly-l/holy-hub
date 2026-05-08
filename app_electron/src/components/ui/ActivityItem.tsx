import type { ComponentType } from 'react'
import { cn } from '@/lib/utils'

type ActivityItemProps = {
  title: string
  description?: string
  time?: string
  icon?: ComponentType<{ className?: string }>
  tone?: 'neutral' | 'accent' | 'success' | 'warning'
  className?: string
}

const toneClasses = {
  neutral: 'bg-hh-panel-soft text-hh-text-muted',
  accent: 'bg-[var(--hh-coral-soft)] text-hh-coral-hover',
  success: 'bg-hh-success/10 text-hh-success',
  warning: 'bg-hh-warning/10 text-hh-warning',
}

export function ActivityItem({
  title,
  description,
  time,
  icon: Icon,
  tone = 'neutral',
  className,
}: ActivityItemProps) {
  return (
    <div className={cn('flex items-start gap-3 rounded-holySm p-2', className)}>
      <div className={cn('mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-holySm', toneClasses[tone])}>
        {Icon ? <Icon className="size-4" aria-hidden="true" /> : <span className="size-1.5 rounded-full bg-current" />}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between gap-3">
          <p className="truncate text-sm font-semibold text-hh-text">{title}</p>
          {time ? <span className="shrink-0 text-xs text-hh-text-subtle">{time}</span> : null}
        </div>
        {description ? <p className="mt-0.5 line-clamp-2 text-xs leading-5 text-hh-text-muted">{description}</p> : null}
      </div>
    </div>
  )
}
