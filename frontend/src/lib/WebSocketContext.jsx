import React, { createContext, useContext, useEffect, useState, useRef, useCallback } from 'react';
import { useAuth } from './AuthContext';
import apiClient from '@/api/apiClient';

// Sanitize values from untrusted WebSocket messages before logging (CWE-117)
const _sl = (v) => (typeof v === 'string' ? v.replace(/[\r\n\t]/g, ' ').slice(0, 200) : v);

/**
 * SECURITY WARNING: Token Transmission over WebSocket
 *
 * Authentication tokens are passed as URL query parameters to establish WebSocket connections.
 * While WebSocket connections are protected by the same-origin policy, this approach has
 * some security considerations:
 *
 * - Tokens in URLs may appear in server logs, proxy logs, and browser history
 * - WebSocket URLs are not encrypted in CONNECT requests (though the connection is encrypted)
 * - Consider implementing a token-in-header approach if server supports it
 *
 * SECURITY MEASURES IMPLEMENTED:
 * - Tokens are validated before establishing connection
 * - Invalid tokens result in connection error (not silent fallback)
 * - Tokens are obtained from secure localStorage (see AuthContext.jsx for risks)
 */

const WebSocketContext = createContext(null);

export const useWebSocket = () => {
  const context = useContext(WebSocketContext);
  if (!context) {
    throw new Error('useWebSocket must be used within WebSocketProvider');
  }
  return context;
};

