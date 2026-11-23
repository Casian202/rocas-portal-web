import { useEffect } from 'react';
import { useSiteSettings } from '@/lib/SiteSettingsContext';

/* BrandIdentity: sincronizeaza titlul/favicon cu setarile site-ului. */
export default function BrandIdentity() {
  const { settings } = useSiteSettings();

  useEffect(() => {
    const site = settings?.site || {};
    const siteName = site.siteName || '{{ORG_NAME}}';
    const iconUrl = site.logoUrl || '';

    document.title = siteName;
    if (!iconUrl) return;
    let link = document.querySelector("link[rel~='icon']");
    if (!link) {
      link = document.createElement('link');
      link.rel = 'icon';
      document.head.appendChild(link);
    }
    link.href = iconUrl;
  }, [settings?.site?.siteName, settings?.site?.logoUrl]);

  return null;
}