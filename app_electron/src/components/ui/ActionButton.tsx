import type { ButtonHTMLAttributes, ComponentType } from 'react'
import { cn } from '@/lib/utils'

type ActionButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger'

type ActionButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  icon?: ComponentType<{ className?: string }>
  variant?: ActionButtonVariant
}

const variantClasses: Record<ActionButtonVariant, string> = {
  primary: 'border-[var(--hh-coral-border)] bg-hh-coral text-[#170b09] hover:bg-hh-coral-hover active:bg-hh-coral-hover',
  secondary: 'border-hh-border-strong bg-hh-panel-soft text-hh-text hover:bg-hh-panel-hover active:bg-hh-bg-elevated',
  ghost: 'border-transparent bg-transparent text-hh-text-muted hover:bg-hh-panel-soft hover:text-hh-text active:bg-hh-bg-elevated',
  danger: 'border-hh-danger/40 bg-hh-danger/15 text-hh-danger hover:bg-hh-danger/20 active:bg-hh-danger/25',
}

export function ActionButton({
  children,
  className,
  icon: Icon,
  variant = 'secondary',
  type = 'button',
  ...props
}: ActionButtonProps) {
  return (
    <button
      className={cn(
        'inline-flex h-10 max-w-full items-center justify-center gap-2 rounded-holySm border px-3 text-sm font-semibold transition-[transform,box-shadow,background-color,border-color,color] duration-150 ease-out disabled:cursor-not-allowed disabled:opacity-45 active:scale-[0.985] active:translate-y-px hh-unified-button',
        variantClasses[variant],
        className,
      )}
      type={type}
      {...props}
    >
      {Icon ? <Icon className="size-4 shrink-0" aria-hidden="true" /> : null}
      <span className="truncate">{children}</span>
    </button>
  )
}
