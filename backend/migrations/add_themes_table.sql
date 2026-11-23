-- seed rows eliminate la generarea bazei (placeholder)
-- Migration: Add themes table for light/dark/custom theme system
-- Date: 2026-07-06
-- Depends on: pgcrypto extension for gen_random_uuid (or use uuid_generate_v4)

-- Ensure uuid extension is available
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE IF NOT EXISTS themes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug VARCHAR(50) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    is_builtin BOOLEAN DEFAULT false,
    is_active BOOLEAN DEFAULT true,
    is_dark BOOLEAN DEFAULT false,
    colors JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_by VARCHAR(255),
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    parent_theme_id UUID REFERENCES themes(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_themes_active ON themes(is_active);
CREATE INDEX IF NOT EXISTS idx_themes_slug ON themes(slug);

-- Insert default LIGHT theme if not exists
INSERT INTO themes (slug, name, description, is_builtin, is_active, is_dark, colors, created_by)
SELECT 'light', 'Light (Default)', 'Tema luminoasa implicita', true, true, false,
'{
  "css_vars": {
    "background": "0 0% 100%",
    "foreground": "0 0% 3.9%",
    "card": "0 0% 100%",
    "card-foreground": "0 0% 3.9%",
    "popover": "0 0% 100%",
    "popover-foreground": "0 0% 3.9%",
    "primary": "0 0% 9%",
    "primary-foreground": "0 0% 98%",
    "secondary": "0 0% 96.1%",
    "secondary-foreground": "0 0% 9%",
    "muted": "0 0% 96.1%",
    "muted-foreground": "0 0% 45.1%",
    "accent": "0 0% 96.1%",
    "accent-foreground": "0 0% 9%",
    "destructive": "0 84.2% 60.2%",
    "destructive-foreground": "0 0% 98%",
    "border": "0 0% 89.8%",
    "input": "0 0% 89.8%",
    "ring": "0 0% 3.9%",
    "chart-1": "12 76% 61%",
    "chart-2": "173 58% 39%",
    "chart-3": "197 37% 24%",
    "chart-4": "43 74% 66%",
    "chart-5": "27 87% 67%",
    "sidebar-background": "0 0% 98%",
    "sidebar-foreground": "240 5.3% 26.1%",
    "sidebar-primary": "240 5.9% 10%",
    "sidebar-primary-foreground": "0 0% 98%",
    "sidebar-accent": "240 4.8% 95.9%",
    "sidebar-accent-foreground": "240 5.9% 10%",
    "sidebar-border": "220 13% 91%",
    "sidebar-ring": "217.2 91.2% 59.8%"
  },
  "tailwind": {
    "slate": {
      "50": "#f8fafc", "100": "#f1f5f9", "200": "#e2e8f0", "300": "#cbd5e1",
      "400": "#94a3b8", "500": "#64748b", "600": "#475569", "700": "#334155",
      "800": "#1e293b", "900": "#0f172a"
    },
    "blue": {
      "50": "#eff6ff", "100": "#dbeafe", "200": "#bfdbfe", "300": "#93c5fd",
      "400": "#60a5fa", "500": "#3b82f6", "600": "#2563eb", "700": "#1d4ed8",
      "800": "#1e40af", "900": "#1e3a8a", "950": "#172554"
    },
    "emerald": {
      "50": "#ecfdf5", "100": "#d1fae5", "500": "#10b981", "600": "#059669",
      "700": "#047857", "950": "#022c22"
    },
    "red": {
      "50": "#fef2f2", "100": "#fee2e2", "500": "#ef4444", "600": "#dc2626",
      "700": "#b91c1c", "950": "#450a0a"
    },
    "amber": {
      "50": "#fffbeb", "100": "#fef3c7", "500": "#f59e0b", "600": "#d97706",
      "700": "#b45309", "950": "#451a03"
    },
    "yellow": {
      "50": "#fefce8", "100": "#fef9c3", "700": "#a16207", "950": "#422006"
    },
    "cyan": {
      "50": "#ecfeff", "100": "#cffafe", "600": "#0891b2", "950": "#083344"
    }
  },
  "gradient": {
    "from": "#f8fafc", "via": "#ffffff", "to": "#f1f5f9"
  },
  "shadow": "rgba(0, 0, 0, 0.1)"
}'::jsonb,
'digitalizare@portal.com'
WHERE NOT EXISTS (SELECT 1 FROM themes WHERE slug = 'light');

