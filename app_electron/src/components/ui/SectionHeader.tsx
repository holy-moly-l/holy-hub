import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

type SectionHeaderProps = {
  title: string
  eyebrow?: string
  description?: string
  action?: ReactNode
  className?: string
}

export function SectionHeader({ title, eyebrow, description, action, className }: SectionHeaderProps) {
  return (
    <div className={cn('flex min-w-0 items-start justify-between gap-4', className)}>
      <div className="min-w-0">
        {eyebrow ? (
          <p className="mb-1 text-xs font-medium uppercase tracking-[0.14em] text-hh-sand">{eyebrow}</p>
        ) : null}
        <h2 className="break-words text-xl font-semibold leading-tight text-hh-text">{title}</h2>
        {description ? <p className="mt-1 text-sm leading-5 text-hh-text-muted">{description}</p> : null}
      </div>
      {action ? <div className="flex max-w-[45%] shrink-0 justify-end">{action}</div> : null}
    </div>
  )
}
