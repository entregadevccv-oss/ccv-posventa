import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { useQuery, useMutation } from '@tanstack/react-query'
import { portalClienteApi, type LineaAprobacion } from '../lib/api'
import { Loader2, CheckCircle2, XCircle, Wrench, Package, AlertTriangle, PartyPopper } from 'lucide-react'
import BrandLogo from '../components/BrandLogo'
import { branding } from '../config/branding'

// WHY: portal público sin login — un cliente del taller accede vía link
// mágico de WhatsApp, nunca tiene sesión en la app. Ruta montada fuera
// del Layout/ProtectedRoute (ver App.tsx) y usa `portalApi` (sin los
// interceptores de sesión del cliente axios autenticado).

function Frame({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen flex items-center justify-center p-4" style={{ background: '#ECEEF1' }}>
      <div className="w-full max-w-lg">
        <div className="text-center mb-6">
          <div className="accent-icon-box w-14 h-14 rounded-2xl flex items-center justify-center mx-auto mb-3" style={{ background: '#3B82F6' }}>
            <BrandLogo size={32} fallbackClassName="text-white" />
          </div>
          <h1 className="text-xl font-bold text-white">{branding.appName}</h1>
          <p className="text-sm mt-0.5" style={{ color: '#5B6167' }}>{branding.companyName}</p>
        </div>
        <div className="rounded-2xl p-6" style={{ background: '#FFFFFF', border: '1px solid rgba(120,125,130,0.15)' }}>
          {children}
        </div>
      </div>
    </div>
  )
}

function MensajeEstado({ icon, titulo, detalle }: { icon: React.ReactNode; titulo: string; detalle: string }) {
  return (
    <div className="text-center py-6">
      <div className="mx-auto mb-3 w-fit">{icon}</div>
      <p className="text-white font-semibold mb-1">{titulo}</p>
      <p className="text-sm" style={{ color: '#5B6167' }}>{detalle}</p>
    </div>
  )
}