-- Insert default DARK theme if not exists
INSERT INTO themes (slug, name, description, is_builtin, is_active, is_dark, colors, created_by)
SELECT 'dark', 'Dark (Network Analytics)', 'Tema intunecata cu paleta Deep Navy + Electric Blue', true, true, true,
'{
  "css_vars": {
    "background": "222 47% 11%",
    "foreground": "210 40% 98%",
    "card": "222 47% 15%",
    "card-foreground": "210 40% 98%",
    "popover": "222 47% 15%",
    "popover-foreground": "210 40% 98%",
    "primary": "199 89% 48%",
    "primary-foreground": "210 40% 98%",
    "secondary": "222 47% 20%",
    "secondary-foreground": "210 40% 98%",
    "muted": "222 47% 20%",
    "muted-foreground": "215 20% 65%",
    "accent": "222 47% 20%",
    "accent-foreground": "210 40% 98%",
    "destructive": "0 84% 60%",
    "destructive-foreground": "210 40% 98%",
    "border": "217 33% 27%",
    "input": "217 33% 27%",
    "ring": "199 89% 48%",
    "chart-1": "199 89% 48%",
    "chart-2": "142 71% 45%",
    "chart-3": "30 80% 55%",
    "chart-4": "280 65% 60%",
    "chart-5": "340 75% 55%",
    "sidebar-background": "222 47% 9%",
    "sidebar-foreground": "210 40% 98%",
    "sidebar-primary": "199 89% 48%",
    "sidebar-primary-foreground": "210 40% 98%",
    "sidebar-accent": "222 47% 20%",
    "sidebar-accent-foreground": "210 40% 98%",
    "sidebar-border": "217 33% 27%",
    "sidebar-ring": "199 89% 48%"
  },
  "tailwind": {
    "slate": {
      "50": "#1a2332", "100": "#1e293b", "200": "#273449", "300": "#334155",
      "400": "#475569", "500": "#64748b", "600": "#94a3b8", "700": "#cbd5e1",
      "800": "#e2e8f0", "900": "#f1f5f9"
    },
    "blue": {
      "50": "#172554", "100": "#1e3a8a", "200": "#1e40af", "300": "#1d4ed8",
      "400": "#60a5fa", "500": "#3b82f6", "600": "#2563eb", "700": "#1d4ed8",
      "800": "#1e40af", "900": "#1e3a8a", "950": "#172554"
    },
    "emerald": {
      "50": "#022c22", "100": "#064e3b", "500": "#10b981", "600": "#059669",
      "700": "#047857", "950": "#022c22"
    },
    "red": {
      "50": "#450a0a", "100": "#7f1d1d", "500": "#ef4444", "600": "#dc2626",
      "700": "#b91c1c", "950": "#450a0a"
    },
    "amber": {
      "50": "#451a03", "100": "#78350f", "500": "#f59e0b", "600": "#d97706",
      "700": "#b45309", "950": "#451a03"
    },
    "yellow": {
      "50": "#422006", "100": "#713f12", "700": "#a16207", "950": "#422006"
    },
    "cyan": {
      "50": "#083344", "100": "#155e75", "600": "#0891b2", "950": "#083344"
    }
  },
  "gradient": {
    "from": "#0f172a", "via": "#151e32", "to": "#0b1120"
  },
  "shadow": "rgba(0, 0, 0, 0.4)",
  "overrides": {
    "bg-white": "var(--card)",
    "bg-slate-50": "var(--card)",
    "bg-slate-100": "var(--card)",
    "bg-slate-200": "var(--secondary)",
    "text-slate-900": "var(--foreground)",
    "text-slate-800": "var(--foreground)",
    "text-slate-700": "var(--muted-foreground)",
    "text-slate-600": "var(--muted-foreground)",
    "text-slate-500": "var(--muted-foreground)",
    "text-slate-400": "var(--muted-foreground)",
    "text-slate-300": "var(--muted-foreground)",
    "border-slate-200": "var(--border)",
    "border-slate-300": "var(--border)",
    "border-slate-400": "var(--border)",
    "border-slate-500": "var(--border)",
    "bg-blue-50": "rgb(23 37 84 / 0.4)",
    "text-blue-700": "#60a5fa",
    "border-blue-200": "rgb(30 58 138 / 0.5)",
    "bg-emerald-50": "rgb(2 44 34 / 0.4)",
    "bg-green-50": "rgb(2 44 34 / 0.4)",
    "text-emerald-700": "#34d399",
    "text-green-700": "#34d399",
    "bg-amber-50": "rgb(45 34 3 / 0.4)",
    "bg-yellow-50": "rgb(45 34 3 / 0.4)",
    "text-amber-700": "#fbbf24",
    "text-yellow-700": "#fbbf24",
    "bg-red-50": "rgb(45 5 5 / 0.4)",
    "text-red-700": "#f87171"
  }
}'::jsonb,
'digitalizare@portal.com'
WHERE NOT EXISTS (SELECT 1 FROM themes WHERE slug = 'dark');