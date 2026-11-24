/* AuthContext RoCas portal — simplu: token local + validare JWT.
   Dacă ai MSAL/Entra: vezi ./msalConfig — portalul folosește auth local (D1). */
import { createContext, useContext, useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'

const AuthContext = createContext(null)
let TOKEN_KEY = 'rocas_token'
let USER_KEY = 'rocas_user'

function isTokenExpired(token) {
  try {
    const payload = JSON.parse(atob(token.split('.')[1]))
    return payload.exp * 1000 < Date.now()
  } catch { return true }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try { return JSON.parse(localStorage.getItem(USER_KEY) || 'null') } catch { return null }
  })
  const [isLoadingAuth, setIsLoadingAuth] = useState(false)

  const rocasToken = localStorage.getItem(TOKEN_KEY)
  const isAuthenticated = Boolean(rocasToken && user && !isTokenExpired(rocasToken))

  useEffect(() => {
    // validare la boot: dacă token există dar e expirat → clear
    if (rocasToken && isTokenExpired(rocasToken)) {
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(USER_KEY)
      setUser(null)
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const logout = () => {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
    localStorage.removeItem('sc_token')
    setUser(null)
  }

  const refreshUserFromBackend = async () => {
    // RoCas portal: validăm tokenul local (fără Graph API / MSAL)
    const t = localStorage.getItem(TOKEN_KEY)
    if (!t || isTokenExpired(t)) { setUser(null); logout(); return }
    // user-ul e deja în localStorage — rocas portal nu face refresh server-side
  }

  return (
    <AuthContext.Provider value={{ isAuthenticated, user, isLoadingAuth, logout, refreshUserFromBackend }}>
      {children}
    </AuthContext.Provider>
  )
}

export default AuthProvider
export const useAuth = () => useContext(AuthContext)
export const useAuthContext = () => useContext(AuthContext)