export const WebSocketProvider = ({ children }) => {
  const { user, refreshUserFromBackend } = useAuth();
  const [isConnected, setIsConnected] = useState(false);
  const [connectionError, setConnectionError] = useState(null);
  const [wsRoomsRestored, setWsRoomsRestored] = useState(0);
  const ws = useRef(null);
  const listeners = useRef(new Map()); // event_type -> Set<callback>
  const reconnectTimeout = useRef(null);
  const reconnectAttempts = useRef(0);
  const pingInterval = useRef(null);
  // Task D: ultima dovadă de viață de la server — orice mesaj primit sau
  // `pong` la ping. Intervalul de ping verifică staleness → close(4000,'stale').
  const lastPongRef = useRef(Date.now());
  // Task C: camerele cerute de consumatori (subscribe/unsubscribe) — sursa de
  // adevăr persistă peste reconnect; la FIECARE onopen re-trimit subscribe.
  const subscribedRoomsRef = useRef(new Set());

  const MAX_RECONNECT_ATTEMPTS = 50;
  const RECONNECT_DELAY = 3000;
  const MAX_RECONNECT_DELAY = 30000;
  const PING_INTERVAL = 30000;
  // Task D: 2 ping-uri fără niciun răspuns/server-activitate = socket-mort.
  const PONG_TIMEOUT_MS = 70000;
  // Task F: TTL-ul token-ului scurt de la POST /api/ws-token (backend).
  const WS_TOKEN_FETCH_TIMEOUT_MS = 5000;
  // Task F: conectare "în zbor" curentă (fetch token + new WebSocket) —
  // dedupează mount + reconnect + visibility care ar porni dublu.
  const connectingRef = useRef(false);
  // Task F: incrementat la disconnect — un connect async în zbor (fetch ws-token)
  // care se termină după disconnect nu trebuie să mai deschidă socket.
  const connectGenerationRef = useRef(0);

  // Task F: token scurt-durată (120s, type='ws') pentru URL-ul de conectare —
  // niciodată JWT-ul access de 30 min (acces logs uvicorn tipăresc query-ul).
  // La eșec → fallback pe token-ul access stocat + warn (comportament vechi).
  const fetchWsToken = useCallback(async () => {
    try {
      const response = await apiClient.post('/api/ws-token', null, { timeout: WS_TOKEN_FETCH_TIMEOUT_MS });
      return response.data?.token || null;
    } catch {
      return null;
    }
  }, []);

  const connect = useCallback(async () => {
    if (!user?.id && !user?.email) {
      console.log('[WS] No user, skipping connection');
      return;
    }

    // Task F: conectare deja în curs — dedupe mount + reconnect + visibility.
    if (connectingRef.current) {
      console.log('[WS] Connect already in progress, skipping');
      return;
    }
    connectingRef.current = true;
    const generation = ++connectGenerationRef.current;

    // Use user email as identifier (more reliable)
    const userId = user.email || user.id;

    // SECURITY: Validate token exists before attempting connection
    // Do NOT use fallback 'no-token' - require actual authentication
    const accessToken = localStorage.getItem('admin_token');
    if (!accessToken) {
      // [WS] Portal RoCas: WebSocket nu e folosit — sesiunea locală e suficientă (fără warning)
      setConnectionError('Authentication required');
      connectingRef.current = false;
      return;
    }

    // SECURITY: Check token expiry before connecting to avoid infinite 403 spam
    try {
      const payload = JSON.parse(atob(accessToken.split('.')[1]));
      if (payload.exp && payload.exp * 1000 < Date.now()) {
        console.warn('[WS] Access token is expired, skipping WebSocket connection');
        setConnectionError('Session token expired for real-time updates');
        connectingRef.current = false;
        return; // Do not attempt connection with expired token
      }
    } catch {
      // If token can't be decoded, let the server validate it
    }

    // Task F: token scurt-durată (exp 120s) minted per-conectare — evită
    // JWT-ul access de 30 min în query (acces logs uvicorn tipăresc path+query).
    // La eșec → fallback pe token-ul access stocat (comportamentul anterior).
    let token = await fetchWsToken();
    // Un disconnect/login-switch care a survenit în timpul fetch-ului anulează
    // această încercare (fără socket zombie pe user-ul vechi).
    if (generation !== connectGenerationRef.current) {
      connectingRef.current = false;
      return;
    }
    if (token) {
      console.log('[WS] Using short-lived ws token (120s)');
    } else {
      console.warn('[WS] ws-token fetch failed — falling back to stored access token for WS connect');
      token = accessToken;
    }

    // Determine protocol and host
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/${encodeURIComponent(userId)}?token=${encodeURIComponent(token)}`;

    console.log('[WS] Connecting (token kept out of logs)');

    try {
      ws.current = new WebSocket(wsUrl);

      ws.current.onopen = () => {
        console.log('[WS] Connected successfully');
        const socket = ws.current;
        setIsConnected(true);
        setConnectionError(null);
        reconnectAttempts.current = 0;
        // Task D: socket nou activ — resetează ceasul de staleness.
        lastPongRef.current = Date.now();

        // Auto-abonare camerele personale user_{email} + user_{id} (Task B):
        // emitătorii backend trimit pe oricare dintre ele (send_to_user cu
        // UUID sau email), deci clientul se abonează la ambele ca să nu
        // rateze niciun eveniment personal. Fără asta, user-ul simplu stă
        // conectat dar nu primeşte nimic.
        const personalRooms = [
          user?.email ? `user_${user.email}` : null,
          user?.id ? `user_${user.id}` : null,
        ].filter(Boolean);
        const personalSet = new Set(personalRooms);
        personalRooms.forEach((room) => subscribedRoomsRef.current.add(room));
        // Camerele personale pleacă imediat (fără stagger) — primele.
        personalSet.forEach((room) => {
          try {
            socket.send(JSON.stringify({ type: 'subscribe', room }));
          } catch {}
        });

        // Task C: re-subscrie TOATE camerele cerute de consumatori (ticket_*,
        // admin_dashboard, ...) — setul supraviețuiește reconnect-urilor,
        // deci pagina recapătă abonarea fără remount. Stagger ≤200ms total.
        // Camerele personale nu se re-trimit (au fost deja trimise mai sus).
        try {
          const rooms = [...subscribedRoomsRef.current]
            .filter((room) => room && !personalSet.has(room));
          rooms.forEach((room, i) => {
            const delay = Math.min(i * 50, 200);
            setTimeout(() => {
              // Guard socket capturat: timer-e pierdute de la o conexiune
              // veche (schimb user rapid / reconnect) NU trebuie să scrie
              // camere vechi pe socket-ul nou.
              if (socket === ws.current && socket.readyState === WebSocket.OPEN) {
                try {
                  socket.send(JSON.stringify({ type: 'subscribe', room }));
                } catch {}
              }
            }, delay);
          });
          if (rooms.length) {
            setWsRoomsRestored((v) => v + 1);
          }
        } catch {}

        // Start ping interval — heartbeat + Task D dead-socket detection:
        // fără pong/server-activitate > PONG_TIMEOUT → socket stale → close(4000)
        // → onclose → reconnect (Task C re-subscrie camerele pe noul socket).
        if (pingInterval.current) {
          clearInterval(pingInterval.current);
        }
        pingInterval.current = setInterval(() => {
          if (ws.current && ws.current.readyState === WebSocket.OPEN) {
            if (Date.now() - lastPongRef.current > PONG_TIMEOUT_MS) {
              console.warn('[WS] No pong/activity for >70s — closing stale socket');
              try { ws.current.close(4000, 'stale'); } catch (e) { /* ignore */ }
              return;
            }
            ws.current.send(JSON.stringify({ type: 'ping' }));
          }
        }, PING_INTERVAL);
      };
      
      ws.current.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          console.log('[WS] Received:', _sl(message.type));
          // Task D: orice mesaj primit e dovadă de viață a serverului.
          lastPongRef.current = Date.now();
          if (message.type === 'pong') {
            console.log('[WS] pong received (server alive)');
          }
          
          // Trigger listeners pentru acest tip de event
          const eventListeners = listeners.current.get(message.type);
          if (eventListeners) {
            eventListeners.forEach(callback => {
              try {
                callback(message);
              } catch (err) {
                console.error('[WS] Error in listener callback:', err);
              }
            });
          }
          
          // Trigger si "all" listeners (wildcard)
          const allListeners = listeners.current.get('*');
          if (allListeners) {
            allListeners.forEach(callback => {
              try {
                callback(message);
              } catch (err) {
                console.error('[WS] Error in wildcard listener callback:', err);
              }
            });
          }
        } catch (err) {
          console.error('[WS] Error parsing message:', err);
        }
      };
      
      ws.current.onerror = (error) => {
        console.error('[WS] Error:', error);
        setConnectionError('Connection error');

        // SECURITY: Clear potentially invalid token if server rejects with auth error
        // The server should close with code 4001 or similar for auth failures
        // We handle this in onclose for more specific error codes
      };
      
      ws.current.onclose = (event) => {
        // [WS] Disconnected (portal RoCas: nu folosim WS)
        setIsConnected(false);

        // Clear ping interval
        if (pingInterval.current) {
          clearInterval(pingInterval.current);
          pingInterval.current = null;
        }

        // SECURITY: Handle authentication-related disconnections
        // WebSocket close codes: 4001 = Token Expired, 4002 = Invalid Token
        if (event.code === 4001 || event.code === 4002) {
          console.warn('[WS] Authentication failed - token expired or invalid, will retry on next interaction');
          setConnectionError('Session token expired for real-time updates');
          // Do NOT clear localStorage or redirect - let the user continue browsing
          // The API client will handle 401s separately if needed
          // When the tab becomes visible again, the visibility handler will retry
          return; // Do not attempt reconnect with invalid token
        }

        // Auto-reconnect (doar daca nu e inchidere intentionata)
        if (event.code !== 1000 && reconnectAttempts.current < MAX_RECONNECT_ATTEMPTS) {
          reconnectAttempts.current++;
          // Exponential backoff: 3s, 6s, 12s... capped at 30s
          const delay = Math.min(RECONNECT_DELAY * Math.pow(2, reconnectAttempts.current - 1), MAX_RECONNECT_DELAY);
          console.log(`[WS] Reconnecting in ${delay}ms... (attempt ${reconnectAttempts.current}/${MAX_RECONNECT_ATTEMPTS})`);
          reconnectTimeout.current = setTimeout(() => { connect(); }, delay);
        } else if (reconnectAttempts.current >= MAX_RECONNECT_ATTEMPTS) {
          console.log('[WS] Max reconnect attempts reached, will retry when tab becomes visible');
          setConnectionError('Connection lost - will retry when tab is active');
        }
      };
    } catch (err) {
      console.error('[WS] Failed to create WebSocket:', err);
      setConnectionError('Failed to create connection');
    } finally {
      connectingRef.current = false;
    }
  }, [user, fetchWsToken]);

  const disconnect = useCallback(() => {
    // portal RoCas: fără loguri WS (sesiunea folosește JWT Bearer, nu WebSocket)
    // Task F: un connect async în zbor (fetch ws-token) devine nul și inoperant.
    connectGenerationRef.current++;
    
    if (reconnectTimeout.current) {
      clearTimeout(reconnectTimeout.current);
      reconnectTimeout.current = null;
    }
    
    if (pingInterval.current) {
      clearInterval(pingInterval.current);
      pingInterval.current = null;
    }
    
    if (ws.current) {
      ws.current.close(1000, 'User logout');
      ws.current = null;
    }
    
    setIsConnected(false);
    reconnectAttempts.current = 0;
    // Task C: user logout / schimb cont → camerele personale + cele cerute de
    // pagină se pierd intenționat; un user NOU nu trebuie să moștenească setul
    // celui vechi (securitate: user_{alt_email} NU trebuie re-abonat).
    subscribedRoomsRef.current.clear();
  }, []);

  const send = useCallback((message) => {
    if (ws.current && ws.current.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify(message));
      return true;
    } else {
      console.warn('[WS] Cannot send, not connected');
      return false;
    }
  }, []);

  const subscribe = useCallback((room) => {
    console.log('[WS] Subscribing to room:', room);
    if (room) subscribedRoomsRef.current.add(room); // Task C: memorat pt resubscribe
    return send({ type: 'subscribe', room });
  }, [send]);

  const unsubscribe = useCallback((room) => {
    console.log('[WS] Unsubscribing from room:', room);
    subscribedRoomsRef.current.delete(room); // Task C: sursa de adevăr rămâne setul
    return send({ type: 'unsubscribe', room });
  }, [send]);

  const on = useCallback((eventType, callback) => {
    if (!listeners.current.has(eventType)) {
      listeners.current.set(eventType, new Set());
    }
    listeners.current.get(eventType).add(callback);
    
    console.log(`[WS] Registered listener for: ${eventType}`);
    
    // Return cleanup function
    return () => {
      const eventListeners = listeners.current.get(eventType);
      if (eventListeners) {
        eventListeners.delete(callback);
        console.log(`[WS] Unregistered listener for: ${eventType}`);
      }
    };
  }, []);

  const off = useCallback((eventType, callback) => {
    const eventListeners = listeners.current.get(eventType);
    if (eventListeners) {
      if (callback) {
        eventListeners.delete(callback);
      } else {
        // Remove all listeners for this event type
        listeners.current.delete(eventType);
      }
    }
  }, []);

  // Connect la mount cand user se schimba, disconnect la unmount
  useEffect(() => {
    if (user) {
      // Delay connection slightly to ensure auth is complete
      const connectTimer = setTimeout(() => {
        connect();
      }, 500);
      
      return () => {
        clearTimeout(connectTimer);
        disconnect();
      };
    } else {
      disconnect();
    }
  }, [user, connect, disconnect]);

  // Page Visibility API - reconnect when tab becomes visible after being hidden
  useEffect(() => {
    const handleVisibilityChange = () => {
      if (document.visibilityState === 'visible' && user) {
        console.log('[WS] Tab became visible, checking connection...');
        
        // Reset reconnect attempts so we can retry
        reconnectAttempts.current = 0;
        setConnectionError(null);
        
        // Check if WebSocket is still connected
        if (!ws.current || ws.current.readyState !== WebSocket.OPEN) {
          console.log('[WS] Connection lost while tab was hidden, reconnecting...');
          // Clear any pending reconnect
          if (reconnectTimeout.current) {
            clearTimeout(reconnectTimeout.current);
            reconnectTimeout.current = null;
          }
          // Close stale connection if exists
          if (ws.current && ws.current.readyState !== WebSocket.CLOSED) {
            try { ws.current.close(1000, 'Tab visibility reconnect'); } catch (e) { /* ignore */ }
            ws.current = null;
          }
          // Reconnect after a small delay
          reconnectTimeout.current = setTimeout(() => { connect(); }, 500);
        }
      }
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);
    return () => {
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, [user, connect]);

  // Cleanup pe unmount
  useEffect(() => {
    return () => {
      disconnect();
      listeners.current.clear();
    };
  }, [disconnect]);

  const value = {
    isConnected,
    connectionError,
    send,
    subscribe,
    unsubscribe,
    on,
    off,
    // Task C: contor incrementat la fiecare restaurare de camere după (re)connect
    // — paginile pot re-rula fetch-uri de încercare când se schimbă.
    wsRoomsRestored,
    reconnect: connect,
  };

  return (
    <WebSocketContext.Provider value={value}>
      {children}
    </WebSocketContext.Provider>
  );
};

export default WebSocketContext;
