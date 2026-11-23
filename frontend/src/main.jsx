import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { Toaster as SonnerToaster } from "@/components/ui/sonner"
import './index.css'
import { QueryClientProvider } from '@tanstack/react-query'
import { AuthProvider } from './lib/AuthContext'
import { SiteSettingsProvider } from './lib/SiteSettingsContext'
import { WebSocketProvider } from './lib/WebSocketContext'
import { queryClientInstance } from './lib/query-client'
// PROVIDER-ORDER: QueryClient -> Router -> Auth -> SiteSettings -> WebSocket
ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClientInstance}>
      <BrowserRouter>
        <AuthProvider><SiteSettingsProvider><WebSocketProvider>
          <App />
          <SonnerToaster />
        </WebSocketProvider></SiteSettingsProvider></AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>)
/* INFERRED pattern — rewire providers exact ca in repo-ul sursa inainte de release */