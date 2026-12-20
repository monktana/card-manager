import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import '@fontsource-variable/roboto-flex/wdth.css'
import './styles.css'
import { App } from './App'
import { StagingProvider } from './staging'
import { StoreProvider } from './store'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {/* Ohne Transitions: Filterfelder hängen an der Adresse und müssen sofort folgen. */}
    <BrowserRouter useTransitions={false}>
      <StoreProvider>
        <StagingProvider>
          <App />
        </StagingProvider>
      </StoreProvider>
    </BrowserRouter>
  </StrictMode>,
)
