import { cn } from '@/lib/utils'

type ProgressBarProps = {
  value: number
  label?: string
  className?: string
}

export function ProgressBar({ value, label, className }: ProgressBarProps) {
  const clamped = Math.max(0, Math.min(100, value))

  return (
    <div className={cn('space-y-2', className)}>
      {label ? (
        <div className="flex items-center justify-between text-xs text-hh-text-muted">
          <span>{label}</span>
          <span className="font-semibold text-hh-text">{clamped}%</span>
        </div>
      ) : null}
      <div className="h-2 overflow-hidden rounded-full bg-hh-bg-elevated">
        <div className="h-full rounded-full bg-hh-coral" style={{ width: `${clamped}%` }} />
      </div>
    </div>
  )
}
