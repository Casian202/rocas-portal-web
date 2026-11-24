import { Routes, Route } from 'react-router-dom'
import { Navigate } from 'react-router-dom'
import PageNotFound from './lib/PageNotFound'
import LoginPage from './pages/LoginPage'

/* RoCasScan portal — rutele reale (landing + login + portal + proiect + SolidCraft + vitrină + administrare) */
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
      <Route path="/" element={<Navigate to="/" replace />} />
      <Route path="/rocas" element={<RocasPortal />} />
      <Route path="/rocas/dispozitive" element={<RocasPortal />} />
      <Route path="/rocas/administrare" element={<RocasPortal />} />
      <Route path="/rocas/solidcraft" element={<SolidCraftProiectare />} />
      <Route path="/rocas/vitrina" element={<PortalLayout active="/rocas/vitrina"><VitrinaGallery /></PortalLayout>} />
      <Route path="/rocas/proiect/:id" element={<RocasProject />} />
      <Route path="/vitrina" element={<VitrinaPublica />} />
      <Route path="*" element={<PageNotFound />} />
    </Routes>
  )
}
