# Inventar frontend (baza), derivat din Portal-web @3c025fe
*(surse: frontend-map.md din docs/analysis/ + build logs; cifre verificate direct pe copiile prezente)*

- Stivă: React 18 (JSX, fără TS), Vite 6, Tailwind 3.4 (darkMode: class), shadcn „new-york",
  @tanstack/react-query + axios, lucide-react, framer-motion, sonner, react-hook-form + zod.
- kit UI: 48 de fișiere în src/components/ui (_primitive shadcn + EmptyState + ConfirmHost).
- Lib generic: utils, query-client, AuthContext (JWT + {{PROFILE_ENDPOINT}}), SiteSettingsContext (teme DB),
  applyTheme (tokens HSL live), WebSocketContext (reconnect + invalidate), PageNotFound.
- AI: src/components/AIChatWidget.jsx — chat FAB global, SSE/flow token-by-token, ascunde pe paginile editor.
- Editor: pattern Canvas Studio — templates/editor-with-canvas (fabric.js, multi-pagină,
  {version,pages[]}, export PNG/JPG/SVG/JSON/PDF/PPTX, thumbnails, imageSearch panel w/ {{IMAGE_SEARCH_PROVIDER}}).
- Teme: tokens HSL în index.css (--primary, --module-brand-a/b), ThemeSelector/applyTheme, favicon/logo DB-driven.
- Rute: pattern App.jsx (loop PAGES din pages.config.js) — cf. portal: 51 rute runtime w/ 22 statice+27 loop+2 wildcard.
- Exclusion list business: aquakeys*/scada*/caiet*/aquameet/*tickets*/*quiz*/AqaPdf/base44 + branding Aquatim.
- Verificare zero-scântei: scan business-words pe scaffold+templates = 0 (v4).
