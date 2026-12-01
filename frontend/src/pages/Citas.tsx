import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  citasApi, clientesApi, vehiculosApi, serviciosApi, empleadosApi, apiErrorMessage,
  type Cita, type CitaCreate, type DisponibilidadSlot,
} from '../lib/api'
import { Plus, Loader2, X, Check, Ban, Clock, Calendar, ChevronLeft, ChevronRight, CalendarDays, List, RotateCcw } from 'lucide-react'

function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  return (
    <div className="modal-overlay">
      <div className="modal-box w-full max-w-xl">
        <div className="modal-header">
          <h2 className="modal-title">{title}</h2>
          <button onClick={onClose} className="btn-ghost p-1.5 rounded-lg transition-colors"><X size={18} /></button>
        </div>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  )
}

function NuevaCitaForm({ onSubmit, loading, error, initial }: {
  onSubmit: (d: CitaCreate) => void
  loading: boolean
  error: unknown
  initial?: { fecha_hora?: string; tecnico_id?: string }
}) {
  const { data: clientes } = useQuery({ queryKey: ['clientes-select'], queryFn: () => clientesApi.list(1, 100) })
  const { data: servicios } = useQuery({ queryKey: ['servicios-select'], queryFn: () => serviciosApi.list({ activo: true }) })
  const { data: empleados } = useQuery({ queryKey: ['empleados-disponibles'], queryFn: () => empleadosApi.disponibles() })
  const [clienteId, setClienteId] = useState('')
  const { data: vehiculos } = useQuery({
    queryKey: ['vehiculos-cliente', clienteId],
    queryFn: () => vehiculosApi.list({ cliente_id: clienteId, per_page: 100 }),
    enabled: !!clienteId,
  })
  const [form, setForm] = useState<CitaCreate>({
    cliente_id: '', vehiculo_id: '', servicio_id: '',
    fecha_hora: initial?.fecha_hora ?? '', duracion_estimada_horas: 1, motivo_consulta: '',
    tecnico_id: initial?.tecnico_id || undefined,
  })
  // WHY: input de solo digitación (sin spinners) para duración — se mantiene
  // como texto aparte porque mientras se escribe "1." el valor numérico
  // parseado (1) no debe pisar lo que el usuario todavía está tecleando.
  const [duracionTexto, setDuracionTexto] = useState('1')

  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit({ ...form, cliente_id: clienteId }) }} className="space-y-4">
      <div>
        <label className="form-label">Cliente *</label>
        <select value={clienteId} onChange={(e) => { setClienteId(e.target.value); setForm(f => ({ ...f, vehiculo_id: '' })) }} required className="input">
          <option value="">Seleccionar cliente...</option>
          {clientes?.data.data.map(c => <option key={c.id} value={c.id}>{c.razon_social}</option>)}
        </select>
      </div>
      <div>
        <label className="form-label">Vehículo *</label>
        <select value={form.vehiculo_id} onChange={(e) => setForm(f => ({ ...f, vehiculo_id: e.target.value }))} required disabled={!clienteId} className="input">
          <option value="">Seleccionar vehículo...</option>
          {vehiculos?.data.data.map(v => <option key={v.id} value={v.id}>{v.descripcion_completa}</option>)}
        </select>
      </div>
      <div>
        <label className="form-label">Servicio *</label>
        <select value={form.servicio_id} onChange={(e) => setForm(f => ({ ...f, servicio_id: e.target.value }))} required className="input">
          <option value="">Seleccionar servicio...</option>
          {servicios?.data.data.map(s => <option key={s.id} value={s.id}>{s.nombre} ({s.tiempo_estimado_horas}h)</option>)}
        </select>
      </div>
      <div>
        <label className="form-label">Técnico asignado</label>
        <select value={form.tecnico_id ?? ''} onChange={(e) => setForm(f => ({ ...f, tecnico_id: e.target.value || undefined }))} className="input">
          <option value="">Sin asignar</option>
          {empleados?.data.data.map(e => <option key={e.id} value={e.id}>{e.nombre_completo}</option>)}
        </select>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Fecha y hora *</label>
          <input type="datetime-local" value={form.fecha_hora} onChange={(e) => setForm(f => ({ ...f, fecha_hora: e.target.value }))} required className="input" />
        </div>
        <div>
          <label className="form-label">Duración (horas) *</label>
          <input
            type="text" inputMode="decimal"
            value={duracionTexto}
            onChange={(e) => {
              const texto = e.target.value.replace(/[^0-9.]/g, '').replace(/(\..*)\./g, '$1')
              setDuracionTexto(texto)
              const val = parseFloat(texto)
              if (!isNaN(val)) setForm(f => ({ ...f, duracion_estimada_horas: val }))
            }}
            onBlur={() => {
              const val = parseFloat(duracionTexto)
              const final = !isNaN(val) && val > 0 ? val : 1
              setDuracionTexto(String(final))
              setForm(f => ({ ...f, duracion_estimada_horas: final }))
            }}
            required className="input"
          />
          <p className="text-xs mt-1" style={{ color: '#6B7280' }}>
            Solo informativa — la cita agenda la recepción del vehículo, no bloquea el horario.
          </p>
        </div>
      </div>
      <div>
        <label className="form-label">Motivo de la cita</label>
        <textarea value={form.motivo_consulta} onChange={(e) => setForm(f => ({ ...f, motivo_consulta: e.target.value }))} rows={2} className="input resize-none" placeholder="Describe el problema o servicio..." />
      </div>
      {error != null && (
        <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(error, 'No se pudo agendar la cita')}</p>
      )}
      <button type="submit" disabled={loading} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {loading ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Agendar cita'}
      </button>
    </form>
  )
}

