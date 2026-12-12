import '@fontsource/noto-sans-bengali/400.css'
import '@fontsource/noto-sans-bengali/600.css'
import '@fontsource/noto-sans-bengali/700.css'
import './index.css'
import i18n from './i18n'

import { QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App.tsx'
import { ApiError } from './api/client.ts'
import { errorMessage } from './api/errors.ts'
import OfflineBanner from './components/OfflineBanner.tsx'
import Toaster, { toast } from './components/ui/Toast.tsx'
import { hydrate, persist } from './offline/persister.ts'
import { startSync } from './offline/sync.ts'

const queryClient: QueryClient = new QueryClient({
  // A background refresh failed while data is already on screen: say so in a toast instead of hiding it.
  // (First loads show their error inline; network errors are covered by the offline banner.)
  queryCache: new QueryCache({
    onError: (err, query) => {
      if (query.state.data === undefined || (err instanceof ApiError && err.code === 'network_error')) return
      toast(errorMessage(i18n.t.bind(i18n), err))
    },
  }),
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
          <Toaster />
        </BrowserRouter>
      </QueryClientProvider>
    </StrictMode>,
  )
}

void boot()
