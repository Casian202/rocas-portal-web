import React, { useState, useEffect } from 'react';
import {
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
} from '@/components/ui/dropdown-menu';
import { Sun, Moon, Monitor, Check } from 'lucide-react';
import { useSiteSettings } from '@/lib/SiteSettingsContext';

// UX 2026-11-02: pe mobil (< 640px) submenu-ul „Tematică" nu încape lângă
// meniul părinte (Radix îl deschide la dreapta și iese din viewport fix
// raportat anchor). Sub ecran mic randăm opțiunile DIRECT în meniul principal
// (pattern Google/iOS mobile) — pe desktop rămâne sub-menu clasic.
function useIsSmallScreen() {
  const [small, setSmall] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth < 640 : false);
  useEffect(() => {
    const on = () => setSmall(window.innerWidth < 640);
    window.addEventListener('resize', on);
    return () => window.removeEventListener('resize', on);
  }, []);
  return small;
}

/**
 * ThemeSelector — submeniu pentru comutarea temei.
 * Se inserează în dropdown-ul userului din Layout.jsx,
 * DEASUPRA separatorului cu "Deconectare".
 *
 * Preferințele: 'light' | 'dark' | 'auto'
 * Temele sunt încărcate din /api/themes/public via SiteSettingsContext.
 */
export default function ThemeSelector() {
  const { themes, switchTheme, getCurrentThemePref } = useSiteSettings();
  const [currentPref, setCurrentPref] = useState(getCurrentThemePref());
  const isSmall = useIsSmallScreen();

  // Sync la mount
  useEffect(() => {
    setCurrentPref(getCurrentThemePref());
  }, []);

  const handleSelect = async (pref) => {
    setCurrentPref(pref);
    await switchTheme(pref);
  };

  // Determină iconița curentă
  const CurrentIcon = currentPref === 'dark' ? Moon : currentPref === 'auto' ? Monitor : Sun;

  const options = [
    { value: 'light', label: 'Light', icon: Sun },
    { value: 'dark', label: 'Dark', icon: Moon },
    { value: 'auto', label: 'Auto (sistem)', icon: Monitor },
  ];

  // Varianta mobilă: item-uri inline (etichetă "Tematică" + opțiuni dedesubt)
  if (isSmall) {
    return (
      <>
        <DropdownMenuSeparator />
        <DropdownMenuItem key="theme-current" className="cursor-default justify-between gap-2 min-h-[44px]" disabled>
          <span className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            <CurrentIcon className="w-4 h-4" /> Tematică
          </span>
        </DropdownMenuItem>
        {options.map((opt) => {
          const Icon = opt.icon;
          const isActive = currentPref === opt.value;
          return (
            <DropdownMenuItem
              key={`sm-${opt.value}`}
              onClick={() => handleSelect(opt.value)}
              className="cursor-pointer justify-between min-h-[44px] pl-8"
            >
              <div className="flex items-center">
                <Icon className="w-4 h-4 mr-2" />
                {opt.label}
              </div>
              {isActive && <Check className="w-4 h-4 text-primary" />}
            </DropdownMenuItem>
          );
        })}
      </>
    );
  }

  return (
    <>
      <DropdownMenuSeparator />
      <DropdownMenuSub>
        <DropdownMenuSubTrigger className="cursor-pointer">
          <CurrentIcon className="w-4 h-4 mr-2" />
          Tematică
        </DropdownMenuSubTrigger>
        <DropdownMenuSubContent className="w-48">
          {options.map((opt) => {
            const Icon = opt.icon;
            const isActive = currentPref === opt.value;
            return (
              <DropdownMenuItem
                key={opt.value}
                onClick={() => handleSelect(opt.value)}
                className="cursor-pointer justify-between min-h-[44px] sm:min-h-9"
              >
                <div className="flex items-center">
                  <Icon className="w-4 h-4 mr-2" />
                  {opt.label}
                </div>
                {isActive && <Check className="w-4 h-4 text-primary" />}
              </DropdownMenuItem>
            );
          })}
          {themes.length > 2 && (
            <>
              <DropdownMenuSeparator />
              <p className="px-2 py-1 text-xs text-muted-foreground font-medium">Teme custom</p>
              {themes
                .filter((t) => !t.is_builtin)
                .map((theme) => (
                  <DropdownMenuItem
                    key={theme.id}
                    onClick={() => handleSelect(theme.slug)}
                    className="cursor-pointer justify-between min-h-[44px] sm:min-h-9 text-xs sm:text-sm"
                  >
                    <div className="flex items-center">
                      {theme.is_dark ? (
                        <Moon className="w-4 h-4 mr-2" />
                      ) : (
                        <Sun className="w-4 h-4 mr-2" />
                      )}
                      {theme.name}
                    </div>
                    {currentPref === theme.slug && <Check className="w-4 h-4 text-primary" />}
                  </DropdownMenuItem>
                ))}
            </>
          )}
        </DropdownMenuSubContent>
      </DropdownMenuSub>
    </>
  );
}