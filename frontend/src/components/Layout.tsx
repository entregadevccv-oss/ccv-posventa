import { NavLink, Outlet, useNavigate, useLocation } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { useAuth } from '../contexts/AuthContext'
import { concesionariosApi } from '../lib/api'
import {
  LayoutDashboard, Users, Car, Package, Wrench, Calendar,
  ClipboardList, UserCog, Truck, Warehouse, Bot, LogOut, Boxes, Menu as MenuIcon, Settings, X,
  ShoppingCart, ArrowLeftRight, BookOpen, Building2
} from 'lucide-react'
import { useState, useEffect, useRef } from 'react'
import { branding } from '../config/branding'

// WHY (multi-concesionario, Fase A): indicador de "concesionario actual"
// en la bandeja del sistema — un admin (concesionario_id=None) ve "Todos",
// un usuario regular ve el nombre del suyo. Componente propio (no inline)
// para no disparar el fetch cuando concesionarioId es null.
function ConcesionarioActualBadge({ concesionarioId }: { concesionarioId: string | null }) {
  const { data } = useQuery({
    queryKey: ['concesionario-actual', concesionarioId],
    queryFn: () => concesionariosApi.get(concesionarioId!),
    enabled: !!concesionarioId,
    staleTime: 5 * 60 * 1000,
  })
  const nombre = concesionarioId ? (data?.data.data.nombre ?? '…') : 'Todos los concesionarios'

  return (
    <span className="hidden lg:flex items-center gap-1.5 text-white/70" title="Concesionario actual">
      <Building2 size={13} />
      {nombre}
    </span>
  )
}

// WHY: navegación móvil simplificada (pedido explícito del usuario) — el
// menú "Inicio" estilo Windows XP es un patrón de escritorio; en pantallas
// chicas se reemplaza por un menú lateral deslizable estándar (drawer) con
// ítems grandes y fáciles de tocar. Se decide en JS (no solo CSS) para
// montar un único árbol de navegación por vez y no duplicar el `ref` de
// clic-afuera entre las dos variantes.
const MOBILE_BREAKPOINT_PX = 640

function useIsMobile(breakpointPx = MOBILE_BREAKPOINT_PX) {
  const [isMobile, setIsMobile] = useState(() => window.innerWidth < breakpointPx)
  useEffect(() => {
    const mq = window.matchMedia(`(max-width: ${breakpointPx - 1}px)`)
    const handler = () => setIsMobile(mq.matches)
    handler()
    mq.addEventListener('change', handler)
    return () => mq.removeEventListener('change', handler)
  }, [breakpointPx])
  return isMobile
}

const navItems = [
  { to: '/', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/clientes', icon: Users, label: 'Clientes' },
  { to: '/vehiculos', icon: Car, label: 'Vehículos' },
  { to: '/citas', icon: Calendar, label: 'Citas' },
  { to: '/ordenes', icon: ClipboardList, label: 'Órdenes' },
  { to: '/productos', icon: Package, label: 'Inventario' },
  { to: '/servicios', icon: Wrench, label: 'Servicios' },
  { to: '/paquetes', icon: Boxes, label: 'Paquetes' },
  { to: '/empleados', icon: UserCog, label: 'Empleados' },
  { to: '/proveedores', icon: Truck, label: 'Proveedores' },
  { to: '/bodegas', icon: Warehouse, label: 'Bodegas' },
  { to: '/compras', icon: ShoppingCart, label: 'Compras' },
  { to: '/movimientos', icon: ArrowLeftRight, label: 'Movimientos' },
  { to: '/kardex', icon: BookOpen, label: 'Kardex' },
  { to: '/ia', icon: Bot, label: 'IA' },
  { to: '/parametrizacion', icon: Settings, label: 'Parametrización', adminOnly: true },
]

function useClock() {
  const [now, setNow] = useState(new Date())
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 30_000)
    return () => clearInterval(id)
  }, [])
  return now
}

export default function Layout() {
  const { user, logout, isAdmin, concesionarioId } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)
  const startBtnRef = useRef<HTMLButtonElement>(null)
  const clock = useClock()
  const isMobile = useIsMobile()

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  const isActive = (to: string) =>
    to === '/' ? location.pathname === '/' : location.pathname.startsWith(to)

  const itemsVisibles = navItems.filter(n => !n.adminOnly || isAdmin)
  const activeItem = itemsVisibles.find(n => isActive(n.to))

  // WHY: menú inicio (interacción tipo Windows XP) — se cierra al hacer clic
  // afuera o al elegir un módulo, igual que el Start Menu real.
  useEffect(() => {
    if (!menuOpen) return
    const onClickOutside = (e: MouseEvent) => {
      if (
        menuRef.current && !menuRef.current.contains(e.target as Node) &&
        startBtnRef.current && !startBtnRef.current.contains(e.target as Node)
      ) {
        setMenuOpen(false)
      }
    }
    const onEscape = (e: KeyboardEvent) => { if (e.key === 'Escape') setMenuOpen(false) }
    document.addEventListener('mousedown', onClickOutside)
    document.addEventListener('keydown', onEscape)
    return () => {
      document.removeEventListener('mousedown', onClickOutside)
      document.removeEventListener('keydown', onEscape)
    }
  }, [menuOpen])

  return (
    <div className="flex flex-col h-screen" style={{ background: '#ECEEF1' }}>

      {/* ── Contenido ── */}
      <main className="flex-1 overflow-y-auto p-4 lg:p-6" style={{ background: '#ECEEF1' }}>
        <Outlet />
      </main>

      {/* ── Menú de navegación (móvil: drawer lateral · desktop: popup estilo XP) ── */}
      {menuOpen && (isMobile ? (
        <div className="fixed inset-0 z-50 flex">
          <div
            className="absolute inset-0 animate-fadeIn"
            style={{ background: 'rgba(0,0,0,0.6)' }}
            onClick={() => setMenuOpen(false)}
          />
          <div
            ref={menuRef}
            className="mobile-nav-drawer animate-slideInLeft relative z-10 w-[82%] max-w-xs h-full flex flex-col"
            style={{ background: '#151719', borderRight: '1px solid rgba(164,165,166,0.15)' }}
          >
            <div className="flex items-center justify-between gap-3 p-4" style={{ borderBottom: '1px solid rgba(164,165,166,0.15)' }}>
              <div className="flex items-center gap-3 min-w-0">
                <div
                  className="w-11 h-11 rounded-full flex items-center justify-center text-base font-bold text-white shrink-0"
                  style={{ background: '#3B82F6' }}
                >
                  {user?.nombre_completo[0] ?? 'U'}
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-bold text-white truncate">{user?.nombre_completo}</p>
                  <p className="text-xs" style={{ color: '#A4A5A6' }}>{isAdmin ? 'Administrador' : 'Usuario'}</p>
                </div>
              </div>
              <button
                onClick={() => setMenuOpen(false)}
                className="p-2 rounded-lg transition-colors shrink-0 hover:bg-white/10"
                style={{ color: '#A4A5A6' }}
              >
                <X size={18} />
              </button>
            </div>

            <nav className="flex-1 overflow-y-auto py-2">
              {itemsVisibles.map(({ to, icon: Icon, label }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === '/'}
                  onClick={() => setMenuOpen(false)}
                  className="flex items-center gap-3 px-4 py-3.5 text-base transition-colors"
                  style={isActive(to)
                    ? { color: '#ffffff', background: 'rgba(59,130,246,0.15)' }
                    : { color: '#A4A5A6' }}
                >
                  <div
                    className="w-8 h-8 rounded-md flex items-center justify-center shrink-0"
                    style={{ background: 'rgba(59,130,246,0.18)' }}
                  >
                    <Icon size={17} style={{ color: '#60A5FA' }} />
                  </div>
                  {label}
                </NavLink>
              ))}
            </nav>

            <div className="p-3" style={{ borderTop: '1px solid rgba(120,125,130,0.15)' }}>
              <button
                onClick={handleLogout}
                className="w-full flex items-center gap-3 px-4 py-3.5 rounded-lg text-base transition-colors hover:bg-white/5"
                style={{ color: '#F87171' }}
              >
                <div
                  className="w-8 h-8 rounded-md flex items-center justify-center shrink-0"
                  style={{ background: 'rgba(239,68,68,0.15)' }}
                >
                  <LogOut size={17} style={{ color: '#F87171' }} />
                </div>
                Cerrar sesión
              </button>
            </div>
          </div>
        </div>
      ) : (
        <div
          ref={menuRef}
          className="xp-start-menu animate-fadeIn fixed bottom-[52px] left-2 z-50 w-72 flex flex-col"
          style={{ maxHeight: 'calc(100vh - 80px)' }}
        >
          <div className="xp-start-menu-header flex items-center gap-3">
            <div
              className="w-10 h-10 rounded-full flex items-center justify-center text-sm font-bold text-white shrink-0"
              style={{ background: 'rgba(255,255,255,0.25)', border: '2px solid rgba(255,255,255,0.6)' }}
            >
              {user?.nombre_completo[0] ?? 'U'}
            </div>
            <div className="min-w-0">
              <p className="text-sm font-bold text-white truncate">{user?.nombre_completo}</p>
              <p className="text-[11px] text-white/80">{isAdmin ? 'Administrador' : 'Usuario'}</p>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto py-1">
            {itemsVisibles.map(({ to, icon: Icon, label }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                onClick={() => setMenuOpen(false)}
                className={`xp-start-menu-item ${isActive(to) ? 'xp-active' : ''}`}
              >
                <div
                  className="w-7 h-7 rounded-md flex items-center justify-center shrink-0"
                  style={{ background: 'rgba(59,130,246,0.18)' }}
                >
                  <Icon size={16} style={{ color: '#60A5FA' }} />
                </div>
                {label}
              </NavLink>
            ))}
          </div>

          <div className="xp-start-menu-footer">
            <button
              onClick={handleLogout}
              className="xp-start-menu-item w-full rounded-md"
              style={{ color: '#F87171' }}
            >
              <div
                className="w-7 h-7 rounded-md flex items-center justify-center shrink-0"
                style={{ background: 'rgba(239,68,68,0.15)' }}
              >
                <LogOut size={16} style={{ color: '#F87171' }} />
              </div>
              Cerrar sesión
            </button>
          </div>
        </div>
      ))}

      {/* ── Taskbar (estilo Windows XP) ── */}
      <footer className="xp-taskbar shrink-0 flex items-center gap-2 px-2" style={{ height: '48px' }}>
        <button
          ref={startBtnRef}
          onClick={() => setMenuOpen(v => !v)}
          className={`xp-start-btn ${menuOpen ? 'xp-pressed' : ''}`}
        >
          <div
            className="w-5 h-5 rounded flex items-center justify-center shrink-0"
            style={{ background: 'rgba(255,255,255,0.25)' }}
          >
            {/* WHY: antes BrandLogo (logo.png, con fondo blanco, pensado
                para tamaños grandes en Login/PortalCotizacion) — a este
                tamaño (13px) se veía como una mancha. El favicon real
                (fondo transparente, ver public/favicon.png) está pensado
                para verse nítido en íconos pequeños. */}
            <img src="/favicon.png" alt="CCV" className="w-full h-full object-contain" />
          </div>
          <span className="hidden sm:inline">Inicio</span>
          <MenuIcon size={14} className="sm:hidden" />
        </button>

        <div className="w-px h-6 shrink-0" style={{ background: 'rgba(120,125,130,0.2)' }} />

        {/* "Ventana" activa (módulo actual), estilo botón de taskbar */}
        {activeItem && (
          <div className="xp-taskbar-item xp-active min-w-0 max-w-[220px]">
            <activeItem.icon size={14} className="shrink-0" style={{ color: '#60A5FA' }} />
            <span className="truncate">{activeItem.label}</span>
          </div>
        )}

        <div className="flex-1" />

        {/* Bandeja del sistema */}
        <div className="xp-systray shrink-0">
          <span className="hidden md:inline text-white/70">{branding.appName}</span>
          <ConcesionarioActualBadge concesionarioId={concesionarioId} />
          <span className="hidden sm:inline text-white/50">
            {clock.toLocaleTimeString('es-CO', { hour: '2-digit', minute: '2-digit' })}
          </span>
          <div
            className="w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-bold text-white shrink-0"
            style={{ background: '#3B82F6' }}
            title={user?.nombre_completo}
          >
            {user?.nombre_completo[0] ?? 'U'}
          </div>
        </div>
      </footer>
    </div>
  )
}
