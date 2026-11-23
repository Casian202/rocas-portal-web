// MSAL Configuration pentru Azure AD / Entra ID

// Determina redirect URI corect bazat pe mediu
const getRedirectUri = () => {
  // Daca este setat explicit in env, foloseste-l
  if (import.meta.env.VITE_REDIRECT_URI) {
    return import.meta.env.VITE_REDIRECT_URI;
  }
  // Altfel foloseste origin-ul curent (functioneaza pentru orice port)
  return window.location.origin;
};

// Determina authority bazat pe configuratie
// - "consumers" = doar conturi personale Microsoft (@outlook.com, @hotmail.com, etc.)
// - "organizations" = doar conturi de organizatie (Azure AD)
// - "{tenant-id}" = un tenant specific
// - "common" = toate tipurile (necesita configurare "All" in Azure Portal)
const getAuthority = () => {
  const tenantId = import.meta.env.VITE_AZURE_TENANT_ID;
  const audienceType = import.meta.env.VITE_AZURE_AUDIENCE || 'consumers';
  
  // Daca audienceType este explicit setat
  if (audienceType === 'consumers') {
    return 'https://login.microsoftonline.com/consumers';
  }
  if (audienceType === 'organizations') {
    return 'https://login.microsoftonline.com/organizations';
  }
  if (audienceType === 'common') {
    return 'https://login.microsoftonline.com/common';
  }
  
  // Daca avem tenant ID si audienceType este 'tenant'
  if (tenantId && audienceType === 'tenant') {
    return `https://login.microsoftonline.com/${tenantId}`;
  }
  
  // Default: consumers pentru conturi personale
  return 'https://login.microsoftonline.com/consumers';
};

export const msalConfig = {
  auth: {
    clientId: import.meta.env.VITE_AZURE_CLIENT_ID || 'your-client-id',
    authority: getAuthority(),
    redirectUri: getRedirectUri(),
    postLogoutRedirectUri: getRedirectUri(),
    navigateToLoginRequestUrl: true, // Navigheaza inapoi la URL-ul original dupa login
  },
  cache: {
    cacheLocation: 'localStorage', // Folosim localStorage pentru persistenta
    storeAuthStateInCookie: true, // Ajuta cu IE11/Edge si cu redirect flows
  },
  system: {
    loggerOptions: {
      loggerCallback: (level, message, containsPii) => {
        if (containsPii) return;
        switch (level) {
          case 0: console.error('MSAL:', message); break;
          case 1: console.warn('MSAL:', message); break;
          case 2: console.info('MSAL:', message); break;
          case 3: console.debug('MSAL:', message); break;
        }
      },
      logLevel: 2, // Info level
    },
  },
};

// Scopes pentru autentificare
export const loginRequest = {
  scopes: ['User.Read', 'email', 'profile', 'openid'],
};

// Scopes for OneDrive / Graph API file operations (Word Online integration)
export const graphFilesRequest = {
  scopes: ['Files.ReadWrite', 'User.Read'],
};

// Graph API endpoint
export const graphConfig = {
  graphMeEndpoint: 'https://graph.microsoft.com/v1.0/me',
};
