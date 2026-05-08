import type { ComponentType } from 'react'
import { Inbox } from 'lucide-react'
import { cn } from '@/lib/utils'
import { ActionButton } from './ActionButton'

type EmptyStateProps = {
  title: string
  description?: string
  actionLabel?: string
  icon?: ComponentType<{ className?: string }>
  onAction?: () => void
  className?: string
}

export function EmptyState({ title, description, actionLabel, icon: Icon = Inbox, onAction, className }: EmptyStateProps) {
  return (
    <div className={cn('flex min-h-40 min-w-0 flex-col items-center justify-center rounded-holyMd border border-dashed border-hh-border bg-hh-panel-soft p-5 text-center', className)}>
      <Icon className="size-6 text-hh-sand" aria-hidden="true" />
      <h3 className="mt-3 max-w-full break-words text-sm font-semibold text-hh-text">{title}</h3>
      {description ? <p className="mt-1 max-w-sm text-sm leading-5 text-hh-text-muted">{description}</p> : null}
      {actionLabel ? (
        <ActionButton className="mt-4" onClick={onAction} variant="secondary">
          {actionLabel}
        </ActionButton>
      ) : null}
    </div>
  )
}
