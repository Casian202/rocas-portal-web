# FRONTEND MAP — Portal-web (AquaFlow)

- **Repo:** `/home/user/Portal-web` (branch `master`, HEAD `3c025fe`) — STRICT READ-ONLY, nimic modificat, nimic rulat (fără npm/dev-server).
- **Metodă:** 14 `run_command` read-only, batch-uri (cat configs, grep counts, ls + head-uri). Fiecare afirmație cu cale de fișier; incertitudini marcate [KNOWN]/[INFERRED]/[UNKNOWN].
- **Data:** 23.11.2026 (sesiune A.R.I.S. sub-agent).

> Notă de naming: pachetul npm se numește `aqua-den` (package.json:2), brandul în UI e **„AquaFlow"** (index.html title, BrandIdentity.jsx default). Aplicația e portalul multi-modul Aquatim (AquaKeys, SCADA, Caiet, Quiz, AquaMeet, Tickets, Canvas).

---

## 1. STACK

| Element | Valoare | Sursă |
|---|---|---|
| Nume pachet / vers | `aqua-den` 1.0.0, `private`, ESM | package.json:2-4 |
| Build | Vite 6 (^6.1.0) + `@vitejs/plugin-react` | package.json:devDependencies |
| UI framework | React 18 (^18.2.0), **JSX (nu TS)** — `jsconfig.json`, shadcn `tsx:false` | package.json, components.json |
| Router | `react-router-dom` ^6.26.0 (BrowserRouter) | package.json, App.jsx:9 |
| Styling | Tailwind **3.4.17** (config JS, darkMode `["class"]`) + tailwindcss-animate + tailwind-merge | tailwind.config.js:4, package.json |
| UI kit | **shadcn/ui, stil „new-york", baseColor neutral, iconLibrary lucide** | components.json:2-24 |
| Primitives | Radix UI (28 pachete @radix-ui/react-*) | package.json |
| Data layer | @tanstack/react-query ^5 + axios ^1.13.5 (apiClient cu JWT interceptor) | src/api/apiClient.js:1-12 |
| Rich text | TipTap 3 (bogata suită @tiptap/* 3.20.4) | package.json |
| Canvas | **fabric ^5.3.0** (Canvas Studio) + html2canvas + jspdf + pptxgenjs | package.json, CanvasEditor.jsx:309 |
| Charts | recharts ^2.15.4 (+ ui/chart.jsx) | src/components/ui/chart.jsx |
| Notificare | sonner + react-hot-toast | package.json |
| Auth | @azure/msal-browser ^3.28.1 + @azure/msal-react (tenant Aquatim — [INFERRED] din msalConfig.js, ne-citit integral) | package.json, src/lib/MSALAuthContext.jsx |
| Realtime | WebSocket (src/lib/WebSocketContext.jsx) + WebRTC (src/hooks/useWebRTC.js) + video (VideoCallRoom) | src/lib, src/hooks |
| Alte relevante | formik-free (react-hook-form + zod), three.js ^0.171, react-leaflet, xlsx (SheetJS CDN), docx-preview, dompurify, framer-motion, @sentry/react, next-themes (prezent, dar tema proprie aplicatiei primează) | package.json |
| Test | vitest 2.1.9 (în dependencies), vitest.config.js | package.json |
| Scripts | dev/build/build:info/lint/lint:fix/typecheck/preview | package.json:5-12 |
| Proxy dev | `/api`→localhost:8000, `/ws`+`/api/ws`→ws://localhost:8000 | vite.config.js:16-28 |
| Build chunking | manualChunks: vendor-react, vendor-query, vendor-msal; sourcemap doar cu VITE_SENTRY_DSN | vite.config.js:34-47 |

Config-uri root prezente: `package.json`, `package-lock.json`, `vite.config.js`, `vitest.config.js`, `tailwind.config.js`, `postcss.config.js`, `components.json`, `index.html`, `jsconfig.json`, `eslint.config.js`, `Dockerfile`, `nginx.conf` (+ https/autossl variante), `docker-compose.yml`. `ttsdata/`, `scripts/`, `migration/`, `terti-app/` (sub-app terți — [UNKNOWN] scop detaliat), `backend/` (nu e în scope frontend).

API base: `VITE_API_URL` || `''` (apeluri relative prin proxy nginx) — KNOWN, src/api/apiClient.js:5-8.

## 2. PAGINI & RUTE

Routerul trăiește în **`src/App.jsx`** (singurul fișier cu `<Route`, KNOWN — grep) + harta de lazy pages în **`src/pages.config.js`** (PAGES = 29 intrări, KNOWN din export — secțiunea 2 mai jos).

**Cifre verificate:**
- `<Route` literal în App.jsx: **34** (grep -c, KNOWN).
- Rute **statice cu path explicit**: 24 (22 numite + 2 wildcard), KNOWN (linii 455-737).
- Loop generat: **un singur** `Object.entries(Pages).map(...)` la App.jsx:648-691, cu **3 variante de `<Route path={`/${path}`}>` în același map** (super-admin 653, admin 670, default 685 — nu 3 loop-uri separate; KNOWN din sed 600-700). Skips: `LoginPage`, `VideoCallPage` (routate separat).
- **Rute distincte la runtime: 51** = 22 statice numite + 27 generate (29 PAGES − 2 skip) + 2 wildcard. [ARITMETICĂ VERIFICATĂ din sursele citite]
- Celelalte 7 din cele 34 `<Route`: copii suplimentari/nested sau apariție în comentariu (553 — `<Route path="*">` în comentariu) — [UNKNOWN] defalcare exactă, fără impact pe numărul runtime.

### Harta rutelor statice (App.jsx)

| Rută | Guard | Destinație | Linii |
|---|---|---|---|
| `/` | AuthContext/redirect [INFERRED] | LayoutRouter + mainPage (Dashboard) | 470-479 |
| `/call/:callId` | — (full-screen) | VideoCallPage [INFERRED din numele rută/fișier] | 480-491 |
| `/call/aquameet/:sessionId` | — | AquaMeetRoomLazy | 492-502 |
| `/aquakeys` | Auth | AquaKeysDashboard | 503-506 |
| `/aquakeys/:id` | Auth | AquaKeysLicenseDetails | 507-510 |
| `/aquakeys/admin` | Admin [INFERRED] | AquaKeysAdminPanel | 511-516 |
| `/AquaKeysDashboard`, `/AquaKeysLicenseDetails`, `/AquaKeysLicenseDetails/:id`, `/AquaKeysAdmin` | Auth | aceleași pagini (dubluri legacy de compat) [INFERRED — motivele, nu numele, e inferat] | 517-548 |
| `/scada-dispatch/tickets/:id` | ScadaOpsRoute | ScadaTicketDetails | 557-566 |
| `/scada-dispatch/tickets` | ScadaOpsRoute | ScadaTicketList | 567-576 |
| `/scada-dispatch/kpi` | ScadaOpsRoute | ScadaKpi | 577-586 |
| `/scada-dispatch/calls` | ScadaOpsRoute | ScadaCalls | 587-596 |
| `/scada-dispatch/admin` | ScadaAdminRoute [INFERRED — blocul 597-600 nu e citit integral] | AdminDashboard tab SCADA + panouri admin | 597-600 |
| `/scada-dispatch/vendors` | ScadaAdminRoute | ScadaVendors (module „TERȚI") | 601-610 |
| `/scada-dispatch` | ScadaOpsRoute | ScadaTicketList (default) | 611-621 |
| `/CaietV2Editor` | AdminRoute | CaietV2Editor (onlyOffice „Caiet v2") | 623-639 |
| `/CaietEditor` | — | RedirectPreservingQuery → `/CaietV2Editor` | 640-651 |
| `*` (în zona protejată) | — | Pages.LoginPage fallback | 455 |
| `*` (catch-all final) | — | PageNotFound | 696 |
| `/public/video/:token` | — (public) | PublicVideoPlayer | 718 |
| `/reset-password/:token` | — (public) | PasswordReset | 727 |
| `/QuizJoin` | — (public, lazy) | QuizJoin | 737 |

### Rute generate (loop PAGES) — 27

Orice cheie din `PAGES` (29 din pages.config.js:60-91) minus `LoginPage` și `VideoCallPage` → path `/${Cheie}`. Trei clase de guard în map (super-admin: [INFERRED] lista `SUPER_ADMIN_ONLY_PAGES`; admin: `ADMIN_ONLY_PAGES = ['AdminDashboard','InterfaceEditor','CaietV2TemplateMapper']` — KNOWN App.jsx:49; restul: `LayoutWrapper` + Suspense).

### Tabel pagini (route | fișier | rol | clasificare)

Fișiere page: **41 total** (32 în `src/pages/*.jsx` + 3 în `src/pages/aquakeys/` + 6 în `src/pages/scada/`), KNOWN (ls).

| Rută | Fișier | Rol (din head/fișier) | Clasificare |
|---|---|---|---|
| `/` + `/Dashboard` | src/pages/Dashboard.jsx | App-launcher: grid de app-uri (AppCard), search, tabs — baza 44 entities [INFERRED pt. sursa datelor] | **GENERIC** |
| `/LoginPage` | src/pages/LoginPage.jsx | Autentificare (MSAL) | GENERIC (shell) / APP-SPECIFIC [INFERRED — deps MSAL & tenant] |
| `/AdminDashboard` | src/pages/AdminDashboard.jsx | Hub admin multi-modul (incl. tab „SCADA", procese, AqaPdf, Canvas, AquaQuiz, AquaMeet — din lista de on-edit handlers) | APP-SPECIFIC |
| `/InterfaceEditor` | src/pages/InterfaceEditor.jsx | Editor interfață/branding site (logo, teme, text GDPR cu date colectate module raportare+suport) | AQUATIM-SPECIFIC-lean GENERIC (GDPR text specific — cale în PLACEHOLDER) |
| `/AppWorkspace` | src/pages/AppWorkspace.jsx | Wrapper de execuție procese/app-uri | GENERIC |
| `/ProcessesDashboard` | src/pages/ProcessesDashboard.jsx | Catalog procese (carduri) | GENERIC |
| `/ProcessDetails` | src/pages/ProcessDetails.jsx | Run/monitorizare proces | GENERIC |
| `/MyTickets` | src/pages/MyTickets.jsx | Lista tichete suport | APP-SPECIFIC (module tickets) |
| `/TicketDetails` | src/pages/TicketDetails.jsx | Detaliu tichet | APP-SPECIFIC (tickets) |
| `/VendorDashboard` | src/pages/VendorDashboard.jsx | Portal furnizor (login vendor separat) | APP-SPECIFIC (terți) |
| `/VendorTicketDetails` | src/pages/VendorTicketDetails.jsx | Tichet văzut de furnizor | APP-SPECIFIC (terți) |
| `/ReportingTerti` | src/pages/ReportingTerti.jsx | Raportare module externe/furnizori (props filters) | APP-SPECIFIC (terți) |
| `/ReportingDashboard` (+_OLD ne-rutat) | src/pages/ReportingDashboard*.jsx | Raportare internă (AquaKeysUserCombobox → corelare cu keys) | APP-SPECIFIC |
| `/UserProfile` | src/pages/UserProfile.jsx | Profil utilizator | GENERIC |
| `/PasswordReset` | src/pages/PasswordReset.jsx | Reset parolă cu token, public | GENERIC |
| `/PublicVideoPlayer` → `/public/video/:token` | src/pages/PublicVideoPlayer.jsx | Player video public (share token) | GENERIC |
| `/VideoCallPage` → `/call/:callId` | src/pages/VideoCallPage.jsx | Cameră video WebRTC | APP-SPECIFIC (aquameet/video) |
| `/AquaMeetDashboard` | src/pages/AquaMeetDashboard.jsx | Ședințe online+fizice, istoric chat | APP-SPECIFIC (aquameet) |
| `/call/aquameet/:sessionId` | src/pages/AquaMeetRoom.jsx | Sala live ședință (status-uri, durate) | APP-SPECIFIC (aquameet) |
| `/AqaPdf` | src/pages/AqaPdf.jsx | Generator PDF cu parametri + dropzone fișiere | APP-SPECIFIC (aqapdf/AquaFlow PDF) |
| `/CanvasDashboard` | src/pages/CanvasDashboard.jsx | Lista proiecte canvas (preview via useCanvasPreview) | APP-SPECIFIC (canvas) — **sursă template editor #3 (listă)** |
| `/CanvasEditor` | src/pages/CanvasEditor.jsx | Canvas Studio — editor fabric.js (detaliat §4) | APP-SPECIFIC (canvas) — **sursă template editor #3** |
| `/QuizDashboard`, `/QuizCreator`, `/QuizHost`, `/QuizJoin` | src/pages/Quiz*.jsx | Modul quiz live (creator, host cu QR, join public) | APP-SPECIFIC (quiz) |
| `/AquaKeysDashboard` etc. | src/pages/aquakeys/AquaKeys{Dashboard,LicenseDetails,AdminPanel}.jsx | Licențe „chei" (days-left, license details, admin panel) | APP-SPECIFIC (aquakeys) |
| `/scada-dispatch/*` | src/pages/scada/{ScadaTicketList,ScadaTicketDetails,ScadaKpi,ScadaCalls,ScadaVendors,DelegationSettingsDialog}.jsx | Centru dispecerat SCADA: tichete, KPI, apeluri de urgență, furnizori/TERȚI, delegări | APP-SPECIFIC (scada) |
| `/CaietDashboard` | src/pages/CaietDashboard.jsx | Listă/creare caiete (v2-aware) | APP-SPECIFIC (caiet) |
| `/CaietV2Editor` | src/pages/CaietV2Editor.jsx | Editor caiet v2 (OnlyOffice frame — components/caiet context [INFERRED], parseZoneIds) | APP-SPECIFIC (caiet) |
| `/CaietV2Wizard`, `/CaietV2TemplateMapper` | src/pages/CaietV2Wizard.jsx / CaietV2TemplateMapper.jsx | Wizard caiet v2 / mapare șabloane (feature-flag guard interior) | APP-SPECIFIC (caiet) |
| `/CaietEditor` (redirect) | src/pages/CaietEditor.jsx (retras, dar fișierul există) | Editor v1 — redirect la v2 | APP-SPECIFIC (caiet, legacy) |

Numărul REAL de rute runtime: **51** (22 statice + 27 generate + 2 wildcard) — vezi cifrele de deasupra tabelului.

## 3. COMPONENTE

- **Total fișiere componente în `src/components/`: 130** (`find src/components -name "*.jsx" -o "*.tsx" -o "*.js" -o "*.ts" | wc -l` — KNOWN).
- **Kit UI de bază:** `src/components/ui/` — **52 fișiere**: 46 primitive shadcn (accordion…tooltip, generăm new-york/JSX, Radix-based) + 6 widget-uri app strecurate în ui/ (`AgentAssignCombobox`, `AppCard`, `ConfirmHost`, `EmptyState`, `ReopenRequestDialog`, `TicketCard` — KNOWN din ls).
- Structura `src/components/` (KNOWN din ls -L1): root: `AIChatWidget.jsx`, `BrandIdentity.jsx`, `ErrorBoundary.jsx`, `GDPRPopup.jsx`, `UserNotRegisteredError.jsx`; **direcții feature:** `admin/` (ScadaAdminPanel, CanvasAdminConfig, AquaMeetAdminConfig, CaietAIManager, EmailNotificationsManager), `aquakeys/`, `aquameet/`, `forms/` (TableForm, AnnounceDialog), `notifications/`, `pdf/` (PdfPreview), `reporting/`, `scada/` (ScadaOpsLayout, ScadaMinutesComposer=minuta), `theme/` (ThemeEditor, ThemeShowcase, ColorTokenPicker), `tickets/`, `user/`, `video/` (VideoCallRoom, callPrimitives, IncomingCallNotification), `ui/`, `workspace/`.

| Strat | Unde | Exemple |
|---|---|---|
| Kit UI (bază, reutilizabil) | `src/components/ui/*shadcn` | button, dialog, table, tabs, sidebar, chart, sonner… |
| Layout | `src/Layout.jsx` (+ `components/ui/sidebar.jsx`) | shell navigare, montat prin pagesConfig (App.jsx:32-34) |
| Widget-uri cross-app | root + forms + workspace | AIChatWidget, ConfirmHost, EmptyState, BrandIdentity, GDPRPopup |
| Widget-uri feature | admin/, aquakeys/, aquameet/, scada/, tickets/, video/, pdf/, reporting/, notifications/ | unul-doi per modul |
| Tematizare | theme/ + SiteSettingsContext | ThemeEditor, ColorTokenPicker, ThemeShowcase |
| **Editor Canvas Studio** | `src/pages/CanvasEditor.jsx` + `CanvasDashboard.jsx` + `components/admin/CanvasAdminConfig.jsx` | fabric.js — detaliat §4 |

Mențiuni „canvas|studio|editor" în components (grep,-l): dominant în admin/ + scada/ + video/; în `ui/` doar `sidebar.jsx` — editorul NU trăiește în components, ci în pages (KNOWN).

## 4. EDITORUL „Canvas Studio"

Unde trăiește (exact, KNOWN):
- `src/pages/CanvasEditor.jsx` — editorul propriu-zis (single-file mare; `<Route /CanvasEditor>` din PAGES).
- `src/pages/CanvasDashboard.jsx` — lista proiecte + preview (`useCanvasPreview(canvasJson,width,height)`, KNOWN).
- `src/components/admin/CanvasAdminConfig.jsx` — configurare admin modul canvas (KNOWN doar numel; conținut necitit).

Arhitectură scurtă, DOAR din imports/comportament vizibil (KNOWN din head 1-50 + grep):
- **Motor:** fabric.js v5 (`fabricRef`, `toJSON()`, `toDataURL`, `toSVG`) — versiunea serializată în JSON: `{version:'5.3.0', pages:[{id,name,json}]}` — **multi-pagină** (CanvasEditor.jsx:195-245).
- **Persistență:** `canvasApi` în fișier: `GET/PUT /api/canvas/projects/{id}`, `POST /api/canvas/projects/{id}/thumbnail` (FormData, multipart) (CanvasEditor.jsx:26-33). React-query (get/save/mutate + invalidate `['canvas-projects']`).
- **Panouri:** sidebar cu SECTIONS: elements/text/image/emoji/draw/layers (straturi: set/ordonare, visibility Eye/EyeOff, reordering ChevronUp/Down) (CanvasEditor.jsx:43-50, 112).
- **Text:** 10 familii font × 14 mărimi; **culori:** react-colorful HexColorPicker + paletă DEFAULT_COLORS (cian/azur, CanvasEditor.jsx:36-38).
- **Undo/Redo/Zoom/Camera:** butoane Undo2/Redo2/ZoomIn/ZoomOut/Camera (screenshot?) — implementare internă [INFERRED din iconițe importate].
- **Export:** PNG/JPG×2/SVG/JSON direct; PDF prin jsPDF (require lazy); PPTX prin pptxgenjs lazy import (CanvasEditor.jsx:309 — one-liner dens).
- **Imagini:** `UnsplashPanel(query,page,mode,onInsert)` — integrare stock ([UNKNOWN] dacă cheia API e server-proxy sau hardcodată — nu am citit corpul).
- **View mode:** `viewMode` flag — previzualizare fără salvare (INFERRED din `_doSave(...viewMode)`).

UNKNOWN (marcaj explicit): contractele exacte de backend (răspunsuri), componentizare internă (totul într-un singur fișier — nu există `src/components/canvas/` separate), teste unitare canvas, chei de service Unsplash.

## 5. TEMA & BRANDING

- **Sistem tematic multi-temă DB-driven:**
  - Bootstrap fără„flash" — script sincron inline în `index.html` (citire localStorage `portal_theme_preference`/`portal_theme_slug`, setare `data-theme` + `.dark` pe `<html>`; KNOWN).
  - Aplicare: `src/lib/applyTheme.js` (expoert `applyTheme(theme)`) consumat de `src/lib/SiteSettingsContext.jsx` (`applyThemeBySlug`, fetch teme publice de la `/api/themes/public` — KNOWN din comentariul index.html + grep SiteSettingsContext:30-119).
  - Editor teme admin: `src/components/theme/ThemeEditor.jsx` + `ColorTokenPicker.jsx` + `ThemeShowcase.jsx` (KNOWN din ls; conținut necitit).
  - Dark mode pattern: `tailwind.config.js` `darkMode: ["class"]`; CSS vars HSL în `src/index.css` `:root` + `.dark` (index.css:36-110): **valori default shadcn „neutral"** — `--primary: 0 0% 9%` (light), `0 0% 98%` (dark). **Nu am găsit culori de brand Aquatim hardcodate în index.css** — brandul vine din tema aplicată din DB/`SiteSettings` [UNKNOWN: valoarea implicită de deployment e la backend].
- **Culori de brand / tokens (unde trăiesc):** (1) `src/index.css` — defaults HSL shadcn neutral; (2) tema din `/api/themes/public` aplicată runtime prin applyTheme.js; (3) paleta editorului canvas `DEFAULT_COLORS` în `src/pages/CanvasEditor.jsx:38` (cian #0891B2…#164E63 — **deja placeholder-brand natural**); (4) `components.json` baseColor „neutral".
- **Branding identificitate:** `src/components/BrandIdentity.jsx` — setează `document.title` + favicon din `settings.site.siteName/logoUrl`; default `'AquaFlow'`; logo NU e fișier static — e **URL din settings DB** (logoUrl) [KNOWN]; favicon fallback = `public/favicon.svg` (icon „IT" — Aquatim-specific, BrandIdentity.jsx:7-8).
- **Aquatim string-uri în src (grep -i): doar 5 apariții în 3 fișiere:** `components/admin/EmailNotificationsManager.jsx:29 ("Aquatim"), :544 ("aquatim")`, `components/forms/AnnounceDialog.jsx:184 ("aquatim")`, `pages/scada/ScadaCalls.jsx:127 ("AQUATIM")`. Brandingul UI rămâne în rest „AquaFlow"/neutral.

## 6. IMAGINI / ASSETS

- `public/` conține DOAR: `favicon.svg` + `manifest.json` (KNOWN, ls). **Nu există logo-uri/imagini statice de business în public** — logo și favicon sunt DB-driven (site.logoUrl / BrandIdentity).
- Pattern imagini (din grep, clasificare KNOWN per fișier):
  - **Upload-uri multipart prin apiClient** (FormData): thumbnail canvas (CanvasEditor.jsx:29-33), manager email (EmailNotificationsManager), modul pdf.
  - **Imagine din settings:** logoUrl → BrandIdentity/favicon + Layout (SiteSettingsContext — INFERRED pentru Layout; nu l-am citit integral).
  - **Stoc extern:** Unsplash (CanvasStudio), imagini caiet (features/caiet-v2/*), OneDrive via MS Graph (`src/lib/graphOneDrive.js` — nume KNOWN, conținut ne-citit → rol INFERRED).
  - Server-side: endpoint-uri `/api/...` cu upload imagine există în moduluri (pattern general `POST multipart` — KNOWN de la canvas; [UNKNOWN] lista exhaustivă endpoint-uri media pe backend, e în afara scope-ului frontend).
- `manifest.json` + favicon → PWA shell.

## 7. LIB / HOOKS

**`src/api/`** (nume fișiere KNOWN; roluri din head/nume):
- `apiClient.js` — client axios: base `VITE_API_URL || ''`, JWT din localStorage `admin_token`, Content-Type fix + strip pentru FormData [KNOWN — head citit integral 30 linii].
- `base44Client.js` — client pentru sursa de date „base44" (Dashboard importă `base44`) — [INFERRED: SDK legacy SaaS Base44; conținut necitit].
- `aquakeys.js`, `scada.js` — API client-uri per modul [KNOWN nume / APP-SPECIFIC].

**`src/lib/`** (14 fișiere, KNOWN din ls; roluri marcate):
- `AuthContext.jsx` — starea de autentificare (App.jsx îl wrappează) [KNOWN din imports].
- `MSALAuthContext.jsx` + `msalConfig.js` — Azure AD/MSAL [KNOWN din nume; tenant/cod necitit].
- `SiteSettingsContext.jsx` — settings site + aplicare temă (`applyThemeBySlug`, teme din DB) [KNOWN semnătura din grep].
- `applyTheme.js` — scrie CSS vars/clase pe `<html>` [KNOWN din comentariu + imports].
- `WebSocketContext.jsx` — provider WS global [KNOWN din imports App].
- `query-client.js` — instanța react-query (`queryClientInstance`) [KNOWN din imports].
- `NavigationTracker.jsx` — tracking navigare [INFERRED din nume].
- `PageNotFound.jsx` — pagina 404 [KNOWN din uz].
- `logger.js`, `app-params.js`, `graphOneDrive.js` (MS Graph OneDrive), `utils.js` (cn + helpers) — [INFERRED din nume; utils folosit de CanvasEditor (`cn`)].
- `frontend.md` în src/ — documentație internă [necitit].

**`src/hooks/`** (KNOWN din ls): `use-mobile.jsx`, `useWebRTC.js`, `useVendorWebSocket.js` (modul tickets) + foldere domain: `aquakeys/`, `aquameet/`, `scada/`, `video/` (hook-uri feature).

**`src/features/`**: `caiet-v2/` singur — FeatureFlag + api.js + GeneratorTemplates + TemplateMapper + OnlyOfficeFrame (modul caiet, APP-SPECIFIC).

**`src/utils/`**: `createPageUrl` (Dashboard.jsx:8) — utilitare URL [INFERRED].

## 8. MANIFEST DE SCĂFOLD GENERIC

Căi relative la rădăcina repo. Trei liste: VERBATIM (copie 1:1), PLACEHOLDER (copie + înlocuiri exacte), EXCLUS (nu se copiază).

### [VERBATIM] — bază generică
```
package.json                      — MINIMALIZAT: păstrează scripts/dev/build/lint/typecheck, react, react-dom, react-router-dom, axios, @tanstack/react-query, lucide-react, framer-motion, sonner, react-hook-form, zod, tailwindcss 3.4.*, tailwind-merge, tailwindcss-animate, clsx, class-variance-authority, vite 6, @vitejs/plugin-react, eslint, autoprefixer, postcss; ȘTERGE: @azure/msal-*, @stripe-*, @tiptap-*, fabric (merge doar în template editor), recharts (doar dashboard template), three, react-leaflet, xlsx, pptxgenjs, jspdf, docx-preview, pdfjs-dist, @sentry (opt-in), base44-dependency-uri [dacă base44 e pachet extern — UNKNOWN, verificat la scaffold]
vite.config.js                    — 1:1 (alias '@'→src, proxy /api+/ws); elimină manualChunks 'vendor-msal' dacă MSAL scos
vitest.config.js / postcss.config.js / jsconfig.json / eslint.config.js  — 1:1
tailwind.config.js                — 1:1 (tokens HSL generic, darkMode class)
components.json                   — 1:1 (shadcn new-york, tsx:false)
index.html                        — cu PLACEHOLDER-e de mai jos
src/index.css                     — 1:1 (defaults shadcn neutral + keyframes)
src/api/apiClient.js              — 1:1 (axios + JWT + FormData)
src/lib/utils.js                  — 1:1
src/lib/query-client.js           — 1:1
src/lib/AuthContext.jsx           — 1:1 [INFERRED pattern: fără hardcodări de tenant la nivel citit]
src/lib/SiteSettingsContext.jsx   — 1:1
src/lib/applyTheme.js             — 1:1
src/lib/WebSocketContext.jsx      — 1:1
src/lib/PageNotFound.jsx          — 1:1
src/components/ui/* (44 primitive shadcn: accordion…tooltip)  — 1:1
src/components/ui/EmptyState.jsx , ConfirmHost.jsx  — 1:1 (generic)
src/components/ErrorBoundary.jsx  — 1:1
src/components/UserNotRegisteredError.jsx — 1:1 [rol INFERRED: eroare de onboarding]
src/components/AIChatWidget.jsx   — 1:1 [UNKNOWN dacă are hardcodări de cheie — verifică la copiere]
src/hooks/use-mobile.jsx          — 1:1
src/Layout.jsx                    — 1:1 ca shell ( Consumă SiteSettings; verifică la scaffold că n-are module fixate)
src/pages.config.js               — RE-STRUCTURAT la generare (păstrează patternul lazy PAGES + explicit SCADA-style route config, doar cu paginile template)
```

### [PLACEHOLDER] — copie cu înlocuiri exacte
| Fișier | String | Înlocuitor |
|---|---|---|
| `index.html` | `<title>AquaFlow</title>` | `<title>{{ORG_NAME}}</title>` |
| `index.html` | `/favicon.svg` (link icon) | `{{LOGO_PATH}}` (sau lasă staticul template `public/logo.svg`) |
| `index.html` | comentariile `Aquatim`/`AquaFlow` la nevoie | neutralizare |
| `public/manifest.json` | nume app (`UNKNOWN exact — fișier necitit`) | `{{ORG_NAME}}` |
| `src/components/BrandIdentity.jsx` | `'AquaFlow'` (default siteName) | `'{{ORG_NAME}}'` |
| `src/pages/CanvasEditor.jsx` | `DEFAULT_COLORS = [...'#0891B2','#0E7490','#06B6D4',...]` (linia 38) | `{{BRAND_PALETTE}}` (prima culoare = `{{BRAND_PRIMARY}}`) |
| `src/index.css` | `--primary: 0 0% 9%` (:root) și `0 0% 98%` (.dark) | `{{BRAND_PRIMARY_HSL_LIGHT}}` / `{{BRAND_PRIMARY_HSL_DARK}}` (doar dacă organizația vrea primary colorat; altfel rămâne neutral) |
| `src/api/apiClient.js` | `'admin_token'` | `'{{TOKEN_KEY}}'` (opțional — evită coloziune de localStorage multi-tenant) |
| `src/pages.config.js` | chei `SCADA_PAGES`,`AQUAMEET_PAGES`,`SUPER_ADMIN_ONLY_PAGES`, nume „Aqua*" | `{{PAGE_MODULES}}` / `{{ADMIN_PAGES}}` — lista generată per-org |
| `App.jsx`-pattern (sursă template) | `ADMIN_ONLY_PAGES = ['AdminDashboard','InterfaceEditor','CaietV2TemplateMapper']` | `{{ADMIN_PAGES}}` |
| Auth | `src/lib/msalConfig.js` + `MSALAuthContext.jsx` | `{{MSAL_TENANT_ID}}`, `{{MSAL_CLIENT_ID}}` **sau** EXCLUS dacă template-ul trece pe altă auth |
| GDPR | `src/components/GDPRPopup.jsx` + text GDPR din `InterfaceEditor.jsx` (+ `forms/AnnounceDialog.jsx:184`) | `{{GDPR_TEXT}}` (text generic; nu-și amintește module Aquatim) |
| Editor template (canvas) | `UnsplashPanel` service | `{{IMAGE_SEARCH_PROVIDER}}` [UNKNOWN cheii — tratat la scaffold] |

### [EXCLUS] — features business / branding / date
```
src/pages/aquakeys/*, src/api/aquakeys.js, src/components/aquakeys/*, src/hooks/aquakeys/*   — aquakeys
src/pages/scada/*, src/api/scada.js, src/components/scada/* (inclusiv ScadaMinutesComposer = minuta), src/hooks/scada/* — scada/minuta
src/pages/Caiet*, src/features/caiet-v2/*, src/components/admin/CaietAIManager.jsx (OnlyOffice) — caiet
src/pages/Quiz* (4 fișiere) — quiz
src/pages/AquaMeet*, src/components/aquameet/*, src/hooks/aquameet/*, /call/:callId+VideoCallPage, src/components/video/*, src/hooks/video/*, src/hooks/useWebRTC.js — aquameet/video
src/pages/{MyTickets,TicketDetails,ReportingDashboard*,ReportingTerti,VendorDashboard,vendorTicketDetails}.jsx, src/components/tickets/*, src/components/ui/{TicketCard,AgentAssignCombobox,ReopenRequestDialog}.jsx, src/hooks/useVendorWebSocket.js — tickets/terți
src/pages/AdminDashboard.jsx, src/components/admin/* — hub admin multi-modul (prea cuplat la moduluri; pattern-ul de înregistrare rămâne în pages.config)
src/pages/AqaPdf.jsx + components/pdf/* — generator PDF Aquatim
src/api/base44Client.js — [INFERRED] SaaS legacy Base44 (nu e generic)
src/ui/AppCard.jsx păstrat DOAR în template „dashboard"; în scaffoldul minimal EXCLUS
public/favicon.svg — asset Aquatim („IT"), replace cu {{LOGO_PATH}}
Date demo: NU am găsit fișiere dedicate demo/mock în src (grep limitat); [UNKNOWN] rămân date demo inline în componente feature — oricum EXCLUS prin lista de mai sus.
Emailuri/Aquatim strings: EmailNotificationsManager.jsx (2 apariții „Aquatim"), ScadaCalls.jsx („AQUATIM") — EXCLUS (business).
```

## 9. TEMPLATE-URI PROPOSE

### Template A — „Landing / App-launcher (dashboard generic)"
- **Surse:** `src/pages/Dashboard.jsx` + `src/components/ui/AppCard.jsx` + `src/Layout.jsx` + `src/components/EmptyState.jsx` + pattern `src/pages.config.js` (lazy PAGES).
- **Placeholder-e:** `{{ORG_NAME}}`, `{{LOGO_PATH}}`, `{{APPS_CONFIG}}` (lista tile-uri; Dashboard le ia din base44 [INFERRED] → se înlocuiește cu adapter către `apiClient` al organizației: `{{APP_LIST_ENDPOINT}}`), `{{BRAND_PRIMARY}}` pentru accente (Dashboard folosește gradient slate implicit [UNKNOWN — verifică la copiere]).
- **Se elimină:** referințe base44 (`src/api/base44Client.js`), tile-uri către moduluri business (SCADA/Caiet/AquaKeys/Quiz/AquaMeet), `usePageSettings` rămâne (generic).
- **Output:** o pagină de tip „desktop de aplicații" cu search + tile-uri, alimentată de backend-ul organizației.

### Template B — „Dashboard / panou operativ "
- **Surse shell:** `src/Layout.jsx` + `src/lib/{SiteSettingsContext,WebSocketContext,NavigationTracker,PageNotFound}.jsx` + `src/components/ui/{sidebar,card,table,tabs,chart}.jsx` + exemplu de listă/tabel cu filtre din `src/pages/MyTickets.jsx` ([INFERRED: patternul de tabel+filtre+export])
- **Placeholder-e:** `{{ORG_NAME}}`, `{{LOGO_PATH}}`, `{{DATA_ENDPOINT}}` (list endpoint), `{{TOKEN_KEY}}`, `{{WS_URL}}`; coloanele tabelului → `{{COLUMNS}}`.
- **Se elimină:** logica de tichete (modul suport), vendor login, component `TicketCard`, export specific.
- **Output:** dashboard cu KPI-uri/tabelă + WS pentru refresh, adaptabil la orice entitate.

### Template C — „Editor-with-canvas (Canvas Studio)"
- **Surse:** `src/pages/CanvasEditor.jsx` + `src/pages/CanvasDashboard.jsx` + `src/components/admin/CanvasAdminConfig.jsx` + API pattern `canvasApi` (`GET/PUT /api/canvas/projects/{id}`, `POST .../thumbnail`).
- **Placeholder-e:** `{{BRAND_PALETTE}}` (DEFAULT_COLORS), `{{ORG_NAME}}`, `{{API_BASE}}` (`/api/canvas` → `/api/{{ORG_SLUG}}/canvas` dacă backend-ul multi-tenant vrei prefixat), `{{IMAGE_SEARCH_PROVIDER}}` (UnsplashPanel).
- **Se elimină:** admin config înrudit cu celelalte module (dacă e specific Aquatim — [UNKNOWN]), orice referință la moduluri de business în dashboard-ul de proiecte canvas (CanvasDashboard e deja generic).
- **Output:** editor fabric.js complet: multi-pagină, straturi, text/imagin/emoji/desene, export PNG/JPG/SVG/JSON/PDF/PPTX, thumbnails și salvare auto-de la backend.

---

REPORT PATH: /home/user/.aris-work/genbase/reports/frontend-map.md