function ReprogramarForm({ cita, onCancel, onSubmit, loading }: {
  cita: Cita
  onCancel: () => void
  onSubmit: (data: { nueva_fecha_hora: string; motivo?: string }) => void
  loading: boolean
}) {
  const [fecha, setFecha] = useState(cita.fecha_hora.slice(0, 16))
  const [motivo, setMotivo] = useState('')

  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit({ nueva_fecha_hora: fecha, motivo: motivo || undefined }) }} className="space-y-3">
      <div>
        <label className="form-label">Nueva fecha y hora *</label>
        <input type="datetime-local" value={fecha} onChange={(e) => setFecha(e.target.value)} required className="input" />
      </div>
      <div>
        <label className="form-label">Motivo (opcional)</label>
        <input value={motivo} onChange={(e) => setMotivo(e.target.value)} className="input" placeholder="Ej. cliente pidió otro día" />
      </div>
      <div className="flex gap-2">
        <button type="button" onClick={onCancel} className="btn-ghost flex-1 py-2.5 text-sm">Volver</button>
        <button type="submit" disabled={loading} className="btn-primary flex-1 py-2.5 text-sm flex items-center justify-center gap-2">
          {loading ? <Loader2 size={14} className="animate-spin" /> : <RotateCcw size={14} />} Reprogramar
        </button>
      </div>
    </form>
  )
}

const estadoColor: Record<string, string> = {
  agendada: 'badge-info',
  confirmada: 'badge-success',
  en_proceso: 'badge-warning',
  completada: 'badge-neutral',
  cancelada: 'badge-danger',
  no_show: 'badge-danger',
  reprogramada: 'badge-warning',
}
const ESTADOS = ['agendada', 'confirmada', 'en_proceso', 'completada', 'cancelada', 'no_show', 'reprogramada']

