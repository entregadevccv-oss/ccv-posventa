# Layout de Admin + Taskbar estilo Windows XP — Pit Stop IA

> **Propósito:** portar el shell de navegación (layout de admin + barra inferior tipo Windows XP
> con menú inicio) a otro proyecto React. Complementa `docs/UI_DESIGN_SYSTEM.md` (colores,
> componentes base) — este documento cubre específicamente el **layout de la aplicación**, no los
> componentes de formulario/tabla.

---

## 1. Concepto

En vez de un sidebar o topbar tradicional, el panel de administración usa una **barra de tareas
fija en la parte inferior de la pantalla**, con un **botón "Inicio" que abre un menú popup hacia
arriba** — igual que Windows XP. El contenido de cada módulo ocupa el 100% del alto restante,
scrolleable de forma independiente.

Piezas:
1. **Contenedor raíz** — columna flex de altura completa (`h-screen`), fondo `#00010D`.
2. **`<main>`** — área de contenido con scroll propio (`flex-1 overflow-y-auto`), donde se
   renderiza cada página/módulo (`<Outlet />` de React Router, o el children de tu router).
3. **Taskbar (`<footer>`)** — franja fija de 48px de alto, con: botón Inicio | separador |
   "ventana activa" (módulo actual) | spacer | bandeja del sistema (nombre app, reloj, avatar).
4. **Start Menu** — popup que aparece **encima** de la taskbar (`bottom-[52px]`), con header de
   usuario, lista de módulos, y footer con "Cerrar sesión". Se cierra al hacer clic afuera o con
   Escape — igual que el Start Menu real de XP.

Este layout es agnóstico del dominio — solo necesita una lista de `navItems` (ruta + ícono +
label) y un contrato mínimo de autenticación (ver sección 4).

---

## 2. CSS requerido

Ya debe existir la paleta base de `docs/UI_DESIGN_SYSTEM.md` (sección 3, tokens `--color-corp-*`).
Agregar este bloque dentro de `@layer components { }` en el CSS principal:

```css
/* ─── Navegación estilo Windows XP (taskbar + menú inicio) ──────────
   Misma paleta corporativa (#00010D/#202426/#3B82F6), con bordes en
   relieve (bevel) para evocar el look clásico de XP. */
.xp-taskbar {
  background: linear-gradient(180deg, #2A2E32 0%, #16181A 100%);
  border-top: 1px solid rgba(164, 165, 166, 0.25);
  box-shadow: 0 -1px 6px rgba(0, 0, 0, 0.4);
}

.xp-start-btn {
  @apply flex items-center gap-2 font-bold text-sm text-white cursor-pointer select-none;
  padding: 0.4rem 1.1rem 0.4rem 0.75rem;
  border-radius: 0 12px 12px 0;
  background: linear-gradient(180deg, #5B9DFB 0%, #3B82F6 45%, #2563EB 100%);
  border: 1px solid #1E3A8A;
  border-left: none;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.4), 0 1px 2px rgba(0, 0, 0, 0.5);
  transition: filter 0.1s ease-out;
}

.xp-start-btn:hover {
  filter: brightness(1.08);
}

.xp-start-btn.xp-pressed {
  background: linear-gradient(180deg, #2563EB 0%, #3B82F6 100%);
  box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.6);
}

.xp-taskbar-item {
  @apply flex items-center gap-2 text-xs font-medium text-white cursor-pointer;
  padding: 0.35rem 0.75rem;
  border-radius: 4px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(164, 165, 166, 0.15);
}

.xp-taskbar-item.xp-active {
  background: rgba(59, 130, 246, 0.25);
  border: 1px solid rgba(59, 130, 246, 0.5);
  box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.5);
}

.xp-systray {
  @apply flex items-center gap-3 text-xs;
  padding: 0.3rem 0.75rem;
  border-radius: 4px;
  background: rgba(0, 0, 0, 0.35);
  border: 1px solid rgba(164, 165, 166, 0.15);
  box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.5);
}

.xp-start-menu {
  background: #202426;
  border: 1px solid #3B82F6;
  border-radius: 10px 10px 4px 4px;
  box-shadow: 0 8px 28px rgba(0, 0, 0, 0.65), 0 0 0 3px rgba(59, 130, 246, 0.15);
  overflow: hidden;
}

.xp-start-menu-header {
  background: linear-gradient(90deg, #2563EB 0%, #3B82F6 60%, #5B9DFB 100%);
  padding: 0.85rem 1rem;
}

.xp-start-menu-item {
  @apply flex items-center gap-3 text-sm text-white cursor-pointer;
  padding: 0.55rem 1rem;
  transition: background 0.1s ease-out;
}

.xp-start-menu-item:hover,
.xp-start-menu-item.xp-active {
  background: linear-gradient(90deg, rgba(59, 130, 246, 0.35), rgba(59, 130, 246, 0.15));
}

.xp-start-menu-footer {
  background: rgba(0, 0, 0, 0.25);
  border-top: 1px solid rgba(164, 165, 166, 0.15);
  padding: 0.5rem;
}
```

Y la animación de entrada del menú (de `docs/UI_DESIGN_SYSTEM.md` sección 5.9, por si no se copió):

```css
@keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }
.animate-fadeIn { animation: fadeIn 0.2s ease-out; }
```

---

## 3. Dependencias

- `lucide-react` — íconos. Este layout usa `Menu` (ícono hamburguesa, fallback en móvil) y
  `LogOut`; los demás íconos vienen de tu lista de `navItems`.
- `react-router-dom` — `NavLink`, `useNavigate`, `useLocation`, `<Outlet />`. Si tu proyecto usa
  otro router, adaptar esos 4 hooks/componentes a su equivalente (la lógica de "ruta activa" es lo
  único que depende de React Router).

---

## 4. Componente completo (`Layout.tsx`)

Versión genérica — reemplaza los `navItems`, el logo y el hook de auth por los del proyecto
destino. Los únicos contratos externos son:

- **`navItems: { to: string; icon: LucideIcon; label: string }[]`** — tu lista de módulos.
- **Un hook de auth** que exponga `{ user: { nombre_completo: string } | null, isAdmin: boolean, logout(): void }`.
  Si tu proyecto no tiene rol admin, quitar simplemente la línea/uso de `isAdmin`.
- **Un componente de logo** (opcional) — o reemplazar por un ícono fijo de Lucide.

```tsx
import { NavLink, Outlet, useNavigate, useLocation } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext' // ajustar al hook de auth del proyecto
import { LogOut, Menu as MenuIcon, type LucideIcon } from 'lucide-react'
import { useState, useEffect, useRef } from 'react'
import BrandLogo from './BrandLogo' // opcional — o un ícono fijo

interface NavItem {
  to: string
  icon: LucideIcon
  label: string
}

// WHY: ajustar esta lista a los módulos reales del proyecto destino.
const navItems: NavItem[] = [
  // { to: '/', icon: LayoutDashboard, label: 'Dashboard' },
  // { to: '/modulo-x', icon: SomeIcon, label: 'Módulo X' },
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
  const { user, logout, isAdmin } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)
  const startBtnRef = useRef<HTMLButtonElement>(null)
  const clock = useClock()

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  const isActive = (to: string) =>
    to === '/' ? location.pathname === '/' : location.pathname.startsWith(to)

  const activeItem = navItems.find(n => isActive(n.to))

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
    <div className="flex flex-col h-screen" style={{ background: '#00010D' }}>

      {/* ── Contenido ── */}
      <main className="flex-1 overflow-y-auto p-4 lg:p-6" style={{ background: '#00010D' }}>
        <Outlet />
      </main>

      {/* ── Menú inicio (popup, estilo Windows XP) ── */}
      {menuOpen && (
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
            {navItems.map(({ to, icon: Icon, label }) => (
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
      )}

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
            <BrandLogo size={13} fallbackClassName="text-white" />
          </div>
          <span className="hidden sm:inline">Inicio</span>
          <MenuIcon size={14} className="sm:hidden" />
        </button>

        <div className="w-px h-6 shrink-0" style={{ background: 'rgba(164,165,166,0.2)' }} />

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
          <span className="hidden md:inline text-white/70">Nombre App</span>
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
```

