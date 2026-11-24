import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { applyTheme, getThemePreference, setThemePreference, getThemeSlug, setThemeSlug, prefersDarkScheme } from '@/lib/applyTheme';

const SiteSettingsContext = createContext(null);

export function SiteSettingsProvider({ children }) {
  const [settings, setSettings] = useState({
    site: {},
    pages: {},
    textOverrides: {}
  });
  const [isLoaded, setIsLoaded] = useState(false);
  const [themes, setThemes] = useState([]);
  const [activeTheme, setActiveTheme] = useState(null);

  useEffect(() => {
    loadSettings();
    // RoCas portal: NU încarcă themes (scaffold) — folosește brand fix albastru+cyan
  }, []);

  // Listener pentru preferința sistemului (când userul are 'auto')
  useEffect(() => {
    if (!window.matchMedia) return;
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const handler = () => {
      const pref = getThemePreference();
      if (pref === 'auto') {
        const slug = prefersDarkScheme() ? 'dark' : 'light';
        applyThemeBySlug(slug);
      }
    };
    mq.addEventListener('change', handler);
    return () => mq.removeEventListener('change', handler);
  }, [themes]);

  const loadSettings = async () => {
    try {
      const response = await axios.get('/api/admin/settings');
      const newSettings = response.data || { site: {}, pages: {}, textOverrides: {} };
      setSettings(newSettings);
      return newSettings;
    } catch (error) {
      console.log('Could not load site settings');
      return null;
    } finally {
      setIsLoaded(true);
    }
  };

  const refreshSettings = async () => {
    return await loadSettings();
  };

  // ── Theme management ──

  const loadThemesAndApply = async () => {
    try {
      const response = await axios.get('/api/themes/public');
      const publicThemes = response.data || [];
      setThemes(publicThemes);

      // Determină ce temă să aplicăm
      const pref = getThemePreference(); // 'light' | 'dark' | 'auto'
      let slugToApply;
      if (pref === 'auto') {
        slugToApply = prefersDarkScheme() ? 'dark' : 'light';
      } else {
        // BUG FIX 2026-10-14 („comut pe dark și nu se schimbă"): getThemeSlug()
        // ținea ULTIMUL SLUG (ex. 'light' vechi) și ÎL PUNEA PESTE preferință —
        // după refresh comutarea pierdea. Preferința decide; slug-ul e doar
        // cache al aceleiași preferințe (fallback când pref lipsește).
        slugToApply = pref;
      }
      await applyThemeBySlug(slugToApply, publicThemes);
    } catch (err) {
      console.log('Could not load themes', err);
      // Fallback: aplica light implicit
      const pref = getThemePreference();
      if (pref === 'dark' || (pref === 'auto' && prefersDarkScheme())) {
        applyTheme({ slug: 'dark', is_dark: true, colors: {} });
      }
    }
  };

  const applyThemeBySlug = async (slug, themesList = null) => {
    try {
      const resp = await axios.get(`/api/themes/${slug}/colors`);
      const theme = { slug: resp.data.slug, is_dark: resp.data.is_dark, colors: resp.data.colors };
      applyTheme(theme);
      setActiveTheme(theme);
      setThemeSlug(slug);
    } catch (err) {
      console.log(`Could not fetch theme colors for ${slug}`, err);
      // FIX 2026-10-14: la eroare pe dark NU lăsa pagina albă — aplică dark
      // cu valorile din DB (seed) — fetch direct la /api/themes/public.
      if (slug === 'dark') {
        try {
          const pub = await axios.get('/api/themes/public');
          const dark = (pub.data || []).find((t) => t.slug === 'dark');
          if (dark?.colors) {
            applyTheme({ slug: 'dark', is_dark: true, colors: dark.colors });
            setActiveTheme({ slug: 'dark', is_dark: true, colors: dark.colors });
          }
        } catch { /* aplicația rămâne pe light în cel mai rău caz */ }
      }
    }
  };

  const switchTheme = useCallback(async (pref) => {
    // pref = 'light' | 'dark' | 'auto'
    setThemePreference(pref);
    let slug;
    if (pref === 'auto') {
      slug = prefersDarkScheme() ? 'dark' : 'light';
    } else {
      slug = pref;
    }
    await applyThemeBySlug(slug);
  }, []);

  const getCurrentThemePref = () => getThemePreference();

  return (
    <SiteSettingsContext.Provider value={{ 
      settings, isLoaded, refreshSettings,
      themes, activeTheme, switchTheme, getCurrentThemePref, loadThemesAndApply
    }}>
      {children}
    </SiteSettingsContext.Provider>
  );
}

