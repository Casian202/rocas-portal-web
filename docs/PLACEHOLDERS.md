# Placeholder-ele bazei (contract de generare)

| Placeholder | Unde | Semnificație |
|---|---|---|
| {{ORG_NAME}} | index.html, public/manifest.json, BrandIdentity.jsx, Layout.jsx, templates | Numele afișat al organizației |
| {{ORG_SLUG}} | pagini/rute/api prefixes | identifiant URL/api al organizației |
| {{LOGO_PATH}} | public/logo.svg, index.html | logo-ul organizației (SVG) |
| {{BRAND_PRIMARY}} | templates CanvasEditor DEFAULT_COLORS | culoarea primară brand (hex) |
| {{BRAND_PRIMARY_HSL_LIGHT}} / _DARK | src/index.css :root/.dark --primary | HSL light/dark al primarului |
| {{TOKEN_KEY}} | src/api/apiClient.js interceptor | cheie localStorage pentru JWT |
| {{PROFILE_ENDPOINT}} | src/lib/AuthContext.jsx | endpoint-ul „me" al backend-ului organizației |
| {{PAGE_MODULES}} / {{ADMIN_PAGES}} | src/pages.config.js, App.jsx, Layout.jsx | registru pagini & pagini admin per-org |
| {{NAV_ITEMS}} | src/Layout.jsx | push-uri navItems per-modul |
| {{APP_LIST_ENDPOINT}} / {{CATEGORIES_ENDPOINT}} / {{DATA_ENDPOINT}} | templates landing/dashboard | endpoint-uri de date ale backend-ului |
| {{DATA_CLIENT}} | templates (Dashboard, MyTickets, AppCard) | adapter către clientul de API al organizației |
| {{AI_BASE_URL}} / {{AI_MODEL}} | (în construcție, backend AI service + AIChatWidget) | configurație provider AI |
| {{WS_URL}} | src/lib/WebSocketContext.jsx | server websocket |
| {{IMAGE_SEARCH_PROVIDER}} | templates/editor-with-canvas (CanvasEditor) | provider căutare imagini |
| {{EDITOR_ROUTES}} | Layout.jsx, AIChatWidget.jsx | rutele „full-screen" ale editorului |
| {{NOTIFICATION_BELL}} | src/Layout.jsx | re-activare clopoțel (pattern în templates/_reference) |
| {{GDPR_TEXT}} | (viitor: GDPRPopup la nevoie) | textul GDPR al organizației |

Reguli: placeholder-ele se înlocuiesc la GENERAREA unui site nou; oricare string business
(aquatim/aquaflow/aquakeys/scada/caiet/aquameet/tickets/quiz/base44) NU trebuie să apară
în codul generat — scan-ul `scripts/verify_base.py` va respingă livrarea.

---

## Registru automat (scan din cod, 73 apariții)

| **ADMIN_PAGES** ×1 | | **APP_NAME** ×3 | | **APP_SLUG** ×1 | | **AUTO_TICKET_MODELS** ×1 | | **DATA_ENDPOINT** ×2 | | **EDITOR_ROUTES** ×2 | | **IMAGE_SEARCH** ×4 | | **INTEGRATION_APP_DIR** ×1 | | **INTEGRATION_APP_URL** ×1 | | **LIST_ITEMS** ×1 | | **MODULE_ALT** ×4 | | **MODULE_DOCS** ×18 | | **MODULE_DOCS_CONTEXT** ×1 | | **MODULE_MANAGER_ROLE** ×1 | | **MODULE_SLUG** ×2 | | **NAV_ITEMS** ×1 | | **NOTIFICATION_BELL** ×1 | | **ORG_NAME** ×10 | | **ORG_SLUG** ×2 | | **PAGE_MODULES** ×2 | | **PERIODIC_TASKS** ×1 | | **PROFILE_ENDPOINT** ×2 | | **PROFILE_LOGIN_ENDPOINT** ×2 | | **PROFILE_ME_ENDPOINT** ×1 | | **ROUTES** ×1 | | **TOKEN_KEY** ×6 | | **USER_CACHE_KEY** ×1 |

Cea mai rapidă referință: `grep -roh '{{[A-Z_0-9]*}}' frontend backend | sort | uniq -c | sort -rn`