function CitaDetalleModal({ cita, onClose, onConfirmar, onCancelar, onReprogramar, confirmando, cancelando, reprogramando }: {
  cita: Cita
  onClose: () => void
  onConfirmar: () => void
  onCancelar: () => void
  onReprogramar: (data: { nueva_fecha_hora: string; motivo?: string }) => void
  confirmando: boolean
  cancelando: boolean
  reprogramando: boolean
}) {
  const [modo, setModo] = useState<'detalle' | 'reprogramar'>('detalle')
  const puedeConfirmar = cita.estado === 'agendada' || cita.estado === 'reprogramada'

  return (
    <Modal title="Detalle de la cita" onClose={onClose}>
      {modo === 'reprogramar' ? (
        <ReprogramarForm cita={cita} onCancel={() => setModo('detalle')} onSubmit={onReprogramar} loading={reprogramando} />
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div><p style={{ color: '#6B7280' }}>Cliente</p><p className="text-white mt-0.5">{cita.cliente_nombre}</p></div>
            <div><p style={{ color: '#6B7280' }}>Vehículo</p><p className="text-white mt-0.5">{cita.vehiculo_descripcion}</p></div>
            <div><p style={{ color: '#6B7280' }}>Servicio</p><p className="text-white mt-0.5">{cita.servicio_nombre}</p></div>
            <div><p style={{ color: '#6B7280' }}>Técnico</p><p className="text-white mt-0.5">{cita.tecnico_nombre ?? 'Sin asignar'}</p></div>
            <div><p style={{ color: '#6B7280' }}>Fecha y hora</p><p className="text-white mt-0.5">{new Date(cita.fecha_hora).toLocaleString('es-CO', { dateStyle: 'medium', timeStyle: 'short' })}</p></div>
            <div><p style={{ color: '#6B7280' }}>Duración</p><p className="text-white mt-0.5">{cita.duracion_estimada_horas}h</p></div>
          </div>
          {cita.motivo_consulta && (
            <div className="text-sm"><p style={{ color: '#6B7280' }}>Motivo</p><p className="text-white mt-0.5">{cita.motivo_consulta}</p></div>
          )}
          {cita.motivo_cancelacion && (
            <div className="text-sm"><p style={{ color: '#6B7280' }}>Motivo de cancelación</p><p className="text-white mt-0.5">{cita.motivo_cancelacion}</p></div>
          )}
          <span className={`badge ${estadoColor[cita.estado] ?? 'badge-neutral'}`}>{cita.estado.replace(/_/g, ' ')}</span>

          <div className="flex gap-2 pt-2">
            {puedeConfirmar && (
              <button onClick={onConfirmar} disabled={confirmando} className="btn-primary flex-1 text-sm py-2.5 flex items-center justify-center gap-2">
                {confirmando ? <Loader2 size={14} className="animate-spin" /> : <Check size={14} />} Confirmar
              </button>
            )}
            {cita.puede_cancelar && (
              <button onClick={() => setModo('reprogramar')} className="btn-ghost flex-1 text-sm py-2.5">Reprogramar</button>
            )}
            {cita.puede_cancelar && (
              <button onClick={onCancelar} disabled={cancelando} className="btn-ghost flex-1 text-sm py-2.5" style={{ color: '#EF4444' }}>
                {cancelando ? <Loader2 size={14} className="animate-spin inline" /> : 'Cancelar'}
              </button>
            )}
          </div>
        </div>
      )}
    </Modal>
  )
}

function hoyISO(): string {
  return new Date().toISOString().slice(0, 10)
}

interface Bloque {
  horaInicio: string
  horaFin: string
  disponible: boolean
  cita?: Cita
}

// WHY: la cita ocupa solo su franja fija de 15 min (SLOT_MINUTOS en el
// backend) — la duracion_estimada_horas es informativa y no bloquea el
// calendario (pedido explicito del usuario, ago 2026), ver WHY en
// CitaService._slot_ocupado.
const SLOT_MINUTOS_MS = 15 * 60000

function construirBloques(slots: DisponibilidadSlot[], citasDelDia: Cita[]): Bloque[] {
  const citaEnSlot = (horaInicioISO: string): Cita | undefined => {
    const inicio = new Date(horaInicioISO).getTime()
    return citasDelDia.find(c => {
      const cInicio = new Date(c.fecha_hora).getTime()
      return inicio >= cInicio && inicio < cInicio + SLOT_MINUTOS_MS
    })
  }

  const bloques: Bloque[] = []
  for (const s of slots) {
    const cita = s.disponible ? undefined : citaEnSlot(s.hora_inicio)
    const ultimo = bloques[bloques.length - 1]
    if (ultimo && !s.disponible && ultimo.cita && cita && ultimo.cita.id === cita.id) {
      ultimo.horaFin = s.hora_fin
    } else {
      bloques.push({ horaInicio: s.hora_inicio, horaFin: s.hora_fin, disponible: s.disponible, cita })
    }
  }
  return bloques
}

