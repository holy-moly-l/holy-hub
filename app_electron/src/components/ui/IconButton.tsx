import type { ButtonHTMLAttributes, ComponentType } from 'react'
import { cn } from '@/lib/utils'

type IconButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  icon: ComponentType<{ className?: string }>
  label: string
  active?: boolean
}

export function IconButton({ className, icon: Icon, label, active = false, type = 'button', ...props }: IconButtonProps) {
  return (
    <button
      aria-label={label}
      title={label}
      className={cn(
        'inline-flex size-10 items-center justify-center rounded-holySm border text-hh-text-muted transition-colors disabled:cursor-not-allowed disabled:opacity-45',
        active
          ? 'border-[var(--hh-coral-border)] bg-[var(--hh-coral-soft)] text-hh-coral-hover active:bg-hh-panel-hover'
          : 'border-hh-border bg-hh-panel-soft hover:bg-hh-panel-hover hover:text-hh-text active:bg-hh-bg-elevated',
        className,
      )}
      type={type}
      {...props}
    >
      <Icon className="size-4" aria-hidden="true" />
    </button>
  )
}