---

## 5. Componente de logo con fallback (opcional pero recomendado)

Patrón usado para que el logo de marca sea configurable (vía `branding.ts`, ver
`docs/UI_DESIGN_SYSTEM.md` sección 7) y caiga a un ícono genérico si la imagen no carga:

```tsx
import { useState } from 'react'
import { Wrench } from 'lucide-react' // reemplazar por el ícono de fallback que prefieras
import { branding } from '../config/branding'

interface BrandLogoProps {
  size?: number
  className?: string
  fallbackClassName?: string
}

export default function BrandLogo({ size = 28, className = '', fallbackClassName = '' }: BrandLogoProps) {
  const [error, setError] = useState(false)

  if (error) {
    return <Wrench size={size} className={fallbackClassName} />
  }

  return (
    <img
      src={branding.logoUrl}
      alt={branding.appName}
      onError={() => setError(true)}
      className={`object-contain ${className}`}
      style={{ width: size, height: size }}
    />
  )
}
```

Si el proyecto destino no necesita logo configurable, se puede eliminar este componente y usar
directamente un ícono fijo de `lucide-react` en el botón Inicio y en el avatar del menú.

---

## 6. Contrato de autenticación esperado

El layout solo necesita esto del hook de auth (adaptar nombres a lo que ya tenga el proyecto):

```ts
interface AuthContract {
  user: { nombre_completo: string } | null
  isAdmin: boolean       // opcional — quitar si no hay roles
  logout: () => void
}
```

Si el proyecto destino maneja roles distintos a admin/usuario, reemplazar la línea
`{isAdmin ? 'Administrador' : 'Usuario'}` por el label de rol correspondiente.

---

## 7. Notas de comportamiento (no obvias)

- El Start Menu se posiciona con `bottom-[52px]` (48px de la taskbar + 4px de aire) — si cambias
  la altura de la taskbar (`height: '48px'` en el footer), ajustar este valor a juego.
- Cierre por clic-afuera compara contra dos refs (`menuRef` y `startBtnRef`) para que clickear el
  propio botón "Inicio" mientras el menú está abierto lo **cierre** (toggle) en vez de que el
  listener de clic-afuera lo cierre y el `onClick` del botón lo vuelva a abrir en el mismo evento.
- El reloj se actualiza cada 30s (no cada segundo) — de sobra para mostrar hora:minuto sin
  re-renderizar el layout completo con más frecuencia de la necesaria.
- `activeItem` se deriva de la URL actual comparando prefijos (`location.pathname.startsWith(to)`),
  no de estado propio — así cualquier navegación (breadcrumbs, links internos, back/forward del
  navegador) mantiene la "ventana activa" de la taskbar sincronizada sin código adicional.

---

## 8. Checklist de adopción

1. Tener ya instalado el sistema de diseño base (`docs/UI_DESIGN_SYSTEM.md`, especialmente los
   tokens `@theme` y `.animate-fadeIn`).
2. Copiar el CSS de la sección 2 a `@layer components`.
3. Copiar `Layout.tsx` (sección 4) y reemplazar `navItems`, el hook de auth y el logo por los del
   proyecto destino.
4. (Opcional) copiar `BrandLogo.tsx` (sección 5) si se quiere logo configurable con fallback.
5. Montar `<Layout />` como layout raíz de las rutas autenticadas (ej. una ruta padre en
   `react-router` que envuelva todas las rutas del panel con `<Layout>` y `<Outlet />` dentro).
