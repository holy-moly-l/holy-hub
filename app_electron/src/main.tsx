import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import { GlobalErrorBoundary } from './components/global/GlobalErrorBoundary'
import { ActivityProvider } from './state/activity'
import './styles/globals.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <GlobalErrorBoundary>
      <ActivityProvider>
        <App />
      </ActivityProvider>
    </GlobalErrorBoundary>
  </StrictMode>,
)
