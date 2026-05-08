import type { ReactNode } from 'react'
import type { SidebarItem } from './Sidebar'
import { Sidebar } from './Sidebar'
import { TopBar } from './TopBar'

type StatusTone = 'success' | 'warning' | 'danger' | 'neutral' | 'accent'

type AppShellProps = {
  navItems: SidebarItem[]
  onNavigate?: (id: string) => void
  title: string
  subtitle?: string
  backendStatus?: string
  backendStatusTone?: StatusTone
  topBarActions?: ReactNode
  rightUtility?: ReactNode
  children: ReactNode
}

export function AppShell({
  navItems,
  onNavigate,
  title,
  subtitle,
  backendStatus,
  backendStatusTone,
  topBarActions,
  rightUtility,
  children,
}: AppShellProps) {
  return (
    <div className="hh-shell-page" data-theme="holy_moly">
      <div className="hh-shell-window">
        <TopBar
          actions={topBarActions}
          status={backendStatus}
          statusTone={backendStatusTone}
          subtitle={subtitle}
          title={title}
        />
        <div className="hh-shell-body">
          <Sidebar items={navItems} onNavigate={onNavigate} systemOffline={backendStatusTone === 'danger'} />
          <main className="hh-shell-main">
            <div className={rightUtility ? 'hh-shell-content with-utility' : 'hh-shell-content'}>
              <div className="min-w-0">{children}</div>
              {rightUtility ? <aside className="grid content-start gap-5">{rightUtility}</aside> : null}
            </div>
          </main>
        </div>
        <footer className="hh-shell-footer">
          <div>
            <span>«Мудрость создаёт дом, разум утверждает его.»</span>
            <strong>Притчи 24:3</strong>
          </div>
          <div>
            <time>15:42</time>
            <span />
            <time>23.05.2025</time>
          </div>
        </footer>
      </div>
    </div>
  )
}
