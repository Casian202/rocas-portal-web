import React, { createContext, useState, useContext, useEffect, useCallback } from 'react';
import { useMsal, useIsAuthenticated } from '@azure/msal-react';
import { loginRequest } from './msalConfig';
import axios from 'axios';
import apiClient from '@/api/apiClient';

/**
 * SECURITY WARNING: Token Storage Vulnerability
 *
 * This context stores authentication tokens in localStorage, which is vulnerable to
 * Cross-Site Scripting (XSS) attacks. Any malicious JavaScript running on the page
 * can access localStorage and steal authentication tokens.
 *
 * IDEAL SOLUTION: Use httpOnly cookies for token storage. HttpOnly cookies cannot
 * be accessed by JavaScript, making them immune to XSS token theft.
 *
 * CURRENT IMPLEMENTATION RISKS:
 * - Tokens in localStorage are accessible via document.cookie or localStorage API
 * - XSS vulnerabilities in any third-party library or user-generated content could
 *   lead to token theft
 * - Browser extensions with malicious intent could access localStorage
 *
 * MITIGATION REQUIREMENTS:
 * - Ensure all user-generated content is properly sanitized
 * - Use Content Security Policy (CSP) headers to restrict script sources
 * - Keep all dependencies updated to prevent known XSS vulnerabilities
 * - Consider implementing token rotation/refresh mechanisms
 * - Consider migrating to httpOnly cookies when possible
 *
 * @see https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Serverside_Cheat_Sheet.html
 */

const AuthContext = createContext();

