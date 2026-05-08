import { Component, type ErrorInfo, type ReactNode } from 'react'
import { AlertTriangle, RefreshCw } from 'lucide-react'
import { ActionButton, Card } from '@/components/ui'
import { sanitizeForLog } from '@/state/activity'

type GlobalErrorBoundaryProps = {
  children: ReactNode
}

type GlobalErrorBoundaryState = {
  error: Error | null
  errorInfo: ErrorInfo | null
}

export class GlobalErrorBoundary extends Component<GlobalErrorBoundaryProps, GlobalErrorBoundaryState> {
  state: GlobalErrorBoundaryState = {
    error: null,
    errorInfo: null,
  }

  static getDerivedStateFromError(error: Error): Partial<GlobalErrorBoundaryState> {
    return { error }
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    this.setState({ errorInfo })
    console.error('Holy Hub frontend crashed', sanitizeForLog({ error: error.message, errorInfo }))
  }

  reset = () => {
    this.setState({ error: null, errorInfo: null })
  }

  render() {
    if (!this.state.error) {
      return this.props.children
    }

    return (
      <div className="min-h-screen bg-hh-bg p-6 text-hh-text">
        <div className="mx-auto grid min-h-[calc(100vh-48px)] max-w-3xl place-items-center">
          <Card className="w-full border-hh-danger/35 bg-hh-danger/10">
            <div className="flex items-start gap-4">
              <AlertTriangle className="mt-1 size-7 shrink-0 text-hh-danger" aria-hidden="true" />
              <div className="min-w-0">
                <h1 className="text-2xl font-semibold text-hh-text">Frontend component crashed</h1>
                <p className="mt-2 text-sm leading-6 text-hh-text-muted">
                  Holy Hub UI поймал ошибку компонента и остановил рендер, чтобы не сломать весь shell. Backend-модули не затронуты.
                </p>
                <div className="mt-4 rounded-holySm border border-hh-border bg-hh-bg-elevated p-3">
                  <p className="break-words text-sm font-semibold text-hh-text">{this.state.error.message}</p>
                  {this.state.errorInfo?.componentStack ? (
                    <pre className="mt-3 max-h-64 overflow-auto text-[11px] leading-5 text-hh-text-muted">
                      {this.state.errorInfo.componentStack}
                    </pre>
                  ) : null}
                </div>
                <ActionButton className="mt-5" icon={RefreshCw} onClick={this.reset} variant="danger">
                  Try render again
                </ActionButton>
              </div>
            </div>
          </Card>
        </div>
      </div>
    )
  }
}
