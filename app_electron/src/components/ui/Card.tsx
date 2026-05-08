import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

type CardProps = {
  children: ReactNode
  className?: string
  tone?: 'default' | 'soft' | 'accent'
}

export function Card({ children, className, tone = 'default' }: CardProps) {
  return (
    <section
      className={cn(
        'rounded-holyMd border p-5 shadow-hh-panel hh-unified-card',
        tone === 'default' && 'border-hh-border bg-hh-panel',
        tone === 'soft' && 'border-hh-border bg-hh-panel-soft',
        tone === 'accent' && 'border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)]',
        className,
      )}
    >
      {children}
    </section>
  )
}
