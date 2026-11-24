import { Routes, Route } from 'react-router-dom'
import Layout from './Layout'
import PageNotFound from './lib/PageNotFound'
import Dashboard from './pages/Dashboard'
import { PAGES } from './pages.config'

// RoCas portal: landing public + login + portal (guardat local) + pagină proiect.
import LandingPage from './pages/LandingPage'
import RocasLoginPage from './pages/RocasLoginPage'
import RocasPortal from './pages/RocasPortal'
import RocasProject from './pages/RocasProject'
import VitrinaPublica from './pages/VitrinaPublica'
import VitrinaGallery from './components/rocas/VitrinaGallery'
import SolidCraftProiectare from './pages/SolidCraftProiectare'
import PortalLayout from './components/rocas/PortalLayout'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<RocasLoginPage />} />
      <Route path="/LoginPage" element={<RocasLoginPage />} />
      <Route path="/rocas" element={<RocasPortal />} />
      <Route path="/rocas/administrare" element={<RocasPortal />} />
      <Route path="/vitrina" element={<VitrinaPublica />} />
      <Route path="/rocas/dispozitive" element={<RocasPortal />} />
      <Route path="/rocas/administrare" element={<RocasPortal />} />
      <Route path="/rocas/solidcraft" element={<SolidCraftProiectare />} />
      <Route path="/rocas/vitrina" element={<PortalLayout active="/rocas/vitrina"><VitrinaGallery /></PortalLayout>} />
      <Route path="/rocas/proiect/:id" element={<RocasProject />} />
      <Route path="/dashboard" element={<Dashboard />} />
      <Route path="/app" element={<Layout />}>
        {Object.entries(PAGES)
          .filter(([k]) => !['LoginPage', 'Dashboard', 'Landing'].includes(k))
          .map(([key, cfg]) => (
            <Route key={key} path={(cfg.path || '/'+key.toLowerCase()).replace(/^\//,'')} element={<cfg.Component />} />
          ))}
      </Route>
      <Route path="*" element={<PageNotFound />} />
    </Routes>
  )
}
