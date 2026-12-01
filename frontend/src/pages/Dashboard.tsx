import { useQuery } from '@tanstack/react-query'
import { clientesApi, vehiculosApi, productosApi, ordenesApi, citasApi } from '../lib/api'
import { Users, Car, Package, ClipboardList, Calendar, Wrench, TrendingUp, ArrowRight, type LucideIcon } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'

function KpiCard({ title, value, icon: Icon, color, to, trend }: { title: string; value: string | number; icon: LucideIcon; color: string; to: string; trend?: string }) {
  return (
    <Link to={to} className="card hover:shadow-md transition-all duration-200 group p-5">
      <div className="flex items-start justify-between mb-4">
        <div className={`w-11 h-11 rounded-xl flex items-center justify-center ${color}`}>
          <Icon size={20} className="text-white" />
        </div>
        {trend && (
          <span className="flex items-center gap-1 text-xs font-medium px-2 py-1 rounded-full" style={{ color: '#10b981', background: 'rgba(16,185,129,0.12)' }}>
            <TrendingUp size={12} /> {trend}
          </span>
        )}
      </div>
      <p className="text-2xl font-bold text-white">{value}</p>
      <p className="text-sm mt-0.5" style={{ color: '#5B6167' }}>{title}</p>
      <div className="mt-3 flex items-center gap-1 text-xs text-corp-accent font-medium opacity-0 group-hover:opacity-100 transition-opacity">
        Ver detalle <ArrowRight size={12} />
      </div>
    </Link>
  )
}

function AlertCard({ title, items, to, icon: Icon }: { title: string; items: unknown[]; icon: LucideIcon; to: string }) {
  if (items.length === 0) return null
  return (
    <div className="card p-5 border-l-4 border-l-corp-warning">
      <div className="flex items-center gap-3 mb-3">
        <div className="w-9 h-9 rounded-lg flex items-center justify-center" style={{ background: 'rgba(245,158,11,0.12)' }}>
          <Icon size={18} className="text-corp-warning" />
        </div>
        <div>
          <h3 className="font-semibold text-white text-sm">{title}</h3>
          <p className="text-xs" style={{ color: '#5B6167' }}>{items.length} elementos requieren atención</p>
        </div>
        <span className="ml-auto badge badge-warning">{items.length}</span>
      </div>
      <Link to={to} className="flex items-center gap-1 text-sm text-corp-accent hover:underline font-medium">
        Ver todos <ArrowRight size={14} />
      </Link>
    </div>
  )
}

