import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import './index.css'
import { AuthProvider } from './lib/AuthContext'

/* ErrorBoundary ce prinde React #31 + alte erori de rendering */
class EB extends React.Component {
  constructor(props) { super(props); this.state = { hasError: false, msg: '' } }
  static getDerivedStateFromError(err) { return { hasError: true, msg: err.message } }
  componentDidCatch(err, info) { console.warn('[EB] caught:', err.message) }
  render() {
    if (this.state.hasError) return null
    return this.props.children
  }
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <BrowserRouter>
    <AuthProvider>
      <EB><App /></EB>
    </AuthProvider>
  </BrowserRouter>
)