export const AuthProvider = ({ children }) => {
  const { instance, accounts } = useMsal();
  const msalAuthenticated = useIsAuthenticated();
  const [user, setUser] = useState(null);
  const [isLoadingAuth, setIsLoadingAuth] = useState(true);
  const [isLoadingPublicSettings] = useState(false);
  const [authError, setAuthError] = useState(null);
  const [appPublicSettings] = useState(null);
  const [isRefreshing, setIsRefreshing] = useState(false);

  // Helper: check if a JWT token is expired
  const isTokenExpired = (token) => {
    try {
      const payload = JSON.parse(atob(token.split('.')[1]));
      return payload.exp ? payload.exp * 1000 < Date.now() : false;
    } catch {
      return true; // treat undecodable token as expired
    }
  };

  // User is authenticated only if MSAL says so AND we have user data OR if admin token exists
  const storedToken = localStorage.getItem('admin_token');
  const isAuthenticated = (msalAuthenticated && user !== null) || (storedToken && !isTokenExpired(storedToken) && user !== null);

  useEffect(() => {
    const checkAuth = async () => {
      // If we just logged out locally, don't auto-login
      // User needs to click login button to re-authenticate
      if (localStorage.getItem('app_logout')) {
        setIsLoadingAuth(false);
        return;
      }

      // Check for admin token first
      // RoCas portal: sesiunea locală (rocas_token/rocas_user) este echivalentă cu sesiunea admin-locală.
      const adminToken = localStorage.getItem('admin_token') || localStorage.getItem('rocas_token');
      const adminUser = localStorage.getItem('admin_user') || localStorage.getItem('rocas_user');

      // Wait for MSAL to initialize and handle redirect
      try {
        await instance.initialize();
        // Asteapta procesarea redirect-ului (daca exista)
        const redirectResponse = await instance.handleRedirectPromise();
        if (redirectResponse) {
          console.log('Redirect response received in AuthContext:', redirectResponse);
          instance.setActiveAccount(redirectResponse.account);
          // Clear any previous app_logout flag on successful redirect
          localStorage.removeItem('app_logout');
        }
      } catch (e) {
        console.log('MSAL init/redirect:', e.message);
      }

      // Verifica din nou conturile dupa handleRedirectPromise
      const currentAccounts = instance.getAllAccounts();
      const activeAccount = instance.getActiveAccount();

      if (activeAccount || (currentAccounts && currentAccounts.length > 0)) {
        const account = activeAccount || currentAccounts[0];
        if (!activeAccount) {
          instance.setActiveAccount(account);
        }

        // Daca avem deja user in localStorage, il folosim imediat pentru a nu bloca UI-ul
        // Dar facem refresh la datele din Graph API in fundal
        if (adminToken && adminUser) {
          try {
            const cachedUser = JSON.parse(adminUser);
            // If token is expired, skip cache and force fresh token acquisition
            if (isTokenExpired(adminToken)) {
              console.warn('[Auth] Cached token is expired, acquiring fresh token...');
              localStorage.removeItem('admin_token');
              acquireTokenAndFetchUser();
              return;
            }
            setUser(cachedUser);
            setIsLoadingAuth(false);
            // Refresh datele din Graph API in fundal
            refreshUserDataFromEntra(account, cachedUser);
            return;
          } catch (e) {
            localStorage.removeItem('admin_token');
            localStorage.removeItem('admin_user');
          }
        }

        // Daca nu avem user in localStorage, facem login complet
        acquireTokenAndFetchUser();
      } else {
        // No MSAL account - check if we have admin token (for non-Entra admin login)
        if (adminToken && adminUser) {
          try {
            // If token is expired, clear and redirect to login
            if (isTokenExpired(adminToken)) {
              console.warn('[Auth] Local admin token is expired, clearing session...');
              localStorage.removeItem('admin_token');
              localStorage.removeItem('admin_user');
              setIsLoadingAuth(false);
              if (window.location.pathname !== '/LoginPage' &&
                  window.location.pathname !== '/' && // landing public (rocas-landing) &&
                !window.location.pathname.endsWith('.html') && !window.location.pathname.startsWith('/public/') &&
                  !window.location.pathname.startsWith('/terti') &&
                  !window.location.pathname.startsWith('/reset-password/')) {
                window.location.href = '/LoginPage';
              }
              return;
            }
            setUser(JSON.parse(adminUser));
            setIsLoadingAuth(false);
            return;
          } catch (e) {
            localStorage.removeItem('admin_token');
            localStorage.removeItem('admin_user');
          }
        }

        setIsLoadingAuth(false);
        // Not authenticated - redirect to login (except public/vendor/reset routes)
        if (!adminToken &&
            window.location.pathname !== '/LoginPage' &&
            window.location.pathname !== '/' && // landing public ({{PUBLIC_ROUTES: pagini publice adiționale per-org}})
            !window.location.pathname.endsWith('.html') && !window.location.pathname.startsWith('/public/') &&
            !window.location.pathname.startsWith('/terti') &&
            !window.location.pathname.startsWith('/reset-password/')) {
          console.log('Not authenticated, redirecting to LoginPage');
          window.location.href = '/LoginPage';
        }
      }
    };

    checkAuth();
  }, []);

  const refreshUserDataFromEntra = async (account, cachedUser) => {
    if (isRefreshing) return;
    setIsRefreshing(true);
    try {
      console.log('Refreshing user data from Entra ID...');

      // Get Azure AD token
      const response = await instance.acquireTokenSilent({
        ...loginRequest,
        account: account,
      });

      // Fetch profile from Microsoft Graph API
      // Use $select to explicitly request department (not returned by default)
      let graphProfile = {};
      try {
        const graphResponse = await axios.get('https://graph.microsoft.com/v1.0/me?$select=displayName,department,jobTitle,givenName,surname,mail,userPrincipalName', {
          headers: { Authorization: `Bearer ${response.accessToken}` }
        });
        graphProfile = graphResponse.data;
        console.log('Graph profile (refresh):', graphProfile);
      } catch (graphErr) {
        console.warn('Could not fetch Graph profile during refresh:', graphErr.message);
        return;
      }

      // Check if any data changed
      const newName = graphProfile.displayName || null;
      const newDepartment = graphProfile.department || null;
      const newJobTitle = graphProfile.jobTitle || null;

      const hasChanges =
        (newName && newName !== cachedUser.full_name) ||
        (newDepartment && newDepartment !== cachedUser.department) ||
        (newJobTitle && newJobTitle !== cachedUser.job_title);

      if (hasChanges) {
        console.log('User data changed, updating...');

        // CRIT-1 fix: only azure_token, no body fields.
        // Send id_token (JWT) — never the access token, which on the
        // `consumers` authority is sometimes opaque and cannot be
        // validated locally.
        const backendResponse = await axios.post('/api/auth/entra-login', {
          azure_token: response.idToken || response.accessToken,
        });

        // Update localStorage and state
        localStorage.setItem('admin_token', backendResponse.data.access_token);
        localStorage.setItem('admin_user', JSON.stringify(backendResponse.data.user));
        setUser(backendResponse.data.user);

        console.log('User data updated from Entra ID');
      } else {
        console.log('User data is up to date');
      }
    } catch (err) {
      console.warn('Failed to refresh user data from Entra ID:', err.message);
    } finally {
      setIsRefreshing(false);
    }
  };

  const acquireTokenAndFetchUser = async () => {
    try {
      setIsLoadingAuth(true);
      
      // Obtine contul activ (cel setat dupa redirect)
      const activeAccount = instance.getActiveAccount();
      if (!activeAccount) {
        console.error('No active account found');
        setIsLoadingAuth(false);
        return;
      }

      console.log('Acquiring token for account:', activeAccount.username);
      
      // Get Azure AD token
      const response = await instance.acquireTokenSilent({
        ...loginRequest,
        account: activeAccount,
      });

      console.log('Token acquired, fetching profile from Microsoft Graph...');

      // Fetch full profile from Microsoft Graph API to get department, jobTitle, etc.
      // Use $select to explicitly request department (not returned by default)
      let graphProfile = {};
      try {
        const graphResponse = await axios.get('https://graph.microsoft.com/v1.0/me?$select=displayName,department,jobTitle,givenName,surname,mail,userPrincipalName', {
          headers: { Authorization: `Bearer ${response.accessToken}` }
        });
        graphProfile = graphResponse.data;
        console.log('Graph profile:', graphProfile);
      } catch (graphErr) {
        console.warn('Could not fetch Graph profile, using token claims:', graphErr.message);
      }

      // Send ONLY the Azure token — backend derives email/name/department/job_title
      // from the validated claims (CRIT-1 fix). Was previously sending multiple
      // body fields which made endpoint forgeable.
      // Send id_token (JWT) — never the access token, which on the
      // `consumers` authority is sometimes opaque and cannot be
      // validated locally.
      const backendResponse = await axios.post('/api/auth/entra-login', {
        azure_token: response.idToken || response.accessToken,
      });

      console.log('Backend response:', backendResponse.data);

      // Salveaza token-ul si userul in localStorage
      localStorage.setItem('admin_token', backendResponse.data.access_token);
      localStorage.setItem('admin_user', JSON.stringify(backendResponse.data.user));

      setUser(backendResponse.data.user);
      setAuthError(null);
      
      // Redirect la Dashboard
      console.log('Login successful, redirecting to Dashboard...');
      window.location.href = '/Dashboard';
    } catch (err) {
      console.error('Token acquisition error:', err);
      setAuthError({ type: 'auth_error', message: err.message });
    } finally {
      setIsLoadingAuth(false);
    }
  };

  const logout = async () => {
    try {
      console.log('Logging out...');

      // Curata datele locale ale aplicatiei
      localStorage.removeItem('admin_token');
      localStorage.removeItem('admin_user');
      setUser(null);

      // Set flag to indicate local logout - use localStorage so it persists across refresh
      // This prevents auto-login on next visit until user explicitly clicks login
      localStorage.setItem('app_logout', 'true');

      // Also clear MSAL cache to prevent auto-login
      const accounts = instance.getAllAccounts();
      if (accounts.length > 0) {
        try {
          await instance.logoutRedirect({
            postLogoutRedirectUri: '/LoginPage',
            account: accounts[0]
          });
          return; // logoutRedirect will handle the redirect
        } catch (e) {
          console.log('MSAL logout failed, doing local cleanup:', e.message);
        }
      }

      // Redirect la login (fallback if MSAL logout didn't redirect)
      window.location.href = '/LoginPage';
    } catch (err) {
      console.error('Logout error:', err);
      // Force redirect even if error
      setUser(null);
      localStorage.removeItem('admin_token');
      localStorage.removeItem('admin_user');
      window.location.href = '/LoginPage';
    }
  };

  const navigateToLogin = () => {
    console.log('Navigate to login');
    window.location.href = '/LoginPage';
  };

  // Profile cache — profilul e cache-uit în localStorage și rolurile
  // (ex. is_license_manager) se pot schimba din Admin — expunem o funcție de
  // refresh ca WebSocketContext să poată redescărca profilul la eveniment propriu.
  const refreshUserFromBackend = useCallback(async () => {
    try {
      const res = await apiClient.get('/api/rocas/auth/me');
      const fresh = res.data;
      if (!fresh?.email) return;
      // Merge, nu overwrite: /me întoarce doar 6 câmpuri (email, roluri, etc.).
      // Păstrăm restul obiectului (id, department, job_title, ...) — altfel
      // aceste câmpuri devin undefined până la F5 și strică URL-uri de claim,
      // dependențe de modul, lock-uri pe celule formulare etc.
      const prev = (() => {
        try {
          return JSON.parse(localStorage.getItem('admin_user') || '{}');
        } catch { return {}; }
      })();
      const merged = { ...prev, ...fresh };
      localStorage.setItem('admin_user', JSON.stringify(merged));
      setUser(merged);
      console.log('[Auth] User profile refreshed from /api/rocas/auth/me');
    } catch (err) {
      console.warn('[Auth] Could not refresh user profile:', err?.message);
    }
  }, []);

  const checkAppState = () => {
    // No-op for MSAL flow
  };

  // Auto-refresh: when token is within 5min of expiry, silently re-acquire.
  // Guarded so concurrent timers / strict-mode effects can't fire multiple
  // parallel refreshes (rate limit AUTH = 5/min).
  const silentRefreshInFlight = React.useRef(false);
  const lastSilentRefreshAttempt = React.useRef(0);

  useEffect(() => {
    const refreshIfNeeded = async () => {
      // Bail out if another refresh is already in flight, or if we just tried <30s ago.
      if (silentRefreshInFlight.current) return;
      if (Date.now() - lastSilentRefreshAttempt.current < 30_000) return;

      const token = localStorage.getItem('admin_token');
      if (!token) return;
      try {
        const payload = JSON.parse(atob(token.split('.')[1]));
        if (!payload.exp) return;
        const msUntilExpiry = payload.exp * 1000 - Date.now();
        if (msUntilExpiry < 5 * 60 * 1000) {
          silentRefreshInFlight.current = true;
          lastSilentRefreshAttempt.current = Date.now();
          console.warn('[Auth] Token expired or near expiry — silently re-authenticating');
          const accounts = instance.getAllAccounts();
          const active = instance.getActiveAccount() || (accounts && accounts[0]);
          if (!active) { silentRefreshInFlight.current = false; return; }
          try {
            const resp = await instance.acquireTokenSilent({ ...loginRequest, account: active });
            // CRIT-1 fix: send azure_token only — backend derives email/name
            // from validated token claims, body fields are ignored.
            // Send id_token (JWT) — never the access token, which on the
            // `consumers` authority is sometimes opaque and cannot be
            // validated locally.
            const loginResp = await axios.post('/api/auth/entra-login', {
              azure_token: resp.idToken || resp.accessToken,
            });
            if (loginResp.data?.access_token) {
              localStorage.setItem('admin_token', loginResp.data.access_token);
              if (loginResp.data.user) localStorage.setItem('admin_user', JSON.stringify(loginResp.data.user));
            }
          } catch (e) {
            // 429 = rate limited; back off so we don't hammer the endpoint.
            const status = e?.response?.status;
            if (status === 429) {
              lastSilentRefreshAttempt.current = Date.now() + 3 * 60_000; // try again in 3 min
              console.warn('[Auth] Silent refresh rate-limited; backing off 3 minutes');
            } else {
              console.warn('[Auth] Silent token refresh failed:', e.message);
            }
          } finally {
            silentRefreshInFlight.current = false;
          }
        }
      } catch {
        // Bad token — ignore
      }
    };
    refreshIfNeeded();
    // Check every 2 minutes (instead of 60s) to stay well under AUTH rate limit.
    const t = setInterval(refreshIfNeeded, 120_000);
    return () => clearInterval(t);
  }, []);

  return (
    <AuthContext.Provider value={{ 
      user, 
      isAuthenticated, 
      isLoadingAuth,
      isLoadingPublicSettings,
      authError,
      appPublicSettings,
      logout,
      navigateToLogin,
      checkAppState,
      refreshUserFromBackend
    }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
