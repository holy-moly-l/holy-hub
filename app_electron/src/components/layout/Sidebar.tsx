import type { ComponentType } from 'react'
import { Bot } from 'lucide-react'
import { cn } from '@/lib/utils'

export type SidebarItem = {
  id: string
  label: string
  icon: ComponentType<{ className?: string }>
  active?: boolean
}

type SidebarProps = {
  items: SidebarItem[]
  onNavigate?: (id: string) => void
  className?: string
  systemOffline?: boolean
}

export function Sidebar({ items, onNavigate, className, systemOffline = false }: SidebarProps) {
  return (
    <aside className={cn('hh-shell-sidebar', className)}>
      <nav className="hh-shell-nav" aria-label="Основные разделы">
        {items.map((item) => {
          const Icon = item.icon
          return (
            <button
              aria-current={item.active ? 'page' : undefined}
              className={item.active ? 'active' : ''}
              key={item.id}
              onClick={() => onNavigate?.(item.id)}
              type="button"
            >
              <Icon aria-hidden="true" />
              <span>{item.label}</span>
            </button>
          )
        })}
      </nav>

      <div className="hh-shell-sidebar-status">
        <div className="hh-shell-small-logo" aria-hidden="true">
          <Bot />
          <span />
        </div>
        <i />
        <div>
          <strong>{systemOffline ? 'Система offline' : 'Система активна'}</strong>
          <p>{systemOffline ? 'Проверьте bridge' : 'Все службы работают'}</p>
        </div>
      </div>
    </aside>
  )
}
