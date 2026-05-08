import { AlertTriangle } from 'lucide-react'
import { ActionButton } from './ActionButton'

type ErrorStateProps = {
  title: string
  description?: string
  retryLabel?: string
  onRetry?: () => void
}

export function ErrorState({ title, description, retryLabel, onRetry }: ErrorStateProps) {
  return (
    <div className="min-w-0 rounded-holyMd border border-hh-danger/35 bg-hh-danger/10 p-4">
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 size-5 shrink-0 text-hh-danger" aria-hidden="true" />
        <div className="min-w-0">
          <h3 className="text-sm font-semibold text-hh-text">{title}</h3>
          {description ? <p className="mt-1 break-words text-sm leading-5 text-hh-text-muted">{description}</p> : null}
          {retryLabel ? (
            <ActionButton className="mt-3" onClick={onRetry} variant="danger">
              {retryLabel}
            </ActionButton>
          ) : null}
        </div>
      </div>
    </div>
  )
}
