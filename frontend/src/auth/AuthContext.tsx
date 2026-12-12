import { useQueryClient } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { LOGOUT_EVENT, tokens } from '../api/client.ts'
import { getMe, patchMe } from '../api/endpoints.ts'
import type { AuthResponse, Language, Role, User } from '../api/types.ts'

interface AuthValue {
  user: User | null
  ready: boolean
  signIn: (res: AuthResponse) => void
  signOut: () => void
  setUser: (u: User) => void
}

const AuthContext = createContext<AuthValue | null>(null)

export function homeFor(role: Role): string {
  return role === 'farmer' ? '/f' : role === 'owner' ? '/o' : '/admin'
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const { i18n } = useTranslation()
  const queryClient = useQueryClient()
  const [user, setUserState] = useState<User | null>(null)
  const [ready, setReady] = useState(() => !tokens.access() && !tokens.refresh())
  const userRef = useRef<User | null>(null)

  const setUser = useCallback(
    (u: User | null) => {
      userRef.current = u
      setUserState(u)
      if (u && i18n.language !== u.language) i18n.changeLanguage(u.language)
    },
    [i18n],
  )

  const signOut = useCallback(() => {
    tokens.clear()
    setUser(null)
    queryClient.clear()
  }, [queryClient, setUser])

  const signIn = useCallback(
    (res: AuthResponse) => {
      tokens.set(res.access, res.refresh)
      setUser(res.user)
      setReady(true)
    },
    [setUser],
  )

  // Restore the session on load.
  useEffect(() => {
    if (!tokens.access() && !tokens.refresh()) return
    getMe()
      .then(setUser)
      .catch(() => tokens.clear())
      .finally(() => setReady(true))
  }, [setUser])

  // The API client signals a failed refresh.
  useEffect(() => {
    const onLogout = () => signOut()
    window.addEventListener(LOGOUT_EVENT, onLogout)
    return () => window.removeEventListener(LOGOUT_EVENT, onLogout)
  }, [signOut])

  // Language toggle while logged in -> save it to the profile.
  useEffect(() => {
    const onChange = (lng: string) => {
      const u = userRef.current
      if (!u || u.language === lng || (lng !== 'bn' && lng !== 'en')) return
      const language = lng as Language
      setUser({ ...u, language })
      patchMe({ language }).then(setUser).catch(() => undefined)
    }
    i18n.on('languageChanged', onChange)
    return () => i18n.off('languageChanged', onChange)
  }, [i18n, setUser])

  const value = useMemo(() => ({ user, ready, signIn, signOut, setUser }), [user, ready, signIn, signOut, setUser])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
