import type { ComponentType } from 'react'
import { cn } from '@/lib/utils'

type ToggleRowProps = {
  title: string
  description?: string
  checked?: boolean
  icon?: ComponentType<{ className?: string }>
  onToggle?: () => void
  className?: string
}

export function ToggleRow({ title, description, checked = false, icon: Icon, onToggle, className }: ToggleRowProps) {
  return (
    <div className={cn('flex min-h-16 items-center justify-between gap-4 rounded-holySm border border-hh-border bg-hh-panel-soft p-3', className)}>
      <div className="flex min-w-0 items-center gap-3">
        {Icon ? <Icon className="size-4 shrink-0 text-hh-sand" aria-hidden="true" /> : null}
        <div className="min-w-0">
          <p className="text-sm font-semibold leading-5 text-hh-text">{title}</p>
          {description ? <p className="mt-0.5 text-xs leading-4 text-hh-text-muted">{description}</p> : null}
        </div>
      </div>
      <button
        aria-pressed={checked}
        className={cn(
          'relative h-6 w-11 shrink-0 overflow-hidden rounded-full border transition-colors disabled:cursor-not-allowed disabled:opacity-45',
          checked ? 'border-[var(--hh-coral-border)] bg-hh-coral' : 'border-hh-border-strong bg-hh-bg-elevated',
        )}
        onClick={onToggle}
        type="button"
      >
        <span
          className={cn(
            'absolute top-1/2 left-1 size-4 -translate-y-1/2 rounded-full bg-hh-text transition-[left] duration-150',
            checked ? 'left-[calc(100%-1.25rem)]' : 'left-1',
          )}
        />
      </button>
    </div>
  )
}