export default function PortalCotizacion() {
  const { token } = useParams<{ token: string }>()
  const [seleccion, setSeleccion] = useState<Record<string, boolean>>({})
  const [inicializado, setInicializado] = useState(false)

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['portal-cotizacion', token],
    queryFn: () => portalClienteApi.verCotizacion(token ?? ''),
    enabled: !!token,
    retry: false,
  })

  const confirmarMutation = useMutation({
    mutationFn: (aprobaciones: LineaAprobacion[]) => portalClienteApi.confirmarCotizacion(token ?? '', aprobaciones),
    onSuccess: () => refetch(),
  })

  const cotizacion = data?.data.data

  // WHY: inicializa el checklist con todo pre-marcado como aprobado la
  // primera vez que llegan los datos — el cliente destilda lo que rechaza.
  if (cotizacion && !inicializado) {
    const inicial: Record<string, boolean> = {}
    cotizacion.mano_obra.forEach(m => { inicial[`mano_obra:${m.id}`] = true })
    cotizacion.servicios.forEach(s => { inicial[`servicio:${s.id}`] = true })
    cotizacion.productos.forEach(p => { inicial[`producto:${p.id}`] = true })
    setSeleccion(inicial)
    setInicializado(true)
  }

  const toggle = (clave: string) => setSeleccion(s => ({ ...s, [clave]: !s[clave] }))

  const enviar = () => {
    if (!cotizacion) return
    const aprobaciones: LineaAprobacion[] = [
      ...cotizacion.mano_obra.map(m => ({ tipo: 'mano_obra' as const, id: m.id, aprobado: !!seleccion[`mano_obra:${m.id}`] })),
      ...cotizacion.servicios.map(s => ({ tipo: 'servicio' as const, id: s.id, aprobado: !!seleccion[`servicio:${s.id}`] })),
      ...cotizacion.productos.map(p => ({ tipo: 'producto' as const, id: p.id, aprobado: !!seleccion[`producto:${p.id}`] })),
    ]
    confirmarMutation.mutate(aprobaciones)
  }

  if (isLoading) {
    return (
      <Frame>
        <div className="text-center py-10" style={{ color: '#5B6167' }}>
          <Loader2 className="animate-spin inline mr-2" size={18} /> Cargando cotización...
        </div>
      </Frame>
    )
  }

  if (error || !cotizacion) {
    const detalle = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      ?? 'Este link no es válido o ya venció. Contacta al taller para uno nuevo.'
    return (
      <Frame>
        <MensajeEstado
          icon={<AlertTriangle size={40} style={{ color: '#EF4444' }} />}
          titulo="No pudimos abrir esta cotización"
          detalle={detalle}
        />
      </Frame>
    )
  }

  if (confirmarMutation.isSuccess) {
    const resultado = confirmarMutation.data.data.data
    return (
      <Frame>
        <MensajeEstado
          icon={<PartyPopper size={40} style={{ color: '#22C55E' }} />}
          titulo="¡Gracias por tu respuesta!"
          detalle={`Orden ${resultado.numero_orden}: ${resultado.lineas_aprobadas} línea(s) aprobada(s), ${resultado.lineas_rechazadas} rechazada(s). El taller ya fue notificado.`}
        />
      </Frame>
    )
  }

  if (cotizacion.ya_confirmada) {
    return (
      <Frame>
        <MensajeEstado
          icon={<CheckCircle2 size={40} style={{ color: '#22C55E' }} />}
          titulo="Ya confirmaste esta cotización"
          detalle={`Orden ${cotizacion.numero_orden} — si necesitas cambiar algo, contacta al taller directamente.`}
        />
      </Frame>
    )
  }

  return (
    <Frame>
      <div className="mb-4">
        <p className="text-xs" style={{ color: '#6B7280' }}>Orden {cotizacion.numero_orden}</p>
        <h2 className="text-lg font-bold text-white mt-0.5">{cotizacion.vehiculo_descripcion}</h2>
        <p className="text-sm mt-1" style={{ color: '#5B6167' }}>{cotizacion.motivo_ingreso}</p>
      </div>

      <p className="text-sm mb-3" style={{ color: '#5B6167' }}>
        Revisa los servicios y repuestos cotizados. Desmarca lo que no autorizas y confirma al final.
      </p>

      {cotizacion.mano_obra.length > 0 && (
        <div className="mb-4">
          <h3 className="text-xs font-semibold uppercase tracking-wide mb-2 flex items-center gap-1.5" style={{ color: '#6B7280' }}>
            <Wrench size={13} /> Mano de obra
          </h3>
          <div className="space-y-1.5">
            {cotizacion.mano_obra.map(m => (
              <label key={m.id} className="flex items-center justify-between gap-3 py-2.5 px-3 rounded-lg cursor-pointer text-sm" style={{ background: '#E4E7EB' }}>
                <span className="flex items-center gap-2.5">
                  <input type="checkbox" checked={!!seleccion[`mano_obra:${m.id}`]} onChange={() => toggle(`mano_obra:${m.id}`)} />
                  <span className="text-white">{m.descripcion}</span>
                </span>
                <span style={{ color: '#5B6167' }}>${parseFloat(m.valor_final_aplicado).toLocaleString()}</span>
              </label>
            ))}
          </div>
        </div>
      )}

      {cotizacion.servicios.length > 0 && (
        <div className="mb-4">
          <h3 className="text-xs font-semibold uppercase tracking-wide mb-2 flex items-center gap-1.5" style={{ color: '#6B7280' }}>
            <Wrench size={13} /> Servicios
          </h3>
          <div className="space-y-1.5">
            {cotizacion.servicios.map(s => (
              <label key={s.id} className="flex items-center justify-between gap-3 py-2.5 px-3 rounded-lg cursor-pointer text-sm" style={{ background: '#E4E7EB' }}>
                <span className="flex items-center gap-2.5">
                  <input type="checkbox" checked={!!seleccion[`servicio:${s.id}`]} onChange={() => toggle(`servicio:${s.id}`)} />
                  <span className="text-white">{s.descripcion} x{s.cantidad}</span>
                </span>
                <span style={{ color: '#5B6167' }}>${parseFloat(s.subtotal).toLocaleString()}</span>
              </label>
            ))}
          </div>
        </div>
      )}

      {cotizacion.productos.length > 0 && (
        <div className="mb-4">
          <h3 className="text-xs font-semibold uppercase tracking-wide mb-2 flex items-center gap-1.5" style={{ color: '#6B7280' }}>
            <Package size={13} /> Repuestos
          </h3>
          <div className="space-y-1.5">
            {cotizacion.productos.map(p => (
              <label key={p.id} className="flex items-center justify-between gap-3 py-2.5 px-3 rounded-lg cursor-pointer text-sm" style={{ background: '#E4E7EB' }}>
                <span className="flex items-center gap-2.5">
                  <input type="checkbox" checked={!!seleccion[`producto:${p.id}`]} onChange={() => toggle(`producto:${p.id}`)} />
                  <span className="text-white">{p.descripcion} x{p.cantidad}</span>
                </span>
                <span style={{ color: '#5B6167' }}>${parseFloat(p.subtotal).toLocaleString()}</span>
              </label>
            ))}
          </div>
        </div>
      )}

      <div className="pt-3 space-y-1 text-sm" style={{ borderTop: '1px solid rgba(120,125,130,0.15)' }}>
        <div className="flex justify-between" style={{ color: '#5B6167' }}><span>Mano de obra</span><span>${parseFloat(cotizacion.total_mano_obra).toLocaleString()}</span></div>
        <div className="flex justify-between" style={{ color: '#5B6167' }}><span>Repuestos</span><span>${parseFloat(cotizacion.total_repuestos).toLocaleString()}</span></div>
      </div>

      {confirmarMutation.isError && (
        <p className="text-sm mt-3 px-3 py-2 rounded-lg flex items-center gap-2" style={{ background: 'rgba(239,68,68,0.1)', color: '#DC2626' }}>
          <XCircle size={14} /> {(confirmarMutation.error as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? 'No se pudo enviar tu respuesta.'}
        </p>
      )}

      <button onClick={enviar} disabled={confirmarMutation.isPending} className="w-full btn-primary flex items-center justify-center gap-2 py-3 mt-4">
        {confirmarMutation.isPending ? <><Loader2 size={16} className="animate-spin" /> Enviando...</> : 'Confirmar mi respuesta'}
      </button>
    </Frame>
  )
}
