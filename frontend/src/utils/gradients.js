// Map of gradient keys to CSS linear-gradient values
// Used for category colors - stored as keys in DB, rendered as inline CSS
export const GRADIENT_MAP = {
  'from-blue-500 to-indigo-600': 'linear-gradient(135deg, #3b82f6, #4f46e5)',
  'from-emerald-500 to-teal-600': 'linear-gradient(135deg, #10b981, #0d9488)',
  'from-violet-500 to-purple-600': 'linear-gradient(135deg, #8b5cf6, #9333ea)',
  'from-amber-500 to-orange-600': 'linear-gradient(135deg, #f59e0b, #ea580c)',
  'from-pink-500 to-rose-600': 'linear-gradient(135deg, #ec4899, #e11d48)',
  'from-green-500 to-emerald-600': 'linear-gradient(135deg, #22c55e, #059669)',
  'from-slate-500 to-gray-600': 'linear-gradient(135deg, #64748b, #4b5563)',
  'from-red-500 to-rose-600': 'linear-gradient(135deg, #ef4444, #e11d48)',
  'from-cyan-500 to-blue-600': 'linear-gradient(135deg, #06b6d4, #2563eb)',
  'none': 'linear-gradient(135deg, #94a3b8, #cbd5e1)', // Fara culoare - gri neutru
};

// Default gradient when nothing matches
export const DEFAULT_GRADIENT = GRADIENT_MAP['from-blue-500 to-indigo-600'];

/**
 * Convert a gradient key (stored in DB) to a CSS background style
 * @param {string} gradientKey - The gradient key from the database
 * @returns {string} CSS linear-gradient value
 */
export function getGradientCSS(gradientKey) {
  if (!gradientKey || gradientKey === 'none') {
    return GRADIENT_MAP['none'];
  }
  return GRADIENT_MAP[gradientKey] || DEFAULT_GRADIENT;
}

/**
 * Get gradient options for Select components
 */
export const GRADIENT_OPTIONS = [
  { value: 'none', label: 'Fara culoare', css: GRADIENT_MAP['none'] },
  { value: 'from-blue-500 to-indigo-600', label: 'Albastru', css: GRADIENT_MAP['from-blue-500 to-indigo-600'] },
  { value: 'from-emerald-500 to-teal-600', label: 'Verde', css: GRADIENT_MAP['from-emerald-500 to-teal-600'] },
  { value: 'from-violet-500 to-purple-600', label: 'Violet', css: GRADIENT_MAP['from-violet-500 to-purple-600'] },
  { value: 'from-amber-500 to-orange-600', label: 'Portocaliu', css: GRADIENT_MAP['from-amber-500 to-orange-600'] },
  { value: 'from-pink-500 to-rose-600', label: 'Roz', css: GRADIENT_MAP['from-pink-500 to-rose-600'] },
  { value: 'from-green-500 to-emerald-600', label: 'Verde inchis', css: GRADIENT_MAP['from-green-500 to-emerald-600'] },
  { value: 'from-slate-500 to-gray-600', label: 'Gri', css: GRADIENT_MAP['from-slate-500 to-gray-600'] },
  { value: 'from-red-500 to-rose-600', label: 'Rosu', css: GRADIENT_MAP['from-red-500 to-rose-600'] },
  { value: 'from-cyan-500 to-blue-600', label: 'Cyan', css: GRADIENT_MAP['from-cyan-500 to-blue-600'] },
];