// WHY: calendario a la medida con Tailwind (sin librería nueva) — pedido
// explícito del usuario: "detallado calendario ... donde se valida
// disponibilidad para la recepción de vehículos con previa cita".
function CalendarioDia({ onReservarSlot, onSeleccionarCita }: {
  onReservarSlot: (horaInicioISO: string, tecnicoId: string) => void
  onSeleccionarCita: (cita: Cita) => void
}) {
  const [fecha, setFecha] = useState(hoyISO())
  const [tecnicoId, setTecnicoId] = useState('')
  const { data: tecnicos } = useQuery({ queryKey: ['empleados-disponibles'], queryFn: () => empleadosApi.disponibles() })

  const { data: slotsData, isLoading: loadingSlots } = useQuery({
    queryKey: ['disponibilidad', fecha, tecnicoId],
    queryFn: () => citasApi.disponibilidad(fecha, tecnicoId || undefined),
  })
  const { data: citasData, isLoading: loadingCitas } = useQuery({
    queryKey: ['citas-dia', fecha],
    queryFn: () => citasApi.list({ fecha_desde: `${fecha}T00:00:00`, fecha_hasta: `${fecha}T23:59:59`, per_page: 100 }),
  })

  const slots = slotsData?.data.data ?? []
  // WHY: citasApi.list() no filtra por estado -- si una cita se cancela y se
  // reagenda otra en el mismo horario, ambas caen en la misma ventana de 15
  // min y citaEnSlot() (más abajo) puede quedarse con la cancelada por orden
  // de array en vez de la vigente. El backend ya excluye 'cancelada' al
  // calcular qué slot está ocupado (_slot_ocupado/get_disponibilidad) -- se
  // replica el mismo criterio acá para no mostrar la cita equivocada.
  const citasDelDia = (citasData?.data.data ?? [])
    .filter(c => c.estado !== 'cancelada' && (!tecnicoId || c.tecnico_id === tecnicoId))
  const bloques = construirBloques(slots, citasDelDia)
  const cargando = loadingSlots || loadingCitas

  const cambiarDia = (delta: number) => {
    const d = new Date(`${fecha}T00:00:00`)
    d.setDate(d.getDate() + delta)
    setFecha(d.toISOString().slice(0, 10))
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 flex-wrap">
        <button onClick={() => cambiarDia(-1)} className="btn-ghost p-2 rounded-lg" title="Día anterior"><ChevronLeft size={16} /></button>
        <input type="date" value={fecha} onChange={(e) => setFecha(e.target.value)} className="input w-auto" />
        <button onClick={() => cambiarDia(1)} className="btn-ghost p-2 rounded-lg" title="Día siguiente"><ChevronRight size={16} /></button>
        <button onClick={() => setFecha(hoyISO())} className="btn-ghost text-xs px-3 py-2">Hoy</button>
        <select value={tecnicoId} onChange={(e) => setTecnicoId(e.target.value)} className="input w-auto sm:ml-auto">
          <option value="">Todos los técnicos</option>
          {tecnicos?.data.data.map(t => <option key={t.id} value={t.id}>{t.nombre_completo}</option>)}
        </select>
      </div>

      {cargando && (
        <div className="text-center py-12"><Loader2 className="animate-spin inline" size={18} style={{ color: '#5B6167' }} /></div>
      )}

      {!cargando && (
        <div className="card overflow-hidden">
          {bloques.length === 0 && (
            <p className="text-sm text-center py-8" style={{ color: '#6B7280' }}>No hay horario laboral configurado para este día.</p>
          )}
          {bloques.map((b, i) => (
            <div
              key={i}
              className="flex items-stretch"
              style={{ borderBottom: i < bloques.length - 1 ? '1px solid rgba(120,125,130,0.08)' : 'none' }}
            >
              <div className="w-20 shrink-0 flex items-center justify-center text-xs py-3" style={{ color: '#6B7280' }}>
                {new Date(b.horaInicio).toLocaleTimeString('es-CO', { hour: '2-digit', minute: '2-digit' })}
              </div>
              {b.disponible ? (
                <button
                  onClick={() => onReservarSlot(b.horaInicio, tecnicoId)}
                  className="flex-1 flex items-center gap-2 px-3 py-3 text-left transition-colors"
                  style={{ color: '#10B981' }}
                  onMouseEnter={e => { (e.currentTarget as HTMLButtonElement).style.background = 'rgba(16,185,129,0.08)' }}
                  onMouseLeave={e => { (e.currentTarget as HTMLButtonElement).style.background = 'transparent' }}
                >
                  <Plus size={14} /> <span className="text-sm">Disponible — agendar</span>
                </button>
              ) : (
                <button
                  onClick={() => b.cita && onSeleccionarCita(b.cita)}
                  className="flex-1 flex items-center justify-between gap-2 px-3 py-3 text-left transition-colors"
                  style={{ background: 'rgba(59,130,246,0.06)' }}
                >
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-white truncate">{b.cita?.cliente_nombre} — {b.cita?.vehiculo_descripcion}</p>
                    <p className="text-xs truncate" style={{ color: '#5B6167' }}>
                      {b.cita?.servicio_nombre}{b.cita?.tecnico_nombre ? ` · ${b.cita.tecnico_nombre}` : ''}
                    </p>
                  </div>
                  <span className={`badge ${estadoColor[b.cita?.estado ?? ''] ?? 'badge-neutral'} shrink-0`}>{b.cita?.estado}</span>
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default function Citas() {
  const qc = useQueryClient()
  const [vista, setVista] = useState<'calendario' | 'lista'>('calendario')
  const [showModal, setShowModal] = useState(false)
  const [nuevaInicial, setNuevaInicial] = useState<{ fecha_hora?: string; tecnico_id?: string } | undefined>(undefined)
  const [filtroEstado, setFiltroEstado] = useState('')
  const [citaSeleccionada, setCitaSeleccionada] = useState<Cita | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['citas', filtroEstado],
    queryFn: () => citasApi.list({ estado: filtroEstado || undefined }),
    enabled: vista === 'lista',
  })

  const invalidarTodo = () => {
    qc.invalidateQueries({ queryKey: ['citas'] })
    qc.invalidateQueries({ queryKey: ['citas-dia'] })
    qc.invalidateQueries({ queryKey: ['disponibilidad'] })
  }

  const createMutation = useMutation({
    mutationFn: (d: CitaCreate) => citasApi.create(d),
    onSuccess: () => { invalidarTodo(); setShowModal(false); setNuevaInicial(undefined) },
  })
  const confirmarMutation = useMutation({
    mutationFn: (id: string) => citasApi.confirmar(id),
    onSuccess: (res) => { invalidarTodo(); setCitaSeleccionada(res.data.data!) },
  })
  const cancelarMutation = useMutation({
    mutationFn: (id: string) => citasApi.cancelar(id, 'Cancelada desde dashboard'),
    onSuccess: () => { invalidarTodo(); setCitaSeleccionada(null) },
  })
  const reprogramarMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: { nueva_fecha_hora: string; motivo?: string } }) => citasApi.reprogramar(id, data),
    onSuccess: (res) => { invalidarTodo(); setCitaSeleccionada(res.data.data!) },
  })

  // WHY: "Todas" no debe incluir canceladas por defecto -- coherente con la
  // vista de calendario, que ya las excluye del slot ocupado (libera espacio
  // para una nueva cita). El historial sigue disponible con el filtro
  // "cancelada" explícito (ese sí confía en el filtro exacto del backend).
  const citas: Cita[] = (data?.data.data ?? []).filter(c => filtroEstado !== '' || c.estado !== 'cancelada')

  const abrirNuevaConSlot = (horaInicioISO: string, tecnicoId: string) => {
    setNuevaInicial({ fecha_hora: horaInicioISO.slice(0, 16), tecnico_id: tecnicoId || undefined })
    setShowModal(true)
  }

  return (
    <div className="space-y-6">
      <div className="page-header">
        <div>
          <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
            <Calendar size={16} />
            <span>Programación de citas</span>
          </div>
          <h1 className="page-title">Citas</h1>
          <p className="page-subtitle mt-0.5">Recepción de vehículos con cita previa</p>
        </div>
        <button onClick={() => { setNuevaInicial(undefined); setShowModal(true) }} className="btn-primary flex items-center gap-2">
          <Plus size={18} /> Nueva cita
        </button>
      </div>

      <div className="flex gap-2">
        <button
          onClick={() => setVista('calendario')}
          className="text-xs px-4 py-2 rounded-full font-medium border transition-colors flex items-center gap-1.5"
          style={vista === 'calendario'
            ? { background: '#3B82F6', color: '#ffffff', borderColor: '#3B82F6' }
            : { color: '#5B6167', borderColor: 'rgba(120,125,130,0.3)', background: 'transparent' }}
        >
          <CalendarDays size={14} /> Calendario
        </button>
        <button
          onClick={() => setVista('lista')}
          className="text-xs px-4 py-2 rounded-full font-medium border transition-colors flex items-center gap-1.5"
          style={vista === 'lista'
            ? { background: '#3B82F6', color: '#ffffff', borderColor: '#3B82F6' }
            : { color: '#5B6167', borderColor: 'rgba(120,125,130,0.3)', background: 'transparent' }}
        >
          <List size={14} /> Lista
        </button>
      </div>

      {vista === 'calendario' && (
        <CalendarioDia onReservarSlot={abrirNuevaConSlot} onSeleccionarCita={setCitaSeleccionada} />
      )}

      {vista === 'lista' && (
        <>
          <div className="flex gap-2 flex-wrap">
            <button
              onClick={() => setFiltroEstado('')}
              className="text-xs px-4 py-2 rounded-full font-medium border transition-colors"
              style={filtroEstado === ''
                ? { background: '#3B82F6', color: '#ffffff', borderColor: '#3B82F6' }
                : { color: '#5B6167', borderColor: 'rgba(120,125,130,0.3)', background: 'transparent' }}
            >
              Todas
            </button>
            {ESTADOS.map(e => (
              <button
                key={e}
                onClick={() => setFiltroEstado(e)}
                className="text-xs px-4 py-2 rounded-full font-medium border transition-colors"
                style={filtroEstado === e
                  ? { background: '#3B82F6', color: '#ffffff', borderColor: '#3B82F6' }
                  : { color: '#5B6167', borderColor: 'rgba(120,125,130,0.3)', background: 'transparent' }}
              >
                {e.replace(/_/g, ' ')}
              </button>
            ))}
          </div>

          <div className="space-y-3">
            {isLoading && (
              <div className="empty-state py-12">
                <Loader2 className="animate-spin inline mr-2" size={18} style={{ color: '#5B6167' }} />
                <span className="empty-state-text">Cargando...</span>
              </div>
            )}
            {!isLoading && citas.length === 0 && (
              <div className="empty-state py-12">
                <Calendar size={32} className="empty-state-icon" />
                <p className="empty-state-text">No hay citas</p>
              </div>
            )}
            {citas.map((cita) => (
              <button
                key={cita.id}
                onClick={() => setCitaSeleccionada(cita)}
                className="card p-4 transition-all duration-200 w-full text-left hover:bg-white/5"
              >
                <div className="flex items-center gap-4">
                  <div className="text-center w-16 shrink-0">
                    <p className="text-xs" style={{ color: '#5B6167' }}>
                      {new Date(cita.fecha_hora).toLocaleDateString('es-CO', { day: '2-digit', month: 'short' })}
                    </p>
                    <p className="text-lg font-bold text-white">
                      {new Date(cita.fecha_hora).toLocaleTimeString('es-CO', { hour: '2-digit', minute: '2-digit' })}
                    </p>
                  </div>

                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-white truncate">{cita.cliente_nombre} — {cita.vehiculo_descripcion}</p>
                    <div className="flex items-center gap-2 mt-1">
                      <span className={`badge ${estadoColor[cita.estado] ?? 'badge-neutral'}`}>{cita.estado.replace(/_/g, ' ')}</span>
                      <span className="text-xs flex items-center gap-1" style={{ color: '#5B6167' }}>
                        <Clock size={11} />{cita.duracion_estimada_horas}h
                      </span>
                    </div>
                  </div>

                  {(cita.estado === 'agendada' || cita.estado === 'reprogramada') && (
                    <Check size={16} style={{ color: '#6B7280' }} />
                  )}
                  {cita.estado === 'cancelada' && <Ban size={16} style={{ color: '#6B7280' }} />}
                </div>
              </button>
            ))}
          </div>
        </>
      )}

      {showModal && (
        <Modal title="Agendar cita" onClose={() => { setShowModal(false); setNuevaInicial(undefined) }}>
          <NuevaCitaForm
            onSubmit={(d) => createMutation.mutate(d)}
            loading={createMutation.isPending}
            error={createMutation.error}
            initial={nuevaInicial}
          />
        </Modal>
      )}

      {citaSeleccionada && (
        <CitaDetalleModal
          cita={citaSeleccionada}
          onClose={() => setCitaSeleccionada(null)}
          onConfirmar={() => confirmarMutation.mutate(citaSeleccionada.id)}
          onCancelar={() => cancelarMutation.mutate(citaSeleccionada.id)}
          onReprogramar={(data) => reprogramarMutation.mutate({ id: citaSeleccionada.id, data })}
          confirmando={confirmarMutation.isPending}
          cancelando={cancelarMutation.isPending}
          reprogramando={reprogramarMutation.isPending}
        />
      )}
    </div>
  )
}