export function useSiteSettings() {
  const context = useContext(SiteSettingsContext);
  if (!context) {
    return { 
      settings: { site: {}, pages: {}, textOverrides: {} }, 
      isLoaded: true, 
      refreshSettings: () => {},
      themes: [], 
      activeTheme: null, 
      switchTheme: () => {}, 
      getCurrentThemePref: () => 'light',
      loadThemesAndApply: () => {}
    };
  }
  return context;
}

// Hook pentru a aplica setarile pe o pagina specifica
export function usePageSettings(pageId) {
  const { settings, isLoaded } = useSiteSettings();
  
  const pageSettings = settings?.pages?.[pageId] || {};
  const textOverrides = settings?.textOverrides?.[pageId] || {};
  
  // Aplica stiluri la pagina
  useEffect(() => {
    if (!isLoaded) return;

    // IMPORTANT: Curata ORICE inline style lasat de render-uri anterioare
    // (altfel dark mode e blocat de style-uri light ramase de la page precedenta)
    const main = document.querySelector('main') || document.body;
    if (main) {
      main.style.backgroundColor = '';
      main.style.backgroundImage = '';
      main.style.backgroundSize = '';
      main.style.backgroundPosition = '';
      main.style.backgroundRepeat = '';
    }

    // IMPORTANT: Nu aplica backgroundColor cand suntem in dark mode
    // (altfel inline style bate clasele .dark .bg-* din applyTheme.js)
    const isDark = document.documentElement.classList.contains('dark');

    // Aplica culoare fundal - DOAR daca nu suntem in dark mode
    if (pageSettings.backgroundColor && !isDark) {
      const mainEl = document.querySelector('main') || document.body;
      mainEl.style.backgroundColor = pageSettings.backgroundColor;
    }

    // Aplica imagine fundal - DOAR daca nu suntem in dark mode
    if (pageSettings.backgroundImage && !isDark) {
      const mainEl = document.querySelector('main') || document.body;
      mainEl.style.backgroundImage = `url(${pageSettings.backgroundImage})`;
      mainEl.style.backgroundSize = 'cover';
      mainEl.style.backgroundPosition = 'center';
      mainEl.style.backgroundRepeat = 'no-repeat';
    }

    // Aplica CSS personalizat
    if (pageSettings.customCss) {
      let styleEl = document.getElementById(`custom-css-${pageId}`);
      if (!styleEl) {
        styleEl = document.createElement('style');
        styleEl.id = `custom-css-${pageId}`;
        document.head.appendChild(styleEl);
      }
      styleEl.textContent = pageSettings.customCss;
    }

    // Cleanup la unmount - curata intotdeauna
    return () => {
      const mainEl = document.querySelector('main') || document.body;
      if (mainEl) {
        mainEl.style.backgroundColor = '';
        mainEl.style.backgroundImage = '';
        mainEl.style.backgroundSize = '';
        mainEl.style.backgroundPosition = '';
        mainEl.style.backgroundRepeat = '';
      }

      const styleEl = document.getElementById(`custom-css-${pageId}`);
      if (styleEl) {
        styleEl.remove();
      }
    };
  }, [isLoaded, pageSettings, pageId]);
  
  // Functie pentru a obtine text personalizat sau default
  const getText = (defaultText, key) => {
    // Verifica daca avem override pentru titlu/subtitlu
    // Folosim hasOwnProperty pentru a detecta chiar si string-uri goale
    if (key === 'title' && pageSettings.hasOwnProperty('title') && pageSettings.title !== undefined) {
      return pageSettings.title || defaultText;
    }
    if (key === 'subtitle' && pageSettings.hasOwnProperty('subtitle') && pageSettings.subtitle !== undefined) {
      return pageSettings.subtitle || defaultText;
    }
    return defaultText;
  };
  
  return {
    pageSettings,
    textOverrides,
    getText,
    title: pageSettings.title,
    subtitle: pageSettings.subtitle,
    backgroundColor: pageSettings.backgroundColor,
    backgroundImage: pageSettings.backgroundImage,
    isLoaded
  };
}

export default SiteSettingsContext;
