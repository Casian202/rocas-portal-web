import axios from 'axios';

// Use empty string as default to make relative API calls through nginx proxy
// This avoids CORS issues when frontend (port 80) and backend (port 8000) are on different origins
const API_BASE_URL = import.meta.env.VITE_API_URL || '';

// Create axios instance
const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor - add JWT token to all requests
apiClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('{{TOKEN_KEY}}');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    // Let browser set correct Content-Type with boundary for FormData
    if (config.data instanceof FormData) {
      delete config.headers['Content-Type'];
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Track if we're already refreshing the token to avoid multiple redirects
let isRefreshingToken = false;
let failedQueue = [];

const processQueue = (error, token = null) => {
  failedQueue.forEach(prom => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

// Response interceptor - handle 401 by attempting token refresh first
apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    
    if (error.response?.status === 401 && !originalRequest._retry) {
      // Don't redirect if already on login page or doing login request
      const isLoginRequest = originalRequest?.url?.includes('/api/auth/');
      const isOnLoginPage = window.location.pathname.includes('LoginPage') || window.location.pathname.includes('login');
      if (!isLoginRequest && !isOnLoginPage) {
        
        originalRequest._retry = true;
        
        if (isRefreshingToken) {
          // If already refreshing, queue this request
          return new Promise((resolve, reject) => {
            failedQueue.push({ resolve, reject });
          }).then(token => {
            originalRequest.headers.Authorization = `Bearer ${token}`;
            return apiClient(originalRequest);
          }).catch(err => Promise.reject(err));
        }
        
        isRefreshingToken = true;
        
        try {
          // Attempt silent token acquisition via MSAL
          const { PublicClientApplication } = await import('@azure/msal-browser');
          const { msalConfig, loginRequest } = await import('@/lib/msalConfig');
          const msalInstance = new PublicClientApplication(msalConfig);
          await msalInstance.initialize();
          
          const accounts = msalInstance.getAllAccounts();
          if (accounts.length > 0) {
            const response = await msalInstance.acquireTokenSilent({
              ...loginRequest,
              account: accounts[0],
            });
            
            // Re-authenticate with backend — CRIT-1 fix: only azure_token.
            // Send id_token (JWT) — never the access token, which on the
            // `consumers` authority is sometimes opaque and cannot be
            // validated locally.
            const backendResponse = await axios.post('/api/auth/entra-login', {
              azure_token: response.idToken || response.accessToken,
            });
            
            const newToken = backendResponse.data.access_token;
            
            // Update stored tokens
            localStorage.setItem('{{TOKEN_KEY}}', newToken);
            localStorage.setItem('admin_user', JSON.stringify(backendResponse.data.user));
            
            isRefreshingToken = false;
            processQueue(null, newToken);
            
            // Retry the original request with new token
            originalRequest.headers.Authorization = `Bearer ${newToken}`;
            return apiClient(originalRequest);
          }
        } catch (refreshError) {
          const status = refreshError?.response?.status;
          // Rate-limited (429) or transient (5xx) — DON'T log out the user, just
          // let the rejected promise fall through so the calling page can show
          // an error or retry on the next 401.
          if (status === 429 || (status >= 500 && status < 600)) {
            console.warn(`Token refresh deferred (status ${status}); user session preserved`);
            isRefreshingToken = false;
            processQueue(refreshError, null);
            return Promise.reject(error);
          }
          console.warn('Token refresh failed:', refreshError.message);
          isRefreshingToken = false;
          processQueue(refreshError, null);
        }

        // Only redirect if refresh failed completely (not 429/5xx)
        console.warn('Session expired - redirecting to login');
        localStorage.removeItem('{{TOKEN_KEY}}');
        localStorage.removeItem('admin_user');
        window.location.href = '/LoginPage';
      }
    }
    return Promise.reject(error);
  }
);

// Helper function to handle API errors
const handleError = (error) => {
  if (error.response) {
    console.error('API Error:', error.response.data);
    throw error.response.data;
  } else if (error.request) {
    console.error('No response received:', error.request);
    throw new Error('No response from server');
  } else {
    console.error('Error:', error.message);
    throw error;
  }
};

// API methods
export const api = {
  users: {
    getAll: async () => {
      try {
        const response = await apiClient.get('/api/users');
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    getAllWithDetails: async () => {
      try {
        const response = await apiClient.get('/api/users/with-details');
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    create: async (userData) => {
      try {
        const response = await apiClient.post('/api/users', userData);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    me: async () => {
      // Citeste user-ul din localStorage (setat la login)
      const adminUser = localStorage.getItem('admin_user');
      if (adminUser) {
        try {
          return JSON.parse(adminUser);
        } catch (e) {
          console.error('Failed to parse admin_user from localStorage');
        }
      }
      // Fallback pentru debugging
      return null;
    },
    getDepartments: async () => {
      try {
        const response = await apiClient.get('/api/users/departments');
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
  },

  // Assets
  notifications: {
    getAll: async (params = {}) => {
      try {
        const userId = params.user_id || params.user_email;
        if (userId) {
          const response = await apiClient.get(`/api/notifications/user/${userId}`);
          return response.data;
        }
        return [];
      } catch (error) {
        // Return empty array if notifications endpoint fails
        console.warn('Notifications endpoint error:', error);
        return [];
      }
    },
    markAsRead: async (id) => {
      try {
        const response = await apiClient.put(`/api/notifications/${id}/read`);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    filter: async (filters = {}, sort = null, limit = null) => {
      try {
        const userId = filters.user_id || filters.user_email;
        if (userId) {
          const response = await apiClient.get(`/api/notifications/user/${userId}`);
          let data = response.data;
          if (limit) {
            data = data.slice(0, limit);
          }
          return data;
        }
        return [];
      } catch (error) {
        console.warn('Notifications filter error:', error);
        return [];
      }
    },
    update: async (id, data) => {
      try {
        if (data.is_read) {
          const response = await apiClient.put(`/api/notifications/${id}/read`);
          return response.data;
        }
        return { success: true };
      } catch (error) {
        handleError(error);
      }
    },
  },

  // Comments
  upload: {
    file: async (file) => {
      try {
        const formData = new FormData();
        formData.append('file', file);
        const response = await apiClient.post('/api/upload', formData, {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
        });
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
  },

  // Public Video Shares
  publicVideo: {
    createLink: async (applicationId, videoUrl, videoTitle) => {
      try {
        const response = await apiClient.post('/api/videos/public-link', {
          application_id: applicationId,
          video_url: videoUrl,
          video_title: videoTitle
        });
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    getInfo: async (token) => {
      try {
        const response = await apiClient.get(`/api/public/video/${token}`);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
  },

  // Forms
  auth: {
    me: async () => {
      return api.users.me();
    },
    logout: () => {
      console.log('Logout called');
      localStorage.removeItem('{{TOKEN_KEY}}');
      localStorage.removeItem('admin_user');
      window.location.href = '/LoginPage';
    },
    redirectToLogin: () => {
      window.location.href = '/LoginPage';
    },
    // Password Reset
    verifyPasswordResetToken: async (token) => {
      try {
        const response = await apiClient.get(`/api/auth/password-reset/verify/${token}`);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    completePasswordReset: async (token) => {
      try {
        const response = await apiClient.post('/api/auth/password-reset/complete', { token });
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    requestPasswordReset: async (email) => {
      try {
        const response = await apiClient.post('/api/auth/password-reset/request', { email });
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
  },

  // App logs - mock implementation
  appLogs: {
    logUserInApp: async (pageName) => {
      console.log('Page navigation logged:', pageName);
      return Promise.resolve();
    },
  },

  // AI Assistant
  ai: {
    getSettings: async () => {
      try {
        const response = await apiClient.get('/api/ai/settings');
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    updateSettings: async (data) => {
      try {
        const response = await apiClient.put('/api/ai/settings', data);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    getAppConfigs: async () => {
      try {
        const response = await apiClient.get('/api/ai/app-configs');
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    attachAiDocument: async (applicationId, fileUrl, title) => {
      try {
        const response = await apiClient.post(`/api/ai/documents/${applicationId}/attach`, {
          file_url: fileUrl, title,
        });
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    detachAiDocument: async (applicationId, fileUrl) => {
      try {
        const response = await apiClient.post(`/api/ai/documents/${applicationId}/detach`, {
          file_url: fileUrl,
        });
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    updateAppConfig: async (applicationId, data) => {
      try {
        const response = await apiClient.put(`/api/ai/app-configs/${applicationId}`, data);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    chat: async (userEmail, data) => {
      try {
        const response = await apiClient.post(`/api/ai/chat/${encodeURIComponent(userEmail)}`, data);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    /**
     * Stream an AI chat response token-by-token via Server-Sent Events.
     * Returns an async generator that yields parsed event objects:
     *   { type: 'meta', session_id, quota }
     *   { type: 'token', content }
     *   { type: 'done', session_id, full_response, ticket_data, quota }
     *   { type: 'error', error }
     *
     * Usage:
     *   for await (const event of api.ai.chatStream(email, data)) { ... }
     */
    chatStream: async function* (userEmail, data) {
      const token = localStorage.getItem('token') || localStorage.getItem('{{TOKEN_KEY}}') || '';
      const baseUrl = apiClient.defaults?.baseURL || '';
      const url = `${baseUrl}/api/ai/chat/stream/${encodeURIComponent(userEmail)}`;
      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify(data),
      });
      if (!response.ok) {
        throw new Error(`Stream request failed: ${response.status}`);
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          // SSE events are separated by \n\n
          let idx;
          while ((idx = buffer.indexOf('\n\n')) !== -1) {
            const rawEvent = buffer.slice(0, idx);
            buffer = buffer.slice(idx + 2);
            // Each event line starts with "data: "
            const lines = rawEvent.split('\n');
            for (const line of lines) {
              if (line.startsWith('data: ')) {
                const jsonStr = line.slice(6);
                try {
                  yield JSON.parse(jsonStr);
                } catch (e) {
                  // skip malformed
                }
              }
            }
          }
        }
      } finally {
        reader.releaseLock();
      }
    },
    createTicket: async (userEmail, data) => {
      try {
        const response = await apiClient.post(`/api/ai/create-ticket/${encodeURIComponent(userEmail)}`, data);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    getSession: async (sessionId) => {
      try {
        const response = await apiClient.get(`/api/ai/session/${sessionId}`);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    closeSession: async (sessionId) => {
      try {
        const response = await apiClient.post(`/api/ai/session/${sessionId}/close`);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    getModels: async () => {
      try {
        const response = await apiClient.get('/api/ai/models');
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    testConnection: async () => {
      try {
        const response = await apiClient.get('/api/ai/test-connection');
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    getEnabledApps: async () => {
      try {
        const response = await apiClient.get('/api/ai/enabled-apps');
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    getStatus: async () => {
      try {
        const response = await apiClient.get('/api/ai/status');
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    convertDocuments: async (applicationId) => {
      try {
        const response = await apiClient.post(`/api/ai/convert-documents/${applicationId}`);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    getDocumentStatus: async (applicationId) => {
      try {
        const response = await apiClient.get(`/api/ai/document-status/${applicationId}`);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    convertModuleDocuments: async (applicationId, moduleName) => {
      try {
        const response = await apiClient.post(`/api/ai/convert-module-documents/${applicationId}`, { module_name: moduleName });
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    getQuota: async (userEmail) => {
      try {
        const response = await apiClient.get(`/api/ai/quota/${encodeURIComponent(userEmail)}`);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
    extendQuota: async (userEmail) => {
      try {
        const response = await apiClient.post(`/api/ai/quota/extend/${encodeURIComponent(userEmail)}`);
        return response.data;
      } catch (error) {
        handleError(error);
      }
    },
  },

  // =====================================================
  // =====================================================
  canvas: {
    getConfig: async () => {
      try {
        const response = await apiClient.get('/api/canvas/config');
        return response.data;
      } catch (error) {
        return { has_access: true };
      }
    },
    getProjects: async () => {
      const response = await apiClient.get('/api/canvas/projects');
      return response.data;
    },
    createProject: async (body) => {
      const response = await apiClient.post('/api/canvas/projects', body);
      return response.data;
    },
    getProject: async (id) => {
      const response = await apiClient.get(`/api/canvas/projects/${id}`);
      return response.data;
    },
    updateProject: async (id, body) => {
      const response = await apiClient.put(`/api/canvas/projects/${id}`, body);
      return response.data;
    },
    deleteProject: async (id) => {
      const response = await apiClient.delete(`/api/canvas/projects/${id}`);
      return response.data;
    },
    shareProject: async (id, body) => {
      const response = await apiClient.post(`/api/canvas/projects/${id}/share`, body);
      return response.data;
    },
    revokeShare: async (id, email) => {
      const response = await apiClient.delete(`/api/canvas/projects/${id}/share/${encodeURIComponent(email)}`);
      return response.data;
    },
    cloneProject: async (id) => {
      const response = await apiClient.post(`/api/canvas/projects/${id}/clone`);
      return response.data;
    },
    uploadThumbnail: async (id, blob) => {
      const fd = new FormData();
      fd.append('file', blob, 'thumb.png');
      const response = await apiClient.post(`/api/canvas/projects/${id}/thumbnail`, fd);
      return response.data;
    },
    getTemplates: async () => {
      const response = await apiClient.get('/api/canvas/templates');
      return response.data;
    },
  },

  // ==================== AQUAQUIZ ====================

};

export default apiClient;
