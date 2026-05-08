import { cn } from '@/lib/utils'

type StatusTone = 'success' | 'warning' | 'danger' | 'neutral' | 'accent'

type StatusChipProps = {
  label: string
  tone?: StatusTone
  dot?: boolean
  className?: string
}

const toneClasses: Record<StatusTone, string> = {
  success: 'border-hh-success/30 bg-hh-success/10 text-hh-success',
  warning: 'border-hh-warning/30 bg-hh-warning/10 text-hh-warning',
  danger: 'border-hh-danger/30 bg-hh-danger/10 text-hh-danger',
  neutral: 'border-hh-border bg-hh-panel-soft text-hh-text-muted',
  accent: 'border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)] text-hh-coral-hover',
}

export function StatusChip({ label, tone = 'neutral', dot = true, className }: StatusChipProps) {
  return (
    <span
      className={cn(
        'inline-flex h-7 max-w-full items-center gap-2 rounded-holySm border px-2.5 text-xs font-medium hh-unified-chip',
        toneClasses[tone],
        className,
      )}
    >
      {dot ? <span className="size-1.5 shrink-0 rounded-full bg-current" aria-hidden="true" /> : null}
      <span className="truncate">{label}</span>
    </span>
  )
}
