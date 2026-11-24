import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { ErrorBoundary } from './lib/ErrorBoundary'
import './index.css'
import { AuthProvider } from './lib/AuthContext'
ReactDOM.createRoot(document.getElementById('root')).render(
  <BrowserRouter>
    <AuthProvider>
      <ErrorBoundary><App /></ErrorBoundary>
    </AuthProvider>
  </BrowserRouter>
)