export default function Dashboard() {
  const { user } = useAuth()

  const { data: clientes } = useQuery({ queryKey: ['clientes-count'], queryFn: () => clientesApi.list(1, 1) })
  const { data: vehiculos } = useQuery({ queryKey: ['vehiculos-count'], queryFn: () => vehiculosApi.list({ page: 1, per_page: 1 }) })
  const { data: ordenes } = useQuery({ queryKey: ['ordenes-activas'], queryFn: () => ordenesApi.activas() })
  const { data: citasHoy } = useQuery({ queryKey: ['citas-hoy'], queryFn: () => citasApi.hoy() })
  const { data: bajoStock } = useQuery({ queryKey: ['bajo-stock'], queryFn: () => productosApi.bajoStock() })
  const { data: pendientesServicio } = useQuery({ queryKey: ['pendientes-servicio'], queryFn: () => vehiculosApi.pendientesServicio() })

  const hora = new Date().getHours()
  const saludo = hora < 12 ? 'Buenos días' : hora < 18 ? 'Buenas tardes' : 'Buenas noches'
  // WHY: toLocaleDateString('es-CO') devuelve el día en minúscula ("lunes")
  const fecha = new Date().toLocaleDateString('es-CO', { weekday: 'long', day: 'numeric', month: 'long' })
  const fechaCapitalizada = fecha.charAt(0).toUpperCase() + fecha.slice(1)

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="page-title text-2xl">{saludo}, {user?.nombre_completo.split(' ')[0]} </h1>
          <p className="page-subtitle text-sm mt-1">
            Resumen del taller — {fechaCapitalizada}
          </p>
        </div>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard title="Clientes" value={clientes?.data.meta.total ?? '—'} icon={Users} color="bg-blue-500" to="/clientes" />
        <KpiCard title="Vehículos" value={vehiculos?.data.meta.total ?? '—'} icon={Car} color="bg-emerald-500" to="/vehiculos" />
        <KpiCard title="Órdenes activas" value={ordenes?.data.data.length ?? '—'} icon={ClipboardList} color="bg-amber-500" to="/ordenes" />
        <KpiCard title="Citas hoy" value={citasHoy?.data.meta.total ?? '—'} icon={Calendar} color="bg-indigo-500" to="/citas" />
      </div>

      {/* Alertas */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <AlertCard title="Productos bajo stock" items={bajoStock?.data.data ?? []} icon={Package} to="/productos" />
        <AlertCard title="Vehículos pendientes de servicio" items={pendientesServicio?.data.data ?? []} icon={Wrench} to="/vehiculos" />
      </div>

      {/* Citas de hoy */}
      <div className="card">
        <div className="px-5 py-4 flex items-center justify-between" style={{ borderBottom: '1px solid rgba(120,125,130,0.12)' }}>
          <div>
            <h2 className="font-semibold text-white">Citas de hoy</h2>
            <p className="text-xs mt-0.5" style={{ color: '#5B6167' }}>Agenda del día</p>
          </div>
          <Link to="/citas" className="text-sm text-corp-accent hover:underline font-medium flex items-center gap-1">
            Ver agenda <ArrowRight size={14} />
          </Link>
        </div>
        <div>
          {citasHoy?.data.data.length === 0 && (
            <p className="text-sm text-center py-10" style={{ color: '#6B7280' }}>No hay citas programadas para hoy</p>
          )}
          {citasHoy?.data.data.slice(0, 5).map((cita) => (
            <div key={cita.id} className="px-5 py-3.5 flex items-center gap-4 transition-colors" style={{ borderBottom: '1px solid rgba(120,125,130,0.08)' }}
              onMouseEnter={e => (e.currentTarget.style.background = 'rgba(255,255,255,0.04)')}
              onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
            >
              <div className="text-center w-14 shrink-0">
                <p className="text-xs" style={{ color: '#5B6167' }}>{new Date(cita.fecha_hora).toLocaleDateString('es-CO', { day: '2-digit', month: 'short' })}</p>
                <p className="text-sm font-bold text-white">{new Date(cita.fecha_hora).toLocaleTimeString('es-CO', { hour: '2-digit', minute: '2-digit' })}</p>
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-white truncate">{cita.motivo_consulta ?? 'Servicio programado'}</p>
              </div>
              <span className={`badge ${
                cita.estado === 'confirmada' ? 'badge-success' :
                cita.estado === 'programada' ? 'badge-info' :
                cita.estado === 'en_proceso' ? 'badge-warning' :
                'badge-neutral'
              }`}>{cita.estado}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Órdenes activas */}
      <div className="card">
        <div className="px-5 py-4 flex items-center justify-between" style={{ borderBottom: '1px solid rgba(120,125,130,0.12)' }}>
          <div>
            <h2 className="font-semibold text-white">Órdenes en proceso</h2>
            <p className="text-xs mt-0.5" style={{ color: '#5B6167' }}>Trabajos activos</p>
          </div>
          <Link to="/ordenes" className="text-sm text-corp-accent hover:underline font-medium flex items-center gap-1">
            Ver todas <ArrowRight size={14} />
          </Link>
        </div>
        <div>
          {ordenes?.data.data.length === 0 && (
            <p className="text-sm text-center py-10" style={{ color: '#6B7280' }}>No hay órdenes activas</p>
          )}
          {ordenes?.data.data.slice(0, 5).map((orden) => (
            <Link key={orden.id} to={`/ordenes/${orden.id}`} className="px-5 py-3.5 flex items-center gap-4 transition-colors" style={{ borderBottom: '1px solid rgba(120,125,130,0.08)', display: 'flex' }}
              onMouseEnter={e => (e.currentTarget.style.background = 'rgba(255,255,255,0.04)')}
              onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
            >
              <span className="mono text-corp-accent text-sm font-medium">{orden.numero_orden}</span>
              <span className="flex-1 text-sm truncate" style={{ color: '#5B6167' }}>{orden.cliente_nombre} · {orden.vehiculo_placa}</span>
              <span className={`badge ${
                orden.estado === 'en_reparacion' ? 'badge-warning' :
                orden.estado === 'pendiente_aprobacion' ? 'badge-danger' :
                orden.estado === 'pendiente_repuestos' ? 'badge-danger' :
                orden.estado === 'lista_entrega' || orden.estado === 'entregada' ? 'badge-success' :
                'badge-neutral'
              }`}>{orden.estado.replace(/_/g, ' ')}</span>
            </Link>
          ))}
        </div>
      </div>
    </div>
  )
}
