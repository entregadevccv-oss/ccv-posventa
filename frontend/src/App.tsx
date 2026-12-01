import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AuthProvider, useAuth } from './contexts/AuthContext'
import Layout from './components/Layout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Clientes from './pages/Clientes'
import Vehiculos from './pages/Vehiculos'
import Citas from './pages/Citas'
import Ordenes from './pages/Ordenes'
import Inventario from './pages/Inventario'
import Servicios from './pages/Servicios'
import Empleados from './pages/Empleados'
import Proveedores from './pages/Proveedores'
import Bodegas from './pages/Bodegas'
import Compras from './pages/Compras'
import Movimientos from './pages/Movimientos'
import Kardex from './pages/Kardex'
import Paquetes from './pages/Paquetes'
import AsistenteIA from './pages/AsistenteIA'
import PortalCotizacion from './pages/PortalCotizacion'
import Parametrizacion from './pages/Parametrizacion'
import { Loader2 } from 'lucide-react'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 30_000 } },
})

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  // WHY: valida `user` (poblado por /auth/me tanto en login propio como en
  // sesión SSO de front360, ver AuthContext.tsx) y no `token` — una sesión
  // SSO nunca pasa por login() de Taller, así que `token` (localStorage)
  // se queda en null aunque el backend ya reconozca la cookie de front360.
  const { user, isLoading } = useAuth()
  if (isLoading) return (
    <div className="min-h-screen flex items-center justify-center">
      <Loader2 className="animate-spin text-orange-500" size={32} />
    </div>
  )
  if (!user) return <Navigate to="/login" replace />
  return <>{children}</>
}

function AdminRoute({ children }: { children: React.ReactNode }) {
  const { isAdmin } = useAuth()
  if (!isAdmin) return <Navigate to="/" replace />
  return <>{children}</>
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      {/* WHY: portal público del cliente (link mágico, sin login) — fuera
          del Layout/ProtectedRoute a propósito, ver PortalCotizacion.tsx */}
      <Route path="/cotizacion/:token" element={<PortalCotizacion />} />
      <Route element={<ProtectedRoute><Layout /></ProtectedRoute>}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/clientes" element={<Clientes />} />
        <Route path="/vehiculos" element={<Vehiculos />} />
        <Route path="/citas" element={<Citas />} />
        <Route path="/ordenes" element={<Ordenes />} />
        <Route path="/ordenes/:id" element={<Ordenes />} />
        <Route path="/productos" element={<Inventario />} />
        <Route path="/servicios" element={<Servicios />} />
        <Route path="/paquetes" element={<Paquetes />} />
        <Route path="/empleados" element={<Empleados />} />
        <Route path="/proveedores" element={<Proveedores />} />
        <Route path="/bodegas" element={<Bodegas />} />
        <Route path="/compras" element={<Compras />} />
        <Route path="/movimientos" element={<Movimientos />} />
        <Route path="/kardex" element={<Kardex />} />
        <Route path="/ia" element={<AsistenteIA />} />
        <Route path="/parametrizacion" element={<AdminRoute><Parametrizacion /></AdminRoute>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
