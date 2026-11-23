/**
 * applyTheme.js — Helper pentru aplicarea dinamică a unei teme pe <html>.
 *
 * Generează un <style id="portal-theme"> în <head> cu:
 *   1. :root[data-theme="slug"] { --css-var: val; ... }
 *   2. .dark[data-theme="slug"] { --css-var: val; ... }  (dacă is_dark)
 *   3. .dark .bg-white { ... } overrides pentru clase hardcodate
 *
 * Plus:
 *   - adaugă/scoate clasa `dark` pe <html>
 *   - setează atributul `data-theme` pe <html>
 *   - salvează preferința în localStorage
 */

const THEME_STYLE_ID = 'portal-theme';
const LS_PREF_KEY = 'portal_theme_preference'; // 'light' | 'dark' | 'auto'
const LS_SLUG_KEY = 'portal_theme_slug';

/**
 * Aplică o temă pe document.
 * @param {Object} theme  - Obiectul temă cu { slug, is_dark, colors }
 * @param {Object} colors - colors = { css_vars: {...}, tailwind: {...}, gradient: {...}, shadow: '...', overrides: {...} }
 */
export function applyTheme(theme) {
  if (!theme || !theme.colors) return;

  const { colors, is_dark, slug } = theme;
  const html = document.documentElement;

  // 1. Setează data-theme și clasa dark
  html.setAttribute('data-theme', slug);
  if (is_dark) {
    html.classList.add('dark');
  } else {
    html.classList.remove('dark');
  }

  // 2. Generează CSS-ul
  let css = '';

  // 2a. Token-urile shadcn pe :root (light) și .dark (dark)
  const selector = is_dark ? `.dark[data-theme="${slug}"]` : `:root[data-theme="${slug}"]`;
  const cssVars = colors.css_vars || {};
  const varEntries = Object.entries(cssVars)
    .map(([k, v]) => `  --${k}: ${v};`)
    .join('\n');
  css += `${selector} {\n${varEntries}\n}\n`;

  // 2a-bis. Ticket form header — variabile editabile din ThemeEditor
  // Sunt stocate în colors.css_vars sub cheile 'ticket-header-bg', 'ticket-header-bg-to', etc.
  // Le emitem ca CSS vars :root[data-theme="slug"] pentru light ȘI .dark[data-theme="slug"] pentru dark
  // Valorile default din index.css asigură un look plăcut chiar fără editare
  const ticketHeaderKeys = ['ticket-header-bg', 'ticket-header-bg-to', 'ticket-header-fg', 'ticket-header-fg-muted', 'ticket-header-border'];
  const ticketHeaderEntries = ticketHeaderKeys
    .filter(k => cssVars[k])
    .map(k => `  --${k}: ${cssVars[k]};`)
    .join('\n');
  if (ticketHeaderEntries) {
    css += `${selector} {\n${ticketHeaderEntries}\n}\n`;
  }
  // Auto-preluare: dacă nu sunt setate explicit, preia din --card / --card-foreground / --border
  // Astfel header-ul urmează automat tema (card e fundalul de card, border e separatorul standard)
  const autoMap = [];
  if (!cssVars['ticket-header-bg'] && cssVars.card) autoMap.push(`  --ticket-header-bg: ${cssVars.card};`);
  if (!cssVars['ticket-header-bg-to'] && cssVars.card) autoMap.push(`  --ticket-header-bg-to: ${cssVars.card};`);
  if (!cssVars['ticket-header-fg'] && cssVars['card-foreground']) autoMap.push(`  --ticket-header-fg: ${cssVars['card-foreground']};`);
  if (!cssVars['ticket-header-fg-muted'] && cssVars['muted-foreground']) autoMap.push(`  --ticket-header-fg-muted: ${cssVars['muted-foreground']};`);
  if (!cssVars['ticket-header-border'] && cssVars.border) autoMap.push(`  --ticket-header-border: ${cssVars.border};`);
  if (autoMap.length > 0) {
    css += `${selector} {\n${autoMap.join('\n')}\n}\n`;
  }
  // Clasa .ticket-header-gradient — folosește CSS vars (editabile din ThemeEditor)
  css += `.ticket-header-gradient { background-image: linear-gradient(to right, hsl(var(--ticket-header-bg)), hsl(var(--ticket-header-bg-to))) !important; color: hsl(var(--ticket-header-fg)) !important; border-bottom: 1px solid hsl(var(--ticket-header-border, 220 13% 91%)) !important; }\n`;

  // 2b. Override-uri pentru clase Tailwind hardcodate (ex: bg-white, text-slate-900, etc.)
  // Aplică doar dacă tema e dark
  if (is_dark && colors.overrides) {
    const ov = colors.overrides;
    // Opacități Tailwind pentru care generăm automat override-uri (ex: bg-amber-50/80)
    // IMPORTANT: Tailwind transformă "bg-amber-50/80" în CSS .bg-amber-50\/80
    // (cu backslash escape pe slash). Fără escape, selectorul CSS .bg-amber-50/80
    // nu se potrivește cu clasa reală generată de Tailwind.
    const OPACITY_VARIANTS = ['/20', '/40', '/60', '/80', '/95'];
    for (const [className, value] of Object.entries(ov)) {
      // Determină ce proprietate override-uim după prefix
      if (className.startsWith('bg-')) {
        // Generăm override pentru clasa de bază (ex: bg-amber-50)
        css += `.dark .${className} { background-color: ${value} !important; }\n`;
        // Generăm și override-uri pentru variantele cu opacitate (ex: bg-amber-50/80)
        // Folosim backslash escape pe slash pentru a se potrivi cu CSS-ul generat de Tailwind
        for (const op of OPACITY_VARIANTS) {
          css += `.dark .${className}\\${op} { background-color: ${value} !important; }\n`;
        }
      } else if (className.startsWith('text-')) {
        css += `.dark .${className} { color: ${value} !important; }\n`;
      } else if (className.startsWith('border-')) {
        css += `.dark .${className} { border-color: ${value} !important; }\n`;
      }
    }

    // Override gradient fundal pagină (toate combinațiile from/via/to folosite în light)
    if (colors.gradient) {
      const g = colors.gradient;
      // Construim o singură regulă care acoperă orice combinație from-slate-50/white/slate-100
      // -> via-slate-50/white/slate-100 -> to-slate-50/white/slate-100
      css += `.dark .bg-gradient-to-br.from-slate-50,\n`;
      css += `.dark .bg-gradient-to-br.from-white,\n`;
      css += `.dark .bg-gradient-to-br.from-slate-100,\n`;
      css += `.dark .bg-gradient-to-br.via-slate-50,\n`;
      css += `.dark .bg-gradient-to-br.via-white,\n`;
      css += `.dark .bg-gradient-to-br.via-slate-100,\n`;
      css += `.dark .bg-gradient-to-br.to-slate-50,\n`;
      css += `.dark .bg-gradient-to-br.to-white,\n`;
      css += `.dark .bg-gradient-to-br.to-slate-100 {\n`;
      css += `  background-image: linear-gradient(to bottom right, ${g.from}, ${g.via}, ${g.to}) !important;\n`;
      css += `}\n`;
      // Și pentru bg-gradient-to-b (folosit în unele locuri)
      css += `.dark .bg-gradient-to-b.from-slate-50,\n`;
      css += `.dark .bg-gradient-to-b.from-white,\n`;
      css += `.dark .bg-gradient-to-b.from-slate-100,\n`;
      css += `.dark .bg-gradient-to-b.via-slate-50,\n`;
      css += `.dark .bg-gradient-to-b.via-white,\n`;
      css += `.dark .bg-gradient-to-b.via-slate-100,\n`;
      css += `.dark .bg-gradient-to-b.to-slate-50,\n`;
      css += `.dark .bg-gradient-to-b.to-white,\n`;
      css += `.dark .bg-gradient-to-b.to-slate-100 {\n`;
      css += `  background-image: linear-gradient(to bottom, ${g.from}, ${g.via}, ${g.to}) !important;\n`;
      css += `}\n`;
      // Gradient din LoginPage/PasswordReset: from-blue-50 via-white to-slate-50
      // Acoperă și to-blue-50, from-white, to-white, from-slate-50, to-slate-50, etc.
      css += `.dark .bg-gradient-to-br.from-blue-50,\n`;
      css += `.dark .bg-gradient-to-br.to-blue-50,\n`;
      css += `.dark .bg-gradient-to-br.via-blue-50,\n`;
      css += `.dark .bg-gradient-to-r.from-white,\n`;
      css += `.dark .bg-gradient-to-r.to-slate-50,\n`;
      css += `.dark .bg-gradient-to-r.to-white {\n`;
      css += `  background-image: linear-gradient(to bottom right, ${g.from}, ${g.via}, ${g.to}) !important;\n`;
      css += `}\n`;
    }

    // Override fundal de pagină bg-slate-50/bg-slate-100 (fără opacity)
    // Folosite ca page wrapper (Layout.jsx, CanvasDashboard, InterfaceEditor, etc.)
    // Folosim o culoare ușor diferită de background pentru a păstra contrastul
    // (badge-urile mici vor arăta ca accente, fundalurile de pagină vor fi dark)
    const subtleBg = `hsl(${cssVars.card || '222 47% 15%'} / 0.4)`;
    css += `.dark .bg-slate-50 { background-color: ${subtleBg} !important; }\n`;
    css += `.dark .bg-slate-100 { background-color: ${subtleBg} !important; }\n`;
    // Forțăm override-ul pentru page wrapper (min-h-screen) - fundalul trebuie să fie întunecat
    css += `.dark .min-h-screen.bg-slate-50,\n.dark .min-h-screen.bg-slate-100 { background-color: hsl(${cssVars.background || '222 47% 11%'}) !important; }\n`;

    // Override semi-transparent backgrounds (cu opacity)
    // bg-white/80, bg-white/70 etc. — header sticky + card-uri cu glassmorphism
    // Folosim sintaxa hsl(H S% L% / 0.8) pentru compatibilitate cu opacity
    const cardBg = `hsl(${cssVars.card || '222 47% 15%'} / 0.85)`;
    const sidebarBg = `hsl(${cssVars['sidebar-background'] || cssVars.background || '222 47% 11%'} / 0.85)`;
    css += `.dark .bg-white\\/80, .dark .bg-white\\/90, .dark .bg-white\\/70, .dark .bg-white\\/60 { background-color: ${sidebarBg} !important; }\n`;
    css += `.dark .bg-slate-50\\/80, .dark .bg-slate-50\\/70, .dark .bg-slate-50\\/60 { background-color: ${cardBg} !important; }\n`;
    css += `.dark .bg-slate-100\\/80, .dark .bg-slate-100\\/70 { background-color: ${cardBg} !important; }\n`;
    // Border-slate-200/70 (semi-transparent)
    css += `.dark .border-slate-200\\/70, .dark .border-slate-300\\/70 { border-color: hsl(${cssVars.border || '217 33% 27%'}) !important; }\n`;
    css += `.dark .border-slate-100\\/60, .dark .border-slate-100\\/80, .dark .border-slate-200\\/60 { border-color: hsl(${cssVars.border || '217 33% 27%'}) !important; }\n`;
    // Border-slate-* plain (fără opacity) - folosit în header-e, navbar, taburi
    // Acoperă toate variantele comune de slate din light mode
    css += `.dark .border-slate-100, .dark .border-slate-200, .dark .border-slate-300, .dark .border-slate-400, .dark .border-slate-500 { border-color: hsl(${cssVars.border || '217 33% 27%'}) !important; }\n`;

    // Override input/date/text fields cu border-slate-300 (ReportingDashboard etc.)
    // Browser-ul pune default white background pe input-uri — suprascriem
    css += `.dark input, .dark textarea, .dark select { background-color: hsl(${cssVars.card || '222 47% 15%'}) !important; color: hsl(${cssVars.foreground || '210 40% 98%'}) !important; }\n`;
    // Păstrăm butoanele și checkbox-urile cu stilul nativ
    css += `.dark input[type="checkbox"], .dark input[type="radio"] { background-color: initial !important; }\n`;
    // Card-uri bg-white rămân așa cum sunt (shadcn logic)
    // Păstrăm badge-urile de status cu culorile lor (nu suprascriem bg-blue-50 etc.)

    // Override thead + hover rows
    css += `.dark thead.bg-slate-50,\n.dark thead.bg-white { background-color: hsl(${cssVars.card || '222 47% 15%'}) !important; }\n`;
    // Forțăm card-like pentru tabele când thead are și bg-slate-50 cu alte elemente
    css += `.dark table thead.bg-slate-50 { background-color: hsl(${cssVars.card || '222 47% 15%'}) !important; }\n`;
    css += `.dark tbody tr:hover,\n.dark .hover\\:bg-slate-50:hover { background-color: hsl(${cssVars.accent || '222 47% 20%'}) !important; }\n`;
    css += `.dark .divide-slate-200 > * + * { border-color: hsl(${cssVars.border || '217 33% 27%'}) !important; }\n`;
    css += `.dark .divide-slate-100 > * + *,\n.dark .divide-slate-100\\/60 > * + *,\n.dark .divide-slate-200\\/60 > * + * { border-color: hsl(${cssVars.border || '217 33% 27%'}) !important; }\n`;

    // Scrollbar
    css += `.dark ::-webkit-scrollbar-track { background: hsl(${cssVars.background || '222 47% 11%'}); }\n`;
    css += `.dark ::-webkit-scrollbar-thumb { background: hsl(${cssVars.border || '217 33% 27%'}); border-radius: 4px; }\n`;
    css += `.dark ::-webkit-scrollbar-thumb:hover { background: hsl(${cssVars['muted-foreground'] || '215 20% 65%'}); }\n`;

    // Override hover:bg-slate-100 / hover:bg-slate-50 / hover:bg-white/10 / hover:bg-white/20
    // (nav bar buttons, menu items, etc.) - in dark mode folosim accent subtil, nu alb
    css += `.dark .hover\\:bg-slate-100:hover, .dark .hover\\:bg-slate-50:hover { background-color: hsl(${cssVars.accent || '217 33% 20%'} / 0.5) !important; }\n`;
    css += `.dark .hover\\:bg-white\\/10:hover, .dark .hover\\:bg-white\\/20:hover, .dark .hover\\:bg-white\\/5:hover { background-color: hsl(${cssVars.accent || '217 33% 20%'} / 0.4) !important; }\n`;

    // Placeholder
    css += `.dark input::placeholder, .dark textarea::placeholder { color: hsl(${cssVars['muted-foreground'] || '215 20% 65%'}); opacity: 0.6; }\n`;

    // Selection
    css += `.dark ::selection { background-color: hsl(${cssVars.primary || '199 89% 48%'}); color: hsl(${cssVars['primary-foreground'] || '210 40% 98%'}); }\n`;

    // Shadow
    if (colors.shadow) {
      css += `.dark .shadow, .dark .shadow-sm, .dark .shadow-md, .dark .shadow-lg { --tw-shadow-color: ${colors.shadow}; }\n`;
    }

    // Override gradient-uri colorate (QuizDashboard, AquaSmart, etc.)
    // Funcționează mereu în dark mode, folosește colors.gradient dacă există, altfel default dark
    const g = colors.gradient || { from: '#1e293b', via: '#1e3a5f', to: '#0f172a' };
    // QuizDashboard: from-sky-50 via-cyan-50 to-teal-50
    css += `.dark .bg-gradient-to-br.from-sky-50,\n`;
    css += `.dark .bg-gradient-to-br.from-cyan-50,\n`;
    css += `.dark .bg-gradient-to-br.from-teal-50,\n`;
    css += `.dark .bg-gradient-to-br.via-cyan-50,\n`;
    css += `.dark .bg-gradient-to-br.via-teal-50,\n`;
    css += `.dark .bg-gradient-to-br.to-teal-50,\n`;
    css += `.dark .bg-gradient-to-r.from-cyan-500,\n`;
    css += `.dark .bg-gradient-to-r.to-teal-600,\n`;
    css += `.dark .bg-gradient-to-r.from-cyan-400,\n`;
    css += `.dark .bg-gradient-to-r.to-teal-500,\n`;
    css += `.dark .bg-gradient-to-br.from-cyan-400,\n`;
    css += `.dark .bg-gradient-to-br.to-teal-500 {\n`;
    css += `  background-image: linear-gradient(to bottom right, ${g.from}, ${g.via}, ${g.to}) !important;\n`;
    css += `}\n`;

    // Blur blurat colorat (fundal decorative)
    css += `.dark .bg-cyan-200\\/40, .dark .bg-cyan-300\\/30, .dark .bg-blue-200\\/40 { background-color: hsl(${cssVars.accent || '222 47% 20%'} / 0.4) !important; }\n`;
    css += `.dark .bg-cyan-500\\/25 { background-color: hsl(${cssVars.primary || '199 89% 48%'} / 0.2) !important; }\n`;

    // Iconițe colorate (cyan-500, cyan-600)
    css += `.dark .text-cyan-500, .dark .text-cyan-600 { color: hsl(${cssVars.primary || '199 89% 48%'}) !important; }\n`;
    css += `.dark .text-cyan-700 { color: hsl(${cssVars.primary || '199 89% 48%'} / 0.9) !important; }\n`;

    // AquaSmart: bg-white, bg-cyan-100, bg-cyan-50, text-cyan-900
    css += `.dark .bg-white, .dark .bg-white\\/95, .dark .bg-white\\/90, .dark .bg-white\\/80 { background-color: hsl(${cssVars.card || '222 47% 15%'} / 0.95) !important; color: hsl(${cssVars.cardForeground || '210 40% 98%'}) !important; }\n`;
    css += `.dark .bg-cyan-50 { background-color: hsl(${cssVars.accent || '199 50% 18%'} / 0.3) !important; }\n`;
    css += `.dark .bg-cyan-100 { background-color: hsl(${cssVars.accent || '199 50% 18%'} / 0.4) !important; }\n`;
    css += `.dark .text-cyan-900, .dark .text-cyan-800, .dark .text-cyan-700, .dark .text-cyan-600 { color: hsl(${cssVars.foreground || '210 40% 98%'}) !important; }\n`;
    css += `.dark .border-cyan-100, .dark .border-cyan-200 { border-color: hsl(${cssVars.border || '217 33% 27%'}) !important; }\n`;
    css += `.dark .hover\\:bg-cyan-50:hover { background-color: hsl(${cssVars.accent || '199 50% 18%'} / 0.4) !important; }\n`;
    css += `.dark .text-cyan-100 { color: hsl(${cssVars['muted-foreground'] || '215 20% 65%'}) !important; }\n`;
    // Cyan-50 cu opacity variants
    css += `.dark .bg-cyan-50\\/50, .dark .bg-cyan-50\\/60, .dark .bg-cyan-50\\/80, .dark .bg-cyan-50\\/95 { background-color: hsl(${cssVars.accent || '199 50% 18%'} / 0.3) !important; }\n`;
    css += `.dark .bg-cyan-100\\/60, .dark .bg-cyan-100\\/95, .dark .bg-cyan-100\\/80 { background-color: hsl(${cssVars.accent || '199 50% 18%'} / 0.4) !important; }\n`;
    // Border cyan 200 variants
    css += `.dark .border-cyan-100\\/60, .dark .border-cyan-200\\/60, .dark .border-cyan-200\\/80, .dark .border-cyan-200\\/50, .dark .border-cyan-100\\/50 { border-color: hsl(${cssVars.border || '217 33% 27%'}) !important; }\n`;
    // AquaSmart Notes: bg-white/60 (search bar, etc.)
    css += `.dark .bg-white\\/60 { background-color: hsl(${cssVars.card || '222 47% 15%'} / 0.95) !important; }\n`;
    // Dashboard menu buttons hover - override transparent white
    css += `.dark .hover\\:bg-white\\/10:hover, .dark .hover\\:bg-white\\/20:hover { background-color: hsl(${cssVars.accent || '210 40% 30%'} / 0.4) !important; }\n`;
    // cyan-50 hover
    css += `.dark .hover\\:bg-cyan-50:hover { background-color: hsl(${cssVars.primary || '199 89% 48%'} / 0.2) !important; }\n`;
    // AquaSmart text colors
    css += `.dark .text-slate-900, .dark .text-slate-800, .dark .text-slate-700 { color: hsl(${cssVars.foreground || '210 40% 98%'}) !important; }\n`;
    css += `.dark .text-slate-600, .dark .text-slate-500, .dark .text-slate-400 { color: hsl(${cssVars['muted-foreground'] || '215 20% 65%'}) !important; }\n`;
    // text-gray variants
    css += `.dark .text-gray-900, .dark .text-gray-800, .dark .text-gray-700 { color: hsl(${cssVars.foreground || '210 40% 98%'}) !important; }\n`;
    css += `.dark .text-gray-600, .dark .text-gray-500, .dark .text-gray-400 { color: hsl(${cssVars['muted-foreground'] || '215 20% 65%'}) !important; }\n`;
    // text-cyan variants
    css += `.dark .text-cyan-100\\/60, .dark .text-cyan-200\\/60, .dark .text-cyan-300\\/60 { color: hsl(${cssVars['muted-foreground'] || '215 20% 65%'}) !important; }\n`;
    // AquaSmart bg-cyan variants for accents
    css += `.dark .bg-cyan-500 { background-color: hsl(${cssVars.primary || '199 89% 48%'}) !important; }\n`;
    css += `.dark .bg-cyan-600 { background-color: hsl(${cssVars.primary || '199 89% 48%'}) !important; }\n`;
    css += `.dark .hover\\:bg-cyan-600:hover { background-color: hsl(${cssVars.primary || '199 89% 48%'}) !important; }\n`;
    // Shadow overrides
    css += `.dark .shadow-cyan-900\\/10, .dark .shadow-cyan-900\\/20 { --tw-shadow-color: hsl(${cssVars.background || '222 47% 11%'} / 0.5) !important; }\n`;
    // text-cyan-50
    css += `.dark .text-cyan-50 { color: hsl(${cssVars.foreground || '210 40% 98%'}) !important; }\n`;
    // Sky colors
    css += `.dark .bg-sky-50 { background-color: hsl(${cssVars.accent || '199 50% 18%'} / 0.3) !important; }\n`;
    css += `.dark .text-sky-100 { color: hsl(${cssVars['muted-foreground'] || '215 20% 65%'}) !important; }\n`;
    // AquaSmart notes textarea
    css += `.dark input.bg-white, .dark textarea.bg-white, .dark select.bg-white { background-color: hsl(${cssVars.background || '222 47% 11%'}) !important; color: hsl(${cssVars.foreground || '210 40% 98%'}) !important; border-color: hsl(${cssVars.border || '217 33% 27%'}) !important; }\n`;
    // AquaSmart message bubbles
    css += `.dark .bg-cyan-50\\/95 { background-color: hsl(${cssVars.accent || '199 50% 18%'} / 0.5) !important; color: hsl(${cssVars.foreground || '210 40% 98%'}) !important; }\n`;
    // AquaSmart: container cu gradient from-cyan-50/80 to-teal-50/80 (tab-uri, butoane)
    // Fundalul e gradient semi-transparent, în dark mode nu se vede textul
    css += `.dark .bg-gradient-to-r.from-cyan-50\\/80,\n.dark .bg-gradient-to-r.to-teal-50\\/80,\n.dark .bg-gradient-to-r.from-cyan-50,\n.dark .bg-gradient-to-r.to-teal-50 { background-color: hsl(${cssVars.card || '222 47% 15%'} / 0.6) !important; background-image: none !important; }\n`;
    // Text-slate-300 prea slab în dark mode (butoane acțiuni note)
    css += `.dark .text-slate-300 { color: hsl(${cssVars['muted-foreground'] || '215 20% 65%'}) !important; }\n`;
    // text-slate-200 (iconițe mici)
    css += `.dark .text-slate-200 { color: hsl(${cssVars.foreground || '210 40% 98%'} / 0.8) !important; }\n`;
    // hover:text-slate-600 (textul șters la hover) - îl facem mai luminos în dark mode
    css += `.dark .hover\\:text-slate-600:hover { color: hsl(${cssVars.foreground || '210 40% 98%'}) !important; }\n`;
    css += `.dark .hover\\:text-slate-500:hover { color: hsl(${cssVars.foreground || '210 40% 98%'} / 0.9) !important; }\n`;
    // hover:bg-slate-200 (butoane acțiuni pe note)
    css += `.dark .hover\\:bg-slate-200:hover { background-color: hsl(${cssVars.accent || '217 33% 20%'} / 0.5) !important; }\n`;
    // Scrollbar pentru AquaSmart - trebuie dark chiar daca containerul e white
    css += `.dark *::-webkit-scrollbar-track { background: hsl(${cssVars.background || '222 47% 11%'}) !important; }\n`;
    css += `.dark *::-webkit-scrollbar-thumb { background: hsl(${cssVars.border || '217 33% 27%'}) !important; border-radius: 4px !important; }\n`;
    css += `.dark *::-webkit-scrollbar-thumb:hover { background: hsl(${cssVars['muted-foreground'] || '215 20% 65%'}) !important; }\n`;
  }

  // 3. Injectează / înlocuiește <style>
  let styleEl = document.getElementById(THEME_STYLE_ID);
  if (!styleEl) {
    styleEl = document.createElement('style');
    styleEl.id = THEME_STYLE_ID;
    document.head.appendChild(styleEl);
  }
  styleEl.textContent = css;
}

/**
 * Salvează preferința userului.
 * @param {'light'|'dark'|'auto'} pref
 */
export function setThemePreference(pref) {
  localStorage.setItem(LS_PREF_KEY, pref);
}

/**
 * Citește preferința userului. Default 'light'.
 */
export function getThemePreference() {
  return localStorage.getItem(LS_PREF_KEY) || 'light';
}

/**
 * Salvează slug-ul ultimei teme alese manual.
 */
export function setThemeSlug(slug) {
  localStorage.setItem(LS_SLUG_KEY, slug);
}

export function getThemeSlug() {
  return localStorage.getItem(LS_SLUG_KEY) || 'light';
}

/**
 * Resetează tema la default (șterge style + clase).
 */
export function clearTheme() {
  const html = document.documentElement;
  html.removeAttribute('data-theme');
  html.classList.remove('dark');
  const styleEl = document.getElementById(THEME_STYLE_ID);
  if (styleEl) styleEl.remove();
}

/**
 * Detectează preferința sistemului de operare.
 */
export function prefersDarkScheme() {
  return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
}