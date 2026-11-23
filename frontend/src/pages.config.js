// REGISTRUL DE PAGINI — pattern: PAGES mapat lazy; rocas-pagini: LoginPage, Portal (dashboard+proiect)
import { lazy } from 'react'
export const PAGES = {
  LoginPage:  { Component: lazy(() => import('./pages/LoginPage')),  path: '/login',  adminOnly: false },
  Dashboard:  { Component: lazy(() => import('./pages/Dashboard')),  path: '/',       adminOnly: false },
  // exemplu pagină admin generic:
  SettingsPage: { Component: lazy(() => import('./pages/SettingsPage')), path: '/settings', adminOnly: true },
}
export const ADMIN_ONLY_PAGES = ['SettingsPage'] // SettingsPage
/* Pattern complet: templates/_reference/pages.config.APPLICATION-REFERENCE.js */
