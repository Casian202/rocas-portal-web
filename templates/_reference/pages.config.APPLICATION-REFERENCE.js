import { lazy } from 'react';

// Lazy loading pentru pagini - reduce initial bundle size cu ~80%
// Paginile se incarca doar cand sunt accesate

// Pagini frecvent folosite - incarcate eager pentru UX rapid
import Dashboard from './pages/Dashboard';
import LoginPage from './pages/LoginPage';

// Pagini mai putin frecvente - lazy loaded
const AdminDashboard = lazy(() => import('./pages/AdminDashboard'));
const AppWorkspace = lazy(() => import('./pages/AppWorkspace'));
const MyTickets = lazy(() => import('./pages/MyTickets'));
const TicketDetails = lazy(() => import('./pages/TicketDetails'));
const InterfaceEditor = lazy(() => import('./pages/InterfaceEditor'));
const UserProfile = lazy(() => import('./pages/UserProfile'));
const ReportingDashboard = lazy(() => import('./pages/ReportingDashboard'));
const VideoCallPage = lazy(() => import('./pages/VideoCallPage'));
const VendorDashboard = lazy(() => import('./pages/VendorDashboard'));
const VendorTicketDetails = lazy(() => import('./pages/VendorTicketDetails'));
const ReportingTerti = lazy(() => import('./pages/ReportingTerti'));
// CaietDashboard rămâne în rute — e lista/crearea caietelor (v2-aware).
// Doar editorul v1 (CaietEditor) e retras: deschiderea merge la /CaietV2Editor.
const CaietDashboard = lazy(() => import('./pages/CaietDashboard'));
const ProcessesDashboard = lazy(() => import('./pages/ProcessesDashboard'));
const ProcessDetails = lazy(() => import('./pages/ProcessDetails'));
const AqaPdf = lazy(() => import('./pages/AqaPdf'));
const CanvasDashboard = lazy(() => import('./pages/CanvasDashboard'));
const CanvasEditor = lazy(() => import('./pages/CanvasEditor'));
const QuizDashboard = lazy(() => import('./pages/QuizDashboard'));
const QuizCreator = lazy(() => import('./pages/QuizCreator'));
const QuizHost = lazy(() => import('./pages/QuizHost'));
const QuizJoin = lazy(() => import('./pages/QuizJoin'));
// AquaMeet (Faza 1): ședințe online + fizice — dashboard în PAGES (rută generată
// /AquaMeetDashboard); sala live /call/aquameet/:id va fi rută EXPLICITĂ în App.jsx,
// în afara PAGES, pe modelul SCADA (fără guard-ul LayoutWrapper).
const AquaMeetDashboard = lazy(() => import('./pages/AquaMeetDashboard'));
// AquaMeetRoom — consumată DOAR de ruta explicită /call/aquameet/:sessionId (App.jsx)
const AquaMeetRoomLazy = lazy(() => import('./pages/AquaMeetRoom'));
const AquaKeysDashboard = lazy(() => import('./pages/aquakeys/AquaKeysDashboard'));
const AquaKeysLicenseDetails = lazy(() => import('./pages/aquakeys/AquaKeysLicenseDetails'));
const AquaKeysAdminPanel = lazy(() => import('./pages/aquakeys/AquaKeysAdminPanel'));
// Caiet v2 (SS12, Phase 5 wiring) — feature-flag guarded inside the pages.
const CaietV2TemplateMapper = lazy(() => import('./pages/CaietV2TemplateMapper'));
const CaietV2Wizard = lazy(() => import('./pages/CaietV2Wizard'));
const CaietV2Editor = lazy(() => import('./pages/CaietV2Editor'));
// Centru SCADA (Faza 2) — paginile modulului, CONSUMATE DOAR de rutele explicite din App.jsx
// (sub guard ScadaOpsRoute). NU intră în PAGES: loop-ul generat ar crea rute ne-protejate
// /ScadaTicketList etc. (ScadaOpsLayout e wrap-component, nici el NU e aici).
// ScadaAdmin a fost eliminat — administrarea e în AdminDashboard (tab „SCADA").
const ScadaTicketList = lazy(() => import('./pages/scada/ScadaTicketList'));
const ScadaTicketDetails = lazy(() => import('./pages/scada/ScadaTicketDetails'));
const ScadaKpi = lazy(() => import('./pages/scada/ScadaKpi'));
const ScadaCalls = lazy(() => import('./pages/scada/ScadaCalls'));
// Faza 6 (TASK D): pagina „TERȚI" — guard propriu (ScadaAdminRoute, mai jos).
const ScadaVendors = lazy(() => import('./pages/scada/ScadaVendors'));

import __Layout from './Layout.jsx';


export const PAGES = {
    "AdminDashboard": AdminDashboard,
    "AppWorkspace": AppWorkspace,
    "Dashboard": Dashboard,
    "MyTickets": MyTickets,
    "TicketDetails": TicketDetails,
    "LoginPage": LoginPage,
    "InterfaceEditor": InterfaceEditor,
    "UserProfile": UserProfile,
    "ReportingDashboard": ReportingDashboard,
    "VideoCallPage": VideoCallPage,
    "VendorDashboard": VendorDashboard,
    "VendorTicketDetails": VendorTicketDetails,
    "ReportingTerti": ReportingTerti,
    "CaietDashboard": CaietDashboard,
    // CaietEditor (v1) eliminat din PAGES — editarea merge la CaietV2Editor.
    "ProcessesDashboard": ProcessesDashboard,
    "ProcessDetails": ProcessDetails,
    "AqaPdf": AqaPdf,
    "CanvasDashboard": CanvasDashboard,
    "CanvasEditor": CanvasEditor,
    "QuizDashboard": QuizDashboard,
    "QuizCreator": QuizCreator,
    "QuizHost": QuizHost,
    "AquaMeetDashboard": AquaMeetDashboard,
    "AquaKeysDashboard": AquaKeysDashboard,
    "AquaKeysLicenseDetails": AquaKeysLicenseDetails,
    "AquaKeysAdminPanel": AquaKeysAdminPanel,
    "CaietV2TemplateMapper": CaietV2TemplateMapper,
    "CaietV2Wizard": CaietV2Wizard,
    "CaietV2Editor": CaietV2Editor,
}

// Rutele explicite din App.jsx consumă componentele scada de aici (în afara PAGES — rutele
// generate automat NU trebuie să le atingă; guard-ul ScadaOpsRoute e singura intrare).
export const SCADA_PAGES = {
    "ScadaTicketList": ScadaTicketList,
    "ScadaTicketDetails": ScadaTicketDetails,
    "ScadaKpi": ScadaKpi,
    "ScadaCalls": ScadaCalls,
    "ScadaVendors": ScadaVendors,
}

// Rutele explicite din App.jsx consumă sala live AquaMeet de aici (în AFARA
// PAGES — loop-ul generat NU o trebuie să o producă; modelul SCADA).
export const AQUAMEET_PAGES = {
    "AquaMeetRoomLazy": AquaMeetRoomLazy,
}

export const pagesConfig = {
    mainPage: "Dashboard",
    Pages: PAGES,
    Layout: __Layout,
};
