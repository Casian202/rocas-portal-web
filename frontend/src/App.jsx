import { Routes, Route } from 'react-router-dom'
import Layout from './Layout'
import PageNotFound from './lib/PageNotFound'
import LoginPage from './pages/LoginPage'
import Dashboard from './pages/Dashboard'
import { PAGES } from './pages.config'

// Pattern: rutele per-org vin din pages.config.js ({{PAGE_MODULES}}).
// Cele două rute de bază (/login, /) sunt fixe; restul se montează sub /app cu Layout.
// Gate-ul de rol pentru paginile adminOnly: patternul real în AuthContext (v. templates/_reference).
export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/LoginPage" element={<LoginPage />} />
      <Route path="/" element={<Dashboard />} />
      <Route path="/app" element={<Layout />}>
        {Object.entries(PAGES)
          .filter(([k]) => !['LoginPage','Dashboard','Landing'].includes(k))
          .map(([key, cfg]) => (
            <Route key={key} path={(cfg.path || '/'+key.toLowerCase()).replace(/^\//,'')} element={<cfg.Component />} />
          ))}
      </Route>
      <Route path="*" element={<PageNotFound />} />
    </Routes>
  )
}
