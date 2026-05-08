import type { ReactNode } from 'react'
import { Bot, Minus, Square, X } from 'lucide-react'
import { StatusChip } from '@/components/ui'
import { cn } from '@/lib/utils'

type StatusTone = 'success' | 'warning' | 'danger' | 'neutral' | 'accent'

type TopBarProps = {
  title: string
  subtitle?: string
  status?: string
  statusTone?: StatusTone
  actions?: ReactNode
  className?: string
}

export function TopBar({
  title,
  subtitle,
  status = 'Готово',
  statusTone = 'success',
  actions,
  className,
}: TopBarProps) {
  return (
    <header className={cn('hh-shell-header', className)}>
      <div className="hh-shell-brand">
        <div className="hh-shell-logo" aria-hidden="true">
          <Bot />
          <span />
        </div>
        <div>
          <h1>{title}</h1>
          {subtitle ? <p>{subtitle}</p> : null}
        </div>
      </div>

      <div className="hh-shell-top-actions">
        <StatusChip label={status} tone={statusTone} />
        {actions}
        <div className="hh-shell-window-controls" aria-label="Window controls">
          <Minus aria-hidden="true" />
          <Square aria-hidden="true" />
          <X aria-hidden="true" />
        </div>
      </div>
    </header>
  )
}
