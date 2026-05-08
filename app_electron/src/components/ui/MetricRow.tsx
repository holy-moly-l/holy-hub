import type { ComponentType } from 'react'
import { cn } from '@/lib/utils'

type MetricRowProps = {
  label: string
  value: string
  icon?: ComponentType<{ className?: string }>
  trend?: 'up' | 'down' | 'flat'
  className?: string
}

export function MetricRow({ label, value, icon: Icon, trend = 'flat', className }: MetricRowProps) {
  return (
    <div className={cn('flex h-11 items-center justify-between gap-3 rounded-holySm px-2', className)}>
      <div className="flex min-w-0 items-center gap-3">
        {Icon ? <Icon className="size-4 shrink-0 text-hh-sand" aria-hidden="true" /> : null}
        <span className="truncate text-sm text-hh-text-muted">{label}</span>
      </div>
      <div className="flex min-w-0 shrink-0 items-center gap-2">
        <span className="max-w-40 truncate text-sm font-semibold text-hh-text">{value}</span>
        <span
          className={cn(
            'h-5 w-12 rounded-[2px] border border-hh-border',
            trend === 'up' && 'bg-[linear-gradient(90deg,transparent_0_15%,var(--hh-coral)_15%_19%,transparent_19%_35%,var(--hh-coral)_35%_39%,transparent_39%_100%)]',
            trend === 'down' && 'bg-[linear-gradient(90deg,transparent_0_25%,var(--hh-sand)_25%_29%,transparent_29%_55%,var(--hh-sand)_55%_59%,transparent_59%_100%)]',
            trend === 'flat' && 'bg-hh-panel-soft',
          )}
          aria-hidden="true"
        />
      </div>
    </div>
  )
}
