import '@fontsource/noto-sans-bengali/400.css'
import '@fontsource/noto-sans-bengali/600.css'
import '@fontsource/noto-sans-bengali/700.css'
import './index.css'
import './i18n'

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App.tsx'
import OfflineBanner from './components/OfflineBanner.tsx'
import { hydrate, persist } from './offline/persister.ts'
import { startSync } from './offline/sync.ts'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, refetchOnWindowFocus: false },
    // Mutations must run offline too: they fall back to the outbox on a network error (offline/outbox.ts).
    mutations: { networkMode: 'always' },
  },
})

async function boot() {
  try {
    await hydrate(queryClient) // offline read cache from IndexedDB
  } catch {
    // IndexedDB unavailable (private mode): run without the offline cache
  }
  persist(queryClient)
  startSync(queryClient)

  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <OfflineBanner />
          <App />
        </BrowserRouter>
      </QueryClientProvider>
    </StrictMode>,
  )
}

void boot()
