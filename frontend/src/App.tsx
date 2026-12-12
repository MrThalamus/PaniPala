import { AuthProvider } from './auth/AuthContext.tsx'
import AppRoutes from './routes.tsx'

export default function App() {
  return (
    <AuthProvider>
      <AppRoutes />
    </AuthProvider>
  )
}
