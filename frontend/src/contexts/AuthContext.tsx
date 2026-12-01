import { createContext, useContext, useState, useEffect, type ReactNode } from 'react'
import { authApi, type UserInfo } from '../lib/api'

interface AuthState {
  user: UserInfo | null
  token: string | null
  isLoading: boolean
  login: (username: string, password: string) => Promise<void>
  logout: () => void
  isAdmin: boolean
  // WHY (multi-concesionario, Fase A): null = super-admin (ve todos los
  // concesionarios) — solo posible si isAdmin es true. Se expone acá para
  // no repetir `user?.concesionario_id ?? null` en cada pantalla.
  concesionarioId: string | null
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserInfo | null>(null)
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('access_token'))
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    // WHY: se llama /auth/me siempre, haya o no token propio en localStorage
    // — si el navegador ya trae la cookie access_token de front360 (SSO,
    // mismo dominio raíz), el backend la acepta y responde con éxito sin
    // que el frontend tenga que hacer nada especial. Si falla (401/403),
    // se muestra el login propio exactamente como antes.
    authApi.me()
      .then((res) => setUser(res.data.data))
      .catch(() => {
        localStorage.removeItem('access_token')
        setToken(null)
      })
      .finally(() => setIsLoading(false))
  }, [token])

  const login = async (username: string, password: string) => {
    const res = await authApi.login(username, password)
    const { access_token } = res.data.data
    localStorage.setItem('access_token', access_token)
    setToken(access_token)
    const meRes = await authApi.me()
    setUser(meRes.data.data)
  }

  const logout = () => {
    localStorage.removeItem('access_token')
    setToken(null)
    setUser(null)
  }

  return (
    <AuthContext.Provider
      value={{
        user, token, isLoading, login, logout,
        isAdmin: user?.is_admin ?? false,
        concesionarioId: user?.concesionario_id ?? null,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
