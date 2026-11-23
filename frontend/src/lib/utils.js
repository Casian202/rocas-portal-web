import { clsx } from "clsx"
import { twMerge } from "tailwind-merge"
import { formatInTimeZone, toZonedTime } from 'date-fns-tz'
import { format } from 'date-fns'
import { ro } from 'date-fns/locale'

export function cn(...inputs) {
  return twMerge(clsx(inputs))
}

/**
 * Parseaza o data ISO de la backend (care e in UTC dar fara indicator Z)
 * si returneaza un obiect Date corect
 * @param {string} dateString - Data in format ISO
 * @returns {Date} - Obiect Date
 */
export function parseUTCDate(dateString) {
  if (!dateString) return null;
  // Daca data nu are indicator de timezone, adaugam Z pentru a indica UTC
  const isoString = dateString.endsWith('Z') || dateString.includes('+') || dateString.includes('-', 10) 
    ? dateString 
    : dateString + 'Z';
  return new Date(isoString);
}

/**
 * Formateaza o data din backend pentru afisare in timezone-ul Romaniei
 * @param {string|Date} date - Data de formatat
 * @param {string} formatStr - Formatul dorit (default: 'dd MMM yyyy, HH:mm')
 * @param {object} options - Optiuni (locale, etc.)
 * @returns {string} - Data formatata
 */
export function formatRoDate(date, formatStr = 'dd MMM yyyy, HH:mm', options = {}) {
  if (!date) return '';
  
  const dateObj = typeof date === 'string' ? parseUTCDate(date) : date;
  if (!dateObj || isNaN(dateObj.getTime())) return '';
  
  return formatInTimeZone(dateObj, 'Europe/Bucharest', formatStr, { locale: ro, ...options });
}

/**
 * Formateaza doar ora pentru timezone-ul Romaniei
 * @param {string|Date} date - Data de formatat
 * @returns {string} - Ora formatata
 */
export function formatRoTime(date) {
  return formatRoDate(date, 'HH:mm');
}

/**
 * Formateaza data scurta pentru Romania
 * @param {string|Date} date - Data de formatat
 * @returns {string} - Data formatata
 */
export function formatRoDateShort(date) {
  return formatRoDate(date, 'dd MMM yyyy');
}

/**
 * Formateaza data completa cu ora pentru Romania
 * @param {string|Date} date - Data de formatat
 * @returns {string} - Data formatata
 */
export function formatRoDateTime(date) {
  return formatRoDate(date, 'dd MMMM yyyy, HH:mm');
}

export const isIframe = window.self !== window.top;
