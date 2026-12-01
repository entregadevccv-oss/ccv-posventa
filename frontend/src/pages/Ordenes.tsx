import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { ordenesApi, clientesApi, vehiculosApi, empleadosApi, serviciosApi, productosApi, catalogosApi, peritosApi, recepcionApi, cotizacionApi, planificacionApi, notasSalidaApi, bodegasApi, pruebaRutaFinalApi, controlDiagnosticoApi, paquetesApi, paquetesAplicadosApi, documentosApi, diagnosticoApi, controlCalidadApi, constanciaApi, apiErrorMessage, blobErrorMessage, ACCESORIOS_INVENTARIO, ZONAS_VEHICULO, CODIGOS_DANO, GRUPOS_CONTROL_CALIDAD, LABEL_GRUPO_CONTROL_CALIDAD, ITEMS_CONTROL_CALIDAD, type Orden, type OrdenListItem, type OrdenCreate, type SintomaOperacionItem, type TerceroAsociacion, type AplicarPaqueteResultado, type PaqueteAplicado, type TipoDocumento, type RolFirmante, type InventarioRecepcionInput, type InventarioDanoInput, type PruebaRutaIniciarInput, type PruebaRutaFinalizarInput, type PruebaRutaFinalIniciarInput, type PruebaRutaFinalFinalizarInput, type ControlCalidadInput, type ControlCalidadItemInput, type ConstanciaReparacionInput } from '../lib/api'
import { Plus, Loader2, X, ChevronRight, Wrench, Package, ClipboardList, Trash2, ClipboardCheck, Send, Copy, FileCheck2, Boxes, AlertTriangle, FileText, Download, PenTool, Mail, Camera, Video, Armchair, Sofa, Cog, Sparkles, Gauge, Search, CheckCircle2, RefreshCw, Timer } from 'lucide-react'
import FirmaCanvas from '../components/FirmaCanvas'
import { PhotoSlotGrid, type PhotoSlotDef } from '../components/PhotoSlotGrid'

// WHY: grilla de slots estilo MercadoLibre (pedido explícito del usuario) —
// mismas 5 categorías que CATEGORIAS_FOTO_GENERAL en src/models/recepcion.py.
// Deliberadamente sin ángulos exteriores: ZONAS_VEHICULO (diagrama de daños,
// 2 secciones arriba en este mismo formulario) ya los cubre.
const SLOTS_FOTO_GENERAL: PhotoSlotDef[] = [
  { categoria: 'interior', label: 'Interior', icon: Armchair },
  { categoria: 'asientos', label: 'Asientos', icon: Sofa },
  { categoria: 'motor', label: 'Motor', icon: Cog },
  { categoria: 'detalles', label: 'Detalles', icon: Sparkles },
  { categoria: 'kilometraje', label: 'Kilometraje', icon: Gauge },
]

// WHY: Máquina de estados oficial de docs/CTI_Implementacion_Escenarios.md (sección 6)
const ESTADOS = [
  'abierta', 'en_diagnostico', 'pendiente_aprobacion', 'aprobada', 'rechazada',
  'en_reparacion', 'pendiente_repuestos', 'control_calidad', 'lista_entrega',
  'entregada', 'cerrada', 'cancelada',
]

// WHY: Estados en los que la orden aun admite agregar servicios/repuestos
//      (antes de que el vehiculo este listo para entrega o se cierre).
const ESTADOS_EDITABLES = new Set([
  'abierta', 'en_diagnostico', 'pendiente_aprobacion', 'aprobada',
  'en_reparacion', 'pendiente_repuestos', 'control_calidad',
])

// WHY: mismo mapa que TRANSICIONES_VALIDAS en src/services/ordenes_trabajo.py
// (sección 6 de docs/CTI_Implementacion_Escenarios.md) — el dropdown de
// estado ofrece exactamente las transiciones válidas, no solo la ruta feliz.
// 'abierta' se incluye completo: la única precondición extra (Inspección y
// Asignación) la valida el backend y se muestra como error si falta.
const TRANSICIONES_VALIDAS: Record<string, string[]> = {
  abierta: ['en_diagnostico', 'cancelada'],
  en_diagnostico: ['pendiente_aprobacion'],
  pendiente_aprobacion: ['aprobada', 'rechazada'],
  aprobada: ['en_reparacion'],
  rechazada: ['cerrada'],
  en_reparacion: ['pendiente_repuestos', 'control_calidad'],
  pendiente_repuestos: ['en_reparacion'],
  control_calidad: ['lista_entrega', 'en_reparacion'],
  lista_entrega: ['entregada'],
  entregada: ['cerrada'],
  cerrada: [],
  cancelada: [],
}

function estadoBadge(estado: string) {
  const map: Record<string, string> = {
    abierta: 'badge-neutral',
    en_diagnostico: 'badge-warning',
    pendiente_aprobacion: 'badge-danger',
    aprobada: 'badge-info',
    rechazada: 'badge-danger',
    en_reparacion: 'badge-warning',
    pendiente_repuestos: 'badge-danger',
    control_calidad: 'badge-info',
    lista_entrega: 'badge-success',
    entregada: 'badge-success',
    cerrada: 'badge-neutral',
    cancelada: 'badge-neutral',
  }
  return map[estado] ?? 'badge-neutral'
}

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

function ListaTextos({ label, items, onChange, placeholder }: {
  label: string
  items: SintomaOperacionItem[]
  onChange: (items: SintomaOperacionItem[]) => void
  placeholder: string
}) {
  const [borrador, setBorrador] = useState('')

  const agregar = () => {
    if (borrador.trim().length < 5) return
    onChange([...items, { descripcion: borrador.trim() }])
    setBorrador('')
  }

  return (
    <div>
      <label className="form-label">{label}</label>
      <div className="flex gap-2">
        <input
          value={borrador}
          onChange={(e) => setBorrador(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); agregar() } }}
          onBlur={agregar}
          placeholder={placeholder}
          className="input flex-1"
        />
        <button type="button" onClick={agregar} className="btn-ghost text-sm px-3"><Plus size={14} /></button>
      </div>
      <p className="text-xs mt-1" style={{ color: '#6B7280' }}>Presiona Enter o el botón + para agregarlo a la lista (mínimo 5 caracteres).</p>
      {items.length > 0 && (
        <ul className="mt-2 space-y-1">
          {items.map((item, i) => (
            <li key={i} className="flex items-center justify-between text-sm px-3 py-1.5 rounded-lg" style={{ background: '#F1F3F5', color: '#5B6167' }}>
              {item.descripcion}
              <button type="button" onClick={() => onChange(items.filter((_, idx) => idx !== i))} className="btn-ghost p-1"><X size={12} /></button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function NuevaOrdenForm({ onSubmit, loading, error }: { onSubmit: (d: OrdenCreate) => void; loading: boolean; error?: string | null }) {
  const { data: clientes } = useQuery({ queryKey: ['clientes-select'], queryFn: () => clientesApi.list(1, 100) })
  const [clienteId, setClienteId] = useState('')
  const { data: vehiculos } = useQuery({
    queryKey: ['vehiculos-cliente', clienteId],
    queryFn: () => vehiculosApi.list({ cliente_id: clienteId, per_page: 100 }),
    enabled: !!clienteId,
  })
  const { data: empleados } = useQuery({ queryKey: ['empleados-disponibles'], queryFn: () => empleadosApi.disponibles() })
  const { data: aseguradoras } = useQuery({ queryKey: ['aseguradoras'], queryFn: () => catalogosApi.aseguradoras() })
  const { data: tiposRelacion } = useQuery({ queryKey: ['tipos-relacion'], queryFn: () => catalogosApi.tiposRelacion() })

  const [form, setForm] = useState<OrdenCreate>({
    cliente_id: '', vehiculo_id: '', asesor_posventa_id: '', motivo_ingreso: '',
    fecha_vencimiento_soat: '', fecha_vencimiento_tecnomecanica: '', tipo_ingreso: 'mantenimiento',
    requiere_inventario_ingreso: false,
  })
  const { data: peritos } = useQuery({
    queryKey: ['peritos-aseguradora', form.aseguradora_id],
    queryFn: () => peritosApi.list(form.aseguradora_id!, true),
    enabled: !!form.aseguradora_id,
  })
  const [sinLecturaOdometro, setSinLecturaOdometro] = useState(false)
  const [sintomas, setSintomas] = useState<SintomaOperacionItem[]>([])
  const [operaciones, setOperaciones] = useState<SintomaOperacionItem[]>([])
  const [terceros, setTerceros] = useState<TerceroAsociacion[]>([])
  const [tercero, setTercero] = useState<TerceroAsociacion>({ nombre: '', tipo_relacion_id: '' })
  const [errorValidacion, setErrorValidacion] = useState<string | null>(null)

  const handleClienteChange = (id: string) => {
    setClienteId(id)
    setForm(f => ({ ...f, cliente_id: id, vehiculo_id: '' }))
  }

  const agregarTercero = () => {
    if (!tercero.nombre.trim() || !tercero.tipo_relacion_id) return
    setTerceros([...terceros, tercero])
    setTercero({ nombre: '', tipo_relacion_id: '' })
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    // RN-REC-013: al menos un síntoma u operación solicitada
    if (sintomas.length === 0 && operaciones.length === 0) {
      setErrorValidacion('Debes registrar al menos un síntoma o una operación solicitada.')
      return
    }
    setErrorValidacion(null)
    onSubmit({
      ...form,
      sintomas,
      operaciones_solicitadas: operaciones,
      terceros: form.tipo_ingreso === 'aseguradora' ? terceros : [],
      aseguradora_id: form.tipo_ingreso === 'aseguradora' ? form.aseguradora_id : undefined,
      perito_id: form.tipo_ingreso === 'aseguradora' ? form.perito_id : undefined,
      identificador_siniestro: form.tipo_ingreso === 'aseguradora' ? form.identificador_siniestro : undefined,
      numero_poliza: form.tipo_ingreso === 'aseguradora' ? form.numero_poliza : undefined,
      subtipo_mantenimiento: form.tipo_ingreso === 'mantenimiento' ? form.subtipo_mantenimiento : undefined,
    })
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label className="form-label">Cliente *</label>
        <select value={clienteId} onChange={(e) => handleClienteChange(e.target.value)} required className="input">
          <option value="">Seleccionar cliente...</option>
          {clientes?.data.data.map(c => <option key={c.id} value={c.id}>{c.razon_social} — {c.numero_identificacion}</option>)}
        </select>
      </div>
      <div>
        <label className="form-label">Vehículo *</label>
        <select value={form.vehiculo_id} onChange={(e) => setForm(f => ({ ...f, vehiculo_id: e.target.value }))} required disabled={!clienteId} className="input">
          <option value="">Seleccionar vehículo...</option>
          {vehiculos?.data.data.map(v => <option key={v.id} value={v.id}>{v.descripcion_completa}</option>)}
        </select>
      </div>
      {/* WHY (QA Yasmin #46): no se muestra Técnico asignado en este
          formulario — la asignación de técnico es la Fase 5.3 (Inspección y
          Asignación), un paso posterior a la recepción. */}
      <div>
        <label className="form-label">Asesor de posventa *</label>
        <select value={form.asesor_posventa_id} onChange={(e) => setForm(f => ({ ...f, asesor_posventa_id: e.target.value }))} required className="input">
          <option value="">Seleccionar...</option>
          {empleados?.data.data.map(e => <option key={e.id} value={e.id}>{e.nombre_completo} — {e.cargo}</option>)}
        </select>
      </div>
      <div>
        <label className="form-label">Descripción del motivo *</label>
        <textarea value={form.motivo_ingreso} onChange={(e) => setForm(f => ({ ...f, motivo_ingreso: e.target.value }))} required rows={2} placeholder="Resumen del motivo de ingreso..." className="input resize-none" />
      </div>

      <ListaTextos label="Síntomas reportados" items={sintomas} onChange={setSintomas} placeholder="Ej. Ruido en el motor al frenar" />
      <ListaTextos label="Operaciones solicitadas" items={operaciones} onChange={setOperaciones} placeholder="Ej. Cambio de aceite y filtro" />
      <div>
        {/* WHY (QA Yasmin #47): distinto de Síntomas/Operaciones
            Solicitadas — texto libre por ahora, sin autogenerar. */}
        <label className="form-label">Operaciones sugeridas</label>
        <textarea
          value={form.operaciones_sugeridas ?? ''}
          onChange={(e) => setForm(f => ({ ...f, operaciones_sugeridas: e.target.value || undefined }))}
          rows={2} placeholder="Operaciones adicionales sugeridas por el asesor..." className="input resize-none"
        />
      </div>
      {errorValidacion && (
        <p className="text-sm px-3 py-2 rounded-lg" style={{ background: 'rgba(239,68,68,0.1)', color: '#EF4444' }}>
          {errorValidacion}
        </p>
      )}

      <div>
        <label className="flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}>
          <input type="checkbox" checked={sinLecturaOdometro} onChange={(e) => setSinLecturaOdometro(e.target.checked)} />
          No se pudo leer el odómetro
        </label>
      </div>
      {!sinLecturaOdometro ? (
        <div>
          <label className="form-label">Kilometraje de ingreso *</label>
          <input type="number" value={form.kilometraje_ingreso ?? ''} onChange={(e) => setForm(f => ({ ...f, kilometraje_ingreso: parseInt(e.target.value) || undefined }))} required placeholder="Ej. 75000" className="input" />
        </div>
      ) : (
        <div>
          <label className="form-label">Motivo de excepción (RN-REC-016) *</label>
          <input value={form.motivo_excepcion_km ?? ''} onChange={(e) => setForm(f => ({ ...f, motivo_excepcion_km: e.target.value }))} required placeholder="Ej. Odómetro dañado" className="input" />
        </div>
      )}

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Vencimiento SOAT *</label>
          <input type="date" value={form.fecha_vencimiento_soat} onChange={(e) => setForm(f => ({ ...f, fecha_vencimiento_soat: e.target.value }))} required className="input" />
        </div>
        <div>
          <label className="form-label">Vencimiento tecnomecánica *</label>
          <input type="date" value={form.fecha_vencimiento_tecnomecanica} onChange={(e) => setForm(f => ({ ...f, fecha_vencimiento_tecnomecanica: e.target.value }))} required className="input" />
        </div>
      </div>

      <div>
        <label className="form-label">Motivo de ingreso</label>
        <select
          value={form.tipo_ingreso}
          onChange={(e) => setForm(f => ({ ...f, tipo_ingreso: e.target.value, subtipo_mantenimiento: undefined }))}
          className="input"
        >
          <option value="mantenimiento">Mantenimiento</option>
          <option value="aseguradora">Aseguradora</option>
          <option value="retoma">Retoma</option>
        </select>
      </div>

      <label className="flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}>
        <input
          type="checkbox" checked={form.requiere_inventario_ingreso ?? false}
          onChange={(e) => setForm(f => ({ ...f, requiere_inventario_ingreso: e.target.checked }))}
        />
        Esta orden requiere inventario de ingreso obligatorio antes de inspección
      </label>

      {form.tipo_ingreso === 'mantenimiento' && (
        <div>
          <label className="form-label">Tipo de mantenimiento</label>
          <select
            value={form.subtipo_mantenimiento ?? ''}
            onChange={(e) => setForm(f => ({ ...f, subtipo_mantenimiento: e.target.value || undefined }))}
            className="input"
          >
            <option value="">Seleccionar...</option>
            <option value="preventivo">Preventivo</option>
            <option value="correctivo">Correctivo</option>
            <option value="lamina_pintura">Lámina y pintura</option>
          </select>
        </div>
      )}

      {form.tipo_ingreso === 'aseguradora' && (
        <div className="space-y-3 p-3 rounded-lg" style={{ background: '#F1F3F5' }}>
          <div>
            <label className="form-label">Aseguradora (si tiene todo riesgo)</label>
            <select
              value={form.aseguradora_id ?? ''}
              onChange={(e) => setForm(f => ({ ...f, aseguradora_id: e.target.value || undefined, perito_id: undefined }))}
              className="input"
            >
              <option value="">Sin aseguradora</option>
              {aseguradoras?.data.data.map(a => <option key={a.id} value={a.id}>{a.nombre}{a.tiene_convenio ? ' (convenio)' : ''}</option>)}
            </select>
          </div>
          {form.aseguradora_id && (
            <>
              <div>
                <label className="form-label">Perito asignado</label>
                <select
                  value={form.perito_id ?? ''}
                  onChange={(e) => setForm(f => ({ ...f, perito_id: e.target.value || undefined }))}
                  className="input"
                >
                  <option value="">Sin perito</option>
                  {peritos?.data.data.map(p => <option key={p.id} value={p.id}>{p.nombre} — {p.email}</option>)}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="form-label">Identificador de siniestro *</label>
                  <input
                    value={form.identificador_siniestro ?? ''}
                    onChange={(e) => setForm(f => ({ ...f, identificador_siniestro: e.target.value || undefined }))}
                    required placeholder="Ej. SIN-2026-001" className="input"
                  />
                </div>
                <div>
                  <label className="form-label">Número de póliza *</label>
                  <input
                    value={form.numero_poliza ?? ''}
                    onChange={(e) => setForm(f => ({ ...f, numero_poliza: e.target.value || undefined }))}
                    required placeholder="Ej. POL-998877" className="input"
                  />
                </div>
              </div>
            </>
          )}
          <div>
            <label className="form-label">Terceros relacionados</label>
            <div className="grid grid-cols-3 gap-2">
              <input value={tercero.nombre} onChange={(e) => setTercero(t => ({ ...t, nombre: e.target.value }))} placeholder="Nombre" className="input" />
              <select value={tercero.tipo_relacion_id} onChange={(e) => setTercero(t => ({ ...t, tipo_relacion_id: e.target.value }))} className="input">
                <option value="">Relación...</option>
                {tiposRelacion?.data.data.map(tr => <option key={tr.id} value={tr.id}>{tr.nombre}</option>)}
              </select>
              <button type="button" onClick={agregarTercero} className="btn-ghost text-sm"><Plus size={14} /> Agregar</button>
            </div>
            {terceros.length > 0 && (
              <ul className="mt-2 space-y-1">
                {terceros.map((t, i) => (
                  <li key={i} className="flex items-center justify-between text-sm px-3 py-1.5 rounded-lg" style={{ background: '#ECEEF1', color: '#5B6167' }}>
                    {t.nombre}
                    <button type="button" onClick={() => setTerceros(terceros.filter((_, idx) => idx !== i))} className="btn-ghost p-1"><Trash2 size={12} /></button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

      {error && (
        <p className="text-sm px-3 py-2 rounded-lg flex items-center gap-2" style={{ background: 'rgba(239,68,68,0.1)', color: '#EF4444' }}>
          <AlertTriangle size={14} className="shrink-0" /> {error}
        </p>
      )}

      <button type="submit" disabled={loading} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {loading ? <><Loader2 size={16} className="animate-spin" /> Creando...</> : 'Crear orden de servicio'}
      </button>
    </form>
  )
}

// WHY: expedición de formatos CCV (Documento 1.4 — Inventario) — checklist
//      SI/NO de accesorios + diagrama de daños por zona (equivalente digital
//      de la silueta del vehículo del formato físico: no hay imagen
//      interactiva, se captura como lista zona+código+descripción).
const MAX_FOTOS_POR_ZONA = 2
const ZONA_LABEL: Record<string, string> = { frontal: 'Frontal', trasera: 'Trasera', derecha: 'Derecha', izquierda: 'Izquierda', superior: 'Superior' }

// WHY: miniatura + tile punteado "agregar" — mismo patrón visual que
// VehiculoFotosStep en Vehiculos.tsx, reutilizado aquí para fotos de zona,
// generales y video (subida inmediata, independiente del botón "Guardar").
function GridFotos({ fotos, max, onUpload, onDelete, uploading, accept = 'image/jpeg,image/png,image/webp' }: {
  fotos: { id: string; url: string }[]
  max: number
  onUpload: (archivo: File) => void
  onDelete: (fotoId: string) => void
  uploading: boolean
  accept?: string
}) {
  const handleFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const archivo = e.target.files?.[0]
    e.target.value = ''
    if (archivo) onUpload(archivo)
  }
  return (
    <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(72px, 92px))' }}>
      {fotos.map(f => (
        <div key={f.id} className="relative group rounded-lg overflow-hidden" style={{ aspectRatio: '1', background: '#E4E7EB' }}>
          <img src={f.url} alt="" className="w-full h-full object-cover" />
          <button
            onClick={() => onDelete(f.id)}
            className="absolute top-1 right-1 p-0.5 rounded-full opacity-0 group-hover:opacity-100 transition-opacity"
            style={{ background: 'rgba(0,0,0,0.6)', color: '#EF4444' }}
            title="Eliminar foto"
          >
            <Trash2 size={10} />
          </button>
        </div>
      ))}
      {fotos.length < max && (
        <label
          className="flex flex-col items-center justify-center gap-0.5 rounded-lg cursor-pointer transition-colors"
          style={{ aspectRatio: '1', border: '1px dashed rgba(120,125,130,0.35)', color: '#6B7280' }}
        >
          {uploading ? <Loader2 size={16} className="animate-spin" /> : <><Camera size={16} /><span className="text-[9px]">Agregar</span></>}
          <input type="file" accept={accept} onChange={handleFile} disabled={uploading} className="hidden" />
        </label>
      )}
    </div>
  )
}

function InventarioSection({ orden }: { orden: Orden }) {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: ['inventario', orden.id],
    queryFn: () => recepcionApi.getInventario(orden.id),
    retry: false,
  })
  const inventario = data?.data.data ?? null

  const [expandido, setExpandido] = useState(false)
  const [inicializado, setInicializado] = useState(false)
  const [form, setForm] = useState<InventarioRecepcionInput>({})
  const [danos, setDanos] = useState<InventarioDanoInput[]>([])
  const [nuevoDanoPorZona, setNuevoDanoPorZona] = useState<Record<string, { codigo: string; descripcion: string }>>({})

  if (inventario && !inicializado) {
    const {
      id: _id, orden_id: _ordenId, danos: _danos, zonas: _zonas, fotos_generales: _fotosGenerales,
      video_url: _videoUrl, finalizado: _finalizado, fecha_finalizacion: _fechaFinalizacion,
      created_at: _createdAt, ...campos
    } = inventario
    setForm(campos)
    setDanos(inventario.danos.map(d => ({ zona: d.zona, codigo: d.codigo, descripcion: d.descripcion ?? undefined })))
    setInicializado(true)
  }

  const invalidar = () => qc.invalidateQueries({ queryKey: ['inventario', orden.id] })

  const guardarMutation = useMutation({
    mutationFn: () => recepcionApi.registrarInventario(orden.id, { ...form, danos }),
    onSuccess: () => { invalidar(); setExpandido(false) },
  })

  const finalizarMutation = useMutation({
    mutationFn: () => recepcionApi.finalizarInventario(orden.id),
    onSuccess: invalidar,
  })

  const subirFotoZonaMutation = useMutation({
    mutationFn: ({ zona, archivo }: { zona: string; archivo: File }) => recepcionApi.subirFotoZona(orden.id, zona, archivo),
    onSuccess: invalidar,
  })
  const eliminarFotoZonaMutation = useMutation({
    mutationFn: (fotoId: string) => recepcionApi.eliminarFotoZona(orden.id, fotoId),
    onSuccess: invalidar,
  })
  const subirFotoGeneralMutation = useMutation({
    mutationFn: ({ categoria, archivo }: { categoria: string; archivo: File }) =>
      recepcionApi.subirFotoGeneral(orden.id, categoria, archivo),
    onSuccess: invalidar,
  })
  const eliminarFotoGeneralMutation = useMutation({
    mutationFn: (fotoId: string) => recepcionApi.eliminarFotoGeneral(orden.id, fotoId),
    onSuccess: invalidar,
  })
  const subirVideoMutation = useMutation({
    mutationFn: (archivo: File) => recepcionApi.subirVideo(orden.id, archivo, archivo.name),
    onSuccess: invalidar,
  })
  const eliminarVideoMutation = useMutation({
    mutationFn: () => recepcionApi.eliminarVideo(orden.id),
    onSuccess: invalidar,
  })

  const toggleAccesorio = (campo: keyof InventarioRecepcionInput) =>
    setForm(f => ({ ...f, [campo]: !(f as Record<string, unknown>)[campo] }))

  const agregarDano = (zona: string) => {
    const nuevo = nuevoDanoPorZona[zona]
    if (!nuevo?.codigo) return
    setDanos([...danos, { zona, codigo: nuevo.codigo, descripcion: nuevo.descripcion || undefined }])
    setNuevoDanoPorZona(p => ({ ...p, [zona]: { codigo: 'R', descripcion: '' } }))
  }

  if (isLoading) return null

  return (
    <div>
      <div className="flex items-center justify-between mb-3">
        <h4 className="font-semibold text-white flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}>
          <ClipboardList size={16} style={{ color: '#3B82F6' }} /><span className="text-white">Inventario de recepción</span>
          {inventario?.finalizado
            ? <span className="badge badge-success">Finalizado</span>
            : inventario && <span className="badge badge-warning">Registrado — pendiente finalizar</span>}
        </h4>
        {ESTADOS_EDITABLES.has(orden.estado) && !inventario?.finalizado && (
          <button onClick={() => setExpandido(v => !v)} className="btn-ghost text-xs py-1 px-2 flex items-center gap-1">
            <Plus size={12} /> {inventario ? 'Editar' : 'Registrar'}
          </button>
        )}
      </div>

      {inventario && !inventario.finalizado && (
        <div className="mb-3 p-3 rounded-lg flex items-center justify-between gap-3" style={{ background: 'rgba(245,158,11,0.08)', border: '1px solid rgba(245,158,11,0.25)' }}>
          <p className="text-xs" style={{ color: '#F59E0B' }}>
            Falta finalizar — requiere firma de asesor y cliente (pestaña Documentos) antes de poder asignar técnico.
          </p>
          <button
            onClick={() => finalizarMutation.mutate()} disabled={finalizarMutation.isPending}
            className="btn-primary text-xs py-1.5 px-3 flex items-center gap-1.5 shrink-0"
          >
            {finalizarMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : <CheckCircle2 size={12} />} Finalizar inventario
          </button>
        </div>
      )}
      {finalizarMutation.isError && (
        <p className="text-xs mb-3" style={{ color: '#EF4444' }}>{apiErrorMessage(finalizarMutation.error, 'No se pudo finalizar el inventario')}</p>
      )}

      {expandido && (
        <div className="space-y-3 p-3 rounded-lg" style={{ background: '#F1F3F5', border: '1px solid rgba(120,125,130,0.12)' }}>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="form-label">Nivel de combustible (%)</label>
              <input type="number" min={0} max={100} className="input" value={form.nivel_combustible ?? ''}
                onChange={(e) => setForm(f => ({ ...f, nivel_combustible: e.target.value === '' ? undefined : parseInt(e.target.value) }))} />
            </div>
            <div>
              <label className="form-label">Desgaste de llantas (%)</label>
              <input type="number" min={0} max={100} className="input" value={form.porcentaje_desgaste_llantas ?? ''}
                onChange={(e) => setForm(f => ({ ...f, porcentaje_desgaste_llantas: e.target.value === '' ? undefined : parseInt(e.target.value) }))} />
            </div>
          </div>

          <div>
            <label className="form-label">Accesorios presentes</label>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-1.5">
              {ACCESORIOS_INVENTARIO.map(({ campo, label }) => (
                <label key={campo} className="flex items-center gap-1.5 text-xs" style={{ color: '#5B6167' }}>
                  <input type="checkbox" checked={!!(form as Record<string, unknown>)[campo]} onChange={() => toggleAccesorio(campo)} />
                  {label}
                </label>
              ))}
            </div>
          </div>

          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <label className="form-label mb-0">Diagrama de daños por zona (las 5 zonas quedan siempre registradas)</label>
              <p className="text-xs" style={{ color: '#6B7280' }}>R=Rayado S=Sumido C=Corroído M=Manchado D=Descolorido P=Partido</p>
            </div>
            {ZONAS_VEHICULO.map(zona => {
              const danosZona = danos.map((d, i) => ({ ...d, i })).filter(d => d.zona === zona)
              const fotosZona = inventario?.zonas.find(z => z.zona === zona)?.fotos ?? []
              const nuevo = nuevoDanoPorZona[zona] ?? { codigo: 'R', descripcion: '' }
              return (
                <div key={zona} className="p-3 rounded-lg space-y-2" style={{ background: '#E4E7EB', border: '1px solid rgba(120,125,130,0.1)' }}>
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-white">{ZONA_LABEL[zona] ?? zona}</span>
                    <span className="text-[11px]" style={{ color: '#6B7280' }}>{fotosZona.length}/{MAX_FOTOS_POR_ZONA} fotos</span>
                  </div>

                  <GridFotos
                    fotos={fotosZona}
                    max={MAX_FOTOS_POR_ZONA}
                    uploading={subirFotoZonaMutation.isPending && subirFotoZonaMutation.variables?.zona === zona}
                    onUpload={(archivo) => subirFotoZonaMutation.mutate({ zona, archivo })}
                    onDelete={(fotoId) => eliminarFotoZonaMutation.mutate(fotoId)}
                  />

                  {danosZona.length > 0 && (
                    <ul className="space-y-1">
                      {danosZona.map(d => (
                        <li key={d.i} className="flex items-center justify-between text-xs px-2 py-1.5 rounded-lg" style={{ background: '#F1F3F5', color: '#5B6167' }}>
                          <span>{d.codigo}{d.descripcion ? `: ${d.descripcion}` : ''}</span>
                          <button type="button" onClick={() => setDanos(danos.filter((_, idx) => idx !== d.i))} className="btn-ghost p-1"><X size={12} /></button>
                        </li>
                      ))}
                    </ul>
                  )}

                  <div className="flex gap-2">
                    <select className="input w-20" value={nuevo.codigo}
                      onChange={(e) => setNuevoDanoPorZona(p => ({ ...p, [zona]: { ...nuevo, codigo: e.target.value } }))}>
                      {CODIGOS_DANO.map(c => <option key={c} value={c}>{c}</option>)}
                    </select>
                    <textarea className="input flex-1 resize-none" rows={2} placeholder="Descripción del daño (opcional)"
                      value={nuevo.descripcion}
                      onChange={(e) => setNuevoDanoPorZona(p => ({ ...p, [zona]: { ...nuevo, descripcion: e.target.value } }))} />
                    <button type="button" onClick={() => agregarDano(zona)} className="btn-ghost px-3 self-start"><Plus size={14} /></button>
                  </div>
                </div>
              )
            })}
          </div>

          <div>
            <label className="form-label mb-0">Fotos generales de contexto</label>
            <PhotoSlotGrid
              slots={SLOTS_FOTO_GENERAL}
              fotos={inventario?.fotos_generales ?? []}
              uploadingCategoria={subirFotoGeneralMutation.isPending ? subirFotoGeneralMutation.variables?.categoria ?? null : null}
              onUpload={(categoria, archivo) => subirFotoGeneralMutation.mutate({ categoria, archivo })}
              onDelete={(fotoId) => eliminarFotoGeneralMutation.mutate(fotoId)}
            />
          </div>

          <div>
            <label className="form-label">Video de recepción (máx. 100MB)</label>
            {inventario?.video_url ? (
              <div className="space-y-2">
                <video src={inventario.video_url} controls className="w-full rounded-lg max-h-56" />
                <button
                  onClick={() => eliminarVideoMutation.mutate()}
                  disabled={eliminarVideoMutation.isPending}
                  className="btn-ghost text-xs px-3 py-1.5 flex items-center gap-1.5"
                  style={{ color: '#EF4444' }}
                >
                  <Trash2 size={14} /> Quitar video
                </button>
              </div>
            ) : (
              <label className="btn-ghost text-xs px-3 py-1.5 flex items-center gap-1.5 w-fit cursor-pointer">
                {subirVideoMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <Video size={14} />}
                Subir video
                <input
                  type="file" accept="video/mp4,video/quicktime,video/webm" className="hidden"
                  onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) subirVideoMutation.mutate(f) }}
                />
              </label>
            )}
            {subirVideoMutation.isError && (
              <p className="text-xs mt-1" style={{ color: '#EF4444' }}>{apiErrorMessage(subirVideoMutation.error, 'No se pudo subir el video')}</p>
            )}
          </div>

          <div>
            <label className="form-label">Observaciones generales</label>
            <textarea className="input resize-none" rows={2} value={form.observaciones_generales ?? ''}
              onChange={(e) => setForm(f => ({ ...f, observaciones_generales: e.target.value }))} />
          </div>

          <button onClick={() => guardarMutation.mutate()} disabled={guardarMutation.isPending} className="btn-primary text-sm w-full flex items-center justify-center gap-2">
            {guardarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : 'Guardar inventario'}
          </button>
          {guardarMutation.isError && (
            <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(guardarMutation.error, 'No se pudo guardar el inventario')}</p>
          )}
        </div>
      )}
    </div>
  )
}

// WHY: expedición de formatos CCV (Documento 5 — Prueba de Ruta). A
//      diferencia del inventario, una orden puede tener varias pruebas
//      (ej. si hay que repetirla) — es una lista append-only, no se edita.
//      El formato físico no lleva firmas, a diferencia de los demás.
// WHY (auditoría CTI v2, RN-PRI): iniciar/finalizar en 2 pasos, inmutable
// tras finalizar — antes un solo formulario con todos los campos a la vez.
function PruebaRutaSection({ orden }: { orden: Orden }) {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: ['pruebas-ruta', orden.id],
    queryFn: () => diagnosticoApi.listarPruebasRuta(orden.id),
  })
  const pruebas = data?.data.data ?? []
  const pendiente = pruebas.find(p => !p.finalizada)
  const finalizadas = pruebas.filter(p => p.finalizada)

  const [mostrarIniciar, setMostrarIniciar] = useState(false)
  const [formIniciar, setFormIniciar] = useState<Partial<PruebaRutaIniciarInput>>({})
  const [formFinalizar, setFormFinalizar] = useState<Partial<PruebaRutaFinalizarInput>>({})

  const invalidar = () => qc.invalidateQueries({ queryKey: ['pruebas-ruta', orden.id] })

  const iniciarMutation = useMutation({
    mutationFn: () => diagnosticoApi.iniciarPruebaRuta(orden.id, formIniciar as PruebaRutaIniciarInput),
    onSuccess: () => { invalidar(); setFormIniciar({}); setMostrarIniciar(false) },
  })
  const finalizarMutation = useMutation({
    mutationFn: () => diagnosticoApi.finalizarPruebaRuta(orden.id, pendiente!.id, formFinalizar as PruebaRutaFinalizarInput),
    onSuccess: () => { invalidar(); setFormFinalizar({}) },
  })

  const numeroOUndefined = (v: string) => (v === '' ? undefined : parseInt(v))

  if (isLoading) return null

  return (
    <div>
      <div className="flex items-center justify-between mb-3">
        <h4 className="font-semibold text-white flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}>
          <Wrench size={16} style={{ color: '#3B82F6' }} /><span className="text-white">Prueba de ruta</span>
          {finalizadas.length > 0 && <span className="badge badge-success">{finalizadas.length} finalizada{finalizadas.length > 1 ? 's' : ''}</span>}
          {pendiente && <span className="badge badge-warning">En curso</span>}
        </h4>
        {ESTADOS_EDITABLES.has(orden.estado) && !pendiente && (
          <button onClick={() => setMostrarIniciar(v => !v)} className="btn-ghost text-xs py-1 px-2 flex items-center gap-1">
            <Plus size={12} /> Iniciar
          </button>
        )}
      </div>

      {finalizadas.length > 0 && (
        <div className="space-y-1.5 mb-2">
          {finalizadas.map(p => (
            <div key={p.id} className="text-xs px-3 py-2 rounded-lg" style={{ background: '#F1F3F5', color: '#5B6167' }}>
              {p.km_inicial ?? '—'} km → {p.km_final ?? '—'} km
              {p.realizado_por ? ` · ${p.realizado_por}` : ''}
              {p.terreno ? ` · ${p.terreno}` : ''}
            </div>
          ))}
        </div>
      )}

      {pendiente && (
        <div className="space-y-3 p-3 rounded-lg mb-2" style={{ background: 'rgba(245,158,11,0.08)', border: '1px solid rgba(245,158,11,0.25)' }}>
          <p className="text-xs" style={{ color: '#F59E0B' }}>
            Prueba iniciada ({pendiente.km_inicial ?? '—'} km) — completa los datos de cierre para finalizarla.
          </p>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="form-label">KM final *</label>
              <input type="number" className="input" value={formFinalizar.km_final ?? ''}
                onChange={(e) => setFormFinalizar(f => ({ ...f, km_final: numeroOUndefined(e.target.value) }))} />
            </div>
            <div>
              <label className="form-label">Combustible final (%) *</label>
              <input type="number" min={0} max={100} className="input" value={formFinalizar.combustible_final ?? ''}
                onChange={(e) => setFormFinalizar(f => ({ ...f, combustible_final: numeroOUndefined(e.target.value) }))} />
            </div>
            <div>
              <label className="form-label">Terreno</label>
              <input className="input" placeholder="Urbano, carretera..." value={formFinalizar.terreno ?? ''}
                onChange={(e) => setFormFinalizar(f => ({ ...f, terreno: e.target.value }))} />
            </div>
          </div>

          <label className="flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}>
            <input type="checkbox" checked={!!formFinalizar.en_presencia_cliente}
              onChange={(e) => setFormFinalizar(f => ({ ...f, en_presencia_cliente: e.target.checked }))} />
            Prueba realizada en presencia del cliente
          </label>
          {formFinalizar.en_presencia_cliente && (
            <div>
              <label className="form-label">Nombre acompañante *</label>
              <input className="input" value={formFinalizar.nombre_acompanante ?? ''}
                onChange={(e) => setFormFinalizar(f => ({ ...f, nombre_acompanante: e.target.value }))} />
            </div>
          )}

          <div>
            <label className="form-label">Observaciones técnicas</label>
            <textarea className="input resize-none" rows={3} value={formFinalizar.observaciones ?? ''}
              onChange={(e) => setFormFinalizar(f => ({ ...f, observaciones: e.target.value }))} />
          </div>

          <button
            onClick={() => finalizarMutation.mutate()}
            disabled={!formFinalizar.km_final || formFinalizar.combustible_final == null || formFinalizar.en_presencia_cliente == null || finalizarMutation.isPending}
            className="btn-primary text-sm w-full flex items-center justify-center gap-2"
          >
            {finalizarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : 'Finalizar prueba de ruta'}
          </button>
          {finalizarMutation.isError && (
            <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(finalizarMutation.error, 'No se pudo finalizar la prueba de ruta')}</p>
          )}
        </div>
      )}

      {mostrarIniciar && !pendiente && (
        <div className="space-y-3 p-3 rounded-lg" style={{ background: '#F1F3F5', border: '1px solid rgba(120,125,130,0.12)' }}>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="form-label">KM inicial *</label>
              <input type="number" className="input" value={formIniciar.km_inicial ?? ''}
                onChange={(e) => setFormIniciar(f => ({ ...f, km_inicial: numeroOUndefined(e.target.value) }))} />
            </div>
            <div>
              <label className="form-label">Combustible inicial (%) *</label>
              <input type="number" min={0} max={100} className="input" value={formIniciar.combustible_inicial ?? ''}
                onChange={(e) => setFormIniciar(f => ({ ...f, combustible_inicial: numeroOUndefined(e.target.value) }))} />
            </div>
          </div>
          <div>
            <label className="form-label">Realizado por</label>
            <input className="input" value={formIniciar.realizado_por ?? ''} onChange={(e) => setFormIniciar(f => ({ ...f, realizado_por: e.target.value }))} />
          </div>

          <button
            onClick={() => iniciarMutation.mutate()}
            disabled={!formIniciar.km_inicial || formIniciar.combustible_inicial == null || iniciarMutation.isPending}
            className="btn-primary text-sm w-full flex items-center justify-center gap-2"
          >
            {iniciarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : 'Iniciar prueba de ruta'}
          </button>
          {iniciarMutation.isError && (
            <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(iniciarMutation.error, 'No se pudo iniciar la prueba de ruta')}</p>
          )}
        </div>
      )}
    </div>
  )
}

// WHY (Fase 11 CTI v2, RN-PRF): opcional, decisión del Jefe de Taller — el
// sistema solo la "sugiere" (RN-PRF-004) si hubo prueba de ruta inicial
// finalizada, mostrando un hint, sin bloquear nada. Resultado binario:
// aprobada pasa la orden a 'control_calidad' automáticamente (lo hace el
// backend); no_aprobada la deja en 'en_reparacion' para seguir trabajándola.
function PruebaRutaFinalSection({ orden }: { orden: Orden }) {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: ['prueba-ruta-final', orden.id],
    queryFn: () => pruebaRutaFinalApi.listar(orden.id),
  })
  const { data: pruebasIniciales } = useQuery({
    queryKey: ['pruebas-ruta', orden.id],
    queryFn: () => diagnosticoApi.listarPruebasRuta(orden.id),
    enabled: orden.estado === 'en_reparacion',
  })

  const pruebas = data?.data.data ?? []
  const pendiente = pruebas.find(p => !p.finalizada)
  const finalizadas = pruebas.filter(p => p.finalizada)
  const yaAprobada = finalizadas.some(p => p.resultado === 'aprobada')
  const huboInicial = (pruebasIniciales?.data.data ?? []).some(p => p.finalizada)

  const [mostrarIniciar, setMostrarIniciar] = useState(false)
  const [formIniciar, setFormIniciar] = useState<Partial<PruebaRutaFinalIniciarInput>>({})
  const [formFinalizar, setFormFinalizar] = useState<Partial<PruebaRutaFinalFinalizarInput>>({})

  const invalidar = () => {
    qc.invalidateQueries({ queryKey: ['prueba-ruta-final', orden.id] })
    qc.invalidateQueries({ queryKey: ['orden', orden.id] })
  }

  const iniciarMutation = useMutation({
    mutationFn: () => pruebaRutaFinalApi.iniciar(orden.id, formIniciar as PruebaRutaFinalIniciarInput),
    onSuccess: () => { invalidar(); setFormIniciar({}); setMostrarIniciar(false) },
  })
  const finalizarMutation = useMutation({
    mutationFn: () => pruebaRutaFinalApi.finalizar(orden.id, pendiente!.id, formFinalizar as PruebaRutaFinalFinalizarInput),
    onSuccess: () => { invalidar(); setFormFinalizar({}) },
  })

  const numeroOUndefined = (v: string) => (v === '' ? undefined : parseInt(v))

  if (isLoading) return null
  if (orden.estado !== 'en_reparacion' && pruebas.length === 0) return null

  return (
    <div className="p-4 rounded-lg space-y-3" style={{ background: '#F1F3F5', border: '1px solid rgba(34,197,94,0.35)' }}>
      <div className="flex items-center justify-between">
        <h4 className="font-semibold text-white flex items-center gap-2 text-sm"><CheckCircle2 size={16} style={{ color: '#22C55E' }} /> Prueba de ruta final</h4>
        {orden.estado === 'en_reparacion' && !pendiente && !yaAprobada && (
          <button onClick={() => setMostrarIniciar(v => !v)} className="btn-ghost text-xs py-1 px-2 flex items-center gap-1">
            <Plus size={12} /> Iniciar
          </button>
        )}
      </div>

      {orden.estado === 'en_reparacion' && huboInicial && !pendiente && finalizadas.length === 0 && (
        <p className="text-xs" style={{ color: '#5B6167' }}>Sugerido: esta orden tuvo prueba de ruta inicial — se recomienda hacer también la final antes de pasar a control de calidad.</p>
      )}

      {finalizadas.length > 0 && (
        <div className="space-y-1.5">
          {finalizadas.map(p => (
            <div key={p.id} className="flex justify-between items-center text-xs px-3 py-2 rounded-lg" style={{ background: '#E4E7EB', color: '#5B6167' }}>
              <span>{p.km_inicial ?? '—'} km → {p.km_final ?? '—'} km{p.terreno ? ` · ${p.terreno}` : ''}</span>
              <span className={`badge ${p.resultado === 'aprobada' ? 'badge-success' : 'badge-danger'}`}>{p.resultado === 'aprobada' ? 'Aprobada' : 'No aprobada'}</span>
            </div>
          ))}
        </div>
      )}

      {pendiente && (
        <div className="space-y-3 p-3 rounded-lg" style={{ background: '#E4E7EB' }}>
          <p className="text-xs" style={{ color: '#5B6167' }}>
            Prueba iniciada ({pendiente.km_inicial ?? '—'} km) — completa los datos de cierre para finalizarla.
          </p>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="form-label">KM final *</label>
              <input type="number" className="input" value={formFinalizar.km_final ?? ''}
                onChange={(e) => setFormFinalizar(f => ({ ...f, km_final: numeroOUndefined(e.target.value) }))} />
            </div>
            <div>
              <label className="form-label">Combustible final (%) *</label>
              <input type="number" min={0} max={100} className="input" value={formFinalizar.combustible_final ?? ''}
                onChange={(e) => setFormFinalizar(f => ({ ...f, combustible_final: numeroOUndefined(e.target.value) }))} />
            </div>
            <div>
              <label className="form-label">Terreno</label>
              <input className="input" placeholder="Urbano, carretera..." value={formFinalizar.terreno ?? ''}
                onChange={(e) => setFormFinalizar(f => ({ ...f, terreno: e.target.value }))} />
            </div>
            <div>
              <label className="form-label">Resultado *</label>
              <select className="input" value={formFinalizar.resultado ?? ''}
                onChange={(e) => setFormFinalizar(f => ({ ...f, resultado: e.target.value as 'aprobada' | 'no_aprobada' }))}>
                <option value="">Seleccionar...</option>
                <option value="aprobada">Aprobada</option>
                <option value="no_aprobada">No aprobada</option>
              </select>
            </div>
          </div>

          <label className="flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}>
            <input type="checkbox" checked={!!formFinalizar.en_presencia_cliente}
              onChange={(e) => setFormFinalizar(f => ({ ...f, en_presencia_cliente: e.target.checked }))} />
            Prueba realizada en presencia del cliente
          </label>
          {formFinalizar.en_presencia_cliente && (
            <div>
              <label className="form-label">Nombre acompañante *</label>
              <input className="input" value={formFinalizar.nombre_acompanante ?? ''}
                onChange={(e) => setFormFinalizar(f => ({ ...f, nombre_acompanante: e.target.value }))} />
            </div>
          )}

          <div>
            <label className="form-label">Observaciones{formFinalizar.resultado === 'no_aprobada' ? ' *' : ''}</label>
            <textarea className="input resize-none" rows={3} value={formFinalizar.observaciones ?? ''}
              onChange={(e) => setFormFinalizar(f => ({ ...f, observaciones: e.target.value }))} />
          </div>

          <button
            onClick={() => finalizarMutation.mutate()}
            disabled={
              !formFinalizar.km_final || formFinalizar.combustible_final == null || formFinalizar.en_presencia_cliente == null
              || !formFinalizar.resultado || (formFinalizar.resultado === 'no_aprobada' && !(formFinalizar.observaciones ?? '').trim())
              || finalizarMutation.isPending
            }
            className="btn-primary text-sm w-full flex items-center justify-center gap-2"
          >
            {finalizarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : 'Finalizar prueba de ruta final'}
          </button>
          {finalizarMutation.isError && (
            <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(finalizarMutation.error, 'No se pudo finalizar la prueba de ruta final')}</p>
          )}
        </div>
      )}

      {mostrarIniciar && !pendiente && (
        <div className="space-y-3 p-3 rounded-lg" style={{ background: '#E4E7EB' }}>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="form-label">KM inicial *</label>
              <input type="number" className="input" value={formIniciar.km_inicial ?? ''}
                onChange={(e) => setFormIniciar(f => ({ ...f, km_inicial: numeroOUndefined(e.target.value) }))} />
            </div>
            <div>
              <label className="form-label">Combustible inicial (%) *</label>
              <input type="number" min={0} max={100} className="input" value={formIniciar.combustible_inicial ?? ''}
                onChange={(e) => setFormIniciar(f => ({ ...f, combustible_inicial: numeroOUndefined(e.target.value) }))} />
            </div>
          </div>
          <div>
            <label className="form-label">Realizado por</label>
            <input className="input" value={formIniciar.realizado_por ?? ''} onChange={(e) => setFormIniciar(f => ({ ...f, realizado_por: e.target.value }))} />
          </div>

          <button
            onClick={() => iniciarMutation.mutate()}
            disabled={!formIniciar.km_inicial || formIniciar.combustible_inicial == null || iniciarMutation.isPending}
            className="btn-primary text-sm w-full flex items-center justify-center gap-2"
          >
            {iniciarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : 'Iniciar prueba de ruta final'}
          </button>
          {iniciarMutation.isError && (
            <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(iniciarMutation.error, 'No se pudo iniciar la prueba de ruta final')}</p>
          )}
        </div>
      )}
    </div>
  )
}

// WHY (Fase 5.4 CTI v2, RN-CDG): primer control de tiempo del sistema — solo
// visible con la orden 'en_diagnostico'. refetchInterval da una cuenta
// regresiva "en vivo" sin meter nada nuevo al backend (el cálculo de
// vencido/minutos_restantes ya es on-demand ahí, ver services/
// control_diagnostico.py). Mientras no esté confirmado, agregar mano de
// obra/servicios/repuestos está bloqueado por el backend (RN-CDG-016) — el
// mensaje de acá es solo para que no sea sorpresa.
function ControlDiagnosticoSection({ orden }: { orden: Orden }) {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: ['control-diagnostico', orden.id],
    queryFn: () => controlDiagnosticoApi.get(orden.id),
    enabled: orden.estado === 'en_diagnostico',
    refetchInterval: 30_000,
    retry: false,
  })
  const { data: empleados } = useQuery({
    queryKey: ['empleados-disponibles'], queryFn: () => empleadosApi.disponibles(),
    enabled: orden.estado === 'en_diagnostico',
  })
  const { data: reasignaciones } = useQuery({
    queryKey: ['reasignaciones-tecnico', orden.id],
    queryFn: () => controlDiagnosticoApi.listarReasignaciones(orden.id),
    enabled: orden.estado === 'en_diagnostico',
  })

  const [jefeTallerId, setJefeTallerId] = useState('')
  const [mostrarReasignar, setMostrarReasignar] = useState(false)
  const [tecnicoReasignarId, setTecnicoReasignarId] = useState('')
  const [motivoReasignacion, setMotivoReasignacion] = useState('')

  const invalidar = () => {
    qc.invalidateQueries({ queryKey: ['control-diagnostico', orden.id] })
    qc.invalidateQueries({ queryKey: ['orden', orden.id] })
  }

  const prorrogaMutation = useMutation({
    mutationFn: () => controlDiagnosticoApi.autorizarProrroga(orden.id, jefeTallerId),
    onSuccess: invalidar,
  })
  const confirmarMutation = useMutation({
    mutationFn: () => controlDiagnosticoApi.confirmar(orden.id, jefeTallerId),
    onSuccess: () => { invalidar(); setJefeTallerId('') },
  })
  const reasignarMutation = useMutation({
    mutationFn: () => controlDiagnosticoApi.reasignarTecnico(orden.id, tecnicoReasignarId, motivoReasignacion || undefined),
    onSuccess: () => {
      invalidar()
      qc.invalidateQueries({ queryKey: ['reasignaciones-tecnico', orden.id] })
      setTecnicoReasignarId(''); setMotivoReasignacion(''); setMostrarReasignar(false)
    },
  })

  if (orden.estado !== 'en_diagnostico') return null
  if (isLoading) return null
  const control = data?.data.data
  if (!control) return null

  const colorEstado = control.confirmado
    ? '#22C55E'
    : control.vencido
      ? '#EF4444'
      : (control.minutos_restantes ?? 0) <= 15 ? '#F59E0B' : '#3B82F6'

  return (
    <div className="p-4 rounded-lg space-y-3" style={{ background: '#F1F3F5', border: `1px solid ${colorEstado}55` }}>
      <div className="flex items-center justify-between">
        <h4 className="font-semibold text-white flex items-center gap-2 text-sm"><Timer size={16} style={{ color: colorEstado }} /> Control del diagnóstico</h4>
        {control.confirmado ? (
          <span className="badge badge-success">Confirmado</span>
        ) : control.vencido ? (
          <span className="badge badge-danger">Vencido</span>
        ) : (
          <span className="badge badge-info">{control.minutos_restantes} min restantes</span>
        )}
      </div>

      {!control.confirmado && (
        <>
          <p className="text-xs" style={{ color: '#5B6167' }}>
            Prórrogas usadas: {control.prorrogas_autorizadas}/2 · Límite: {new Date(control.fecha_limite).toLocaleTimeString('es-CO', { hour: '2-digit', minute: '2-digit' })}
          </p>

          <div className="flex items-center gap-2 flex-wrap">
            <select value={jefeTallerId} onChange={(e) => setJefeTallerId(e.target.value)} className="input py-1.5 text-xs flex-1 min-w-[10rem]">
              <option value="">Jefe de taller...</option>
              {empleados?.data.data.map(e => <option key={e.id} value={e.id}>{e.nombre_completo}</option>)}
            </select>
            {control.prorrogas_disponibles > 0 && (
              <button
                onClick={() => prorrogaMutation.mutate()} disabled={!jefeTallerId || prorrogaMutation.isPending}
                className="btn-ghost text-xs py-1.5 px-3 flex items-center gap-1 whitespace-nowrap"
              >
                {prorrogaMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : null} + 15 min
              </button>
            )}
            <button
              onClick={() => confirmarMutation.mutate()} disabled={!jefeTallerId || confirmarMutation.isPending}
              className="btn-primary text-xs py-1.5 px-3 flex items-center gap-1 whitespace-nowrap"
            >
              {confirmarMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : null} Confirmar diagnóstico
            </button>
          </div>
          {prorrogaMutation.isError && (
            <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(prorrogaMutation.error, 'No se pudo autorizar la prórroga')}</p>
          )}
          {confirmarMutation.isError && (
            <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(confirmarMutation.error, 'No se pudo confirmar el diagnóstico')}</p>
          )}
          <p className="text-xs" style={{ color: '#6B7280' }}>
            Mientras no se confirme, no se puede agregar mano de obra, servicios ni repuestos.
          </p>
        </>
      )}

      {control.confirmado && (
        <p className="text-xs" style={{ color: '#5B6167' }}>
          Confirmado el {new Date(control.fecha_confirmacion ?? control.fecha_inicio).toLocaleString('es-CO')} — ya se puede presupuestar.
        </p>
      )}

      <div>
        <button onClick={() => setMostrarReasignar(v => !v)} className="btn-ghost text-xs py-1 px-2 flex items-center gap-1">
          <RefreshCw size={12} /> Reasignar técnico
        </button>
        {mostrarReasignar && !control.confirmado && (
          <div className="mt-2 space-y-2 p-3 rounded-lg" style={{ background: '#E4E7EB' }}>
            <select value={tecnicoReasignarId} onChange={(e) => setTecnicoReasignarId(e.target.value)} className="input text-xs w-full">
              <option value="">Nuevo técnico...</option>
              {empleados?.data.data.map(e => <option key={e.id} value={e.id}>{e.nombre_completo}</option>)}
            </select>
            <input
              value={motivoReasignacion} onChange={(e) => setMotivoReasignacion(e.target.value)}
              placeholder="Motivo (opcional)" className="input text-xs w-full"
            />
            <button
              onClick={() => reasignarMutation.mutate()} disabled={!tecnicoReasignarId || reasignarMutation.isPending}
              className="btn-primary text-xs w-full py-1.5 flex items-center justify-center gap-1"
            >
              {reasignarMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : null} Reasignar
            </button>
            {reasignarMutation.isError && (
              <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(reasignarMutation.error, 'No se pudo reasignar el técnico')}</p>
            )}
          </div>
        )}
        {mostrarReasignar && control.confirmado && (
          <p className="text-xs mt-1" style={{ color: '#6B7280' }}>El diagnóstico ya está confirmado — no se puede reasignar técnico.</p>
        )}
      </div>

      {(reasignaciones?.data.data.length ?? 0) > 0 && (
        <div className="space-y-1">
          <p className="text-xs" style={{ color: '#6B7280' }}>Historial de reasignaciones:</p>
          {reasignaciones!.data.data.map(r => (
            <div key={r.id} className="text-xs px-2 py-1 rounded" style={{ background: '#E4E7EB', color: '#5B6167' }}>
              {new Date(r.created_at).toLocaleString('es-CO')}{r.motivo ? ` — ${r.motivo}` : ''}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// WHY: expedición de formatos CCV (Documento 6 — Control de Calidad en
//      Reparación). Checklist grande (~62 ítems en 4 grupos) — cada ítem es
//      un toggle de 3 estados (sin evaluar / OK / MAL), no un checkbox
//      simple. Se reemplaza completo al re-guardar (mismo criterio que
//      Inventario), a diferencia de Prueba de Ruta que es append-only.
function ControlCalidadSection({ orden }: { orden: Orden }) {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: ['control-calidad', orden.id],
    queryFn: () => controlCalidadApi.get(orden.id),
    retry: false,
  })
  const control = data?.data.data ?? null

  const [expandido, setExpandido] = useState(false)
  const [inicializado, setInicializado] = useState(false)
  const [form, setForm] = useState<ControlCalidadInput>({})
  const [resultados, setResultados] = useState<Record<string, 'ok' | 'mal' | null>>({})

  if (control && !inicializado) {
    setForm({ ...control })
    const mapa: Record<string, 'ok' | 'mal' | null> = {}
    control.items.forEach(i => { mapa[i.item] = i.resultado })
    setResultados(mapa)
    setInicializado(true)
  }

  const guardarMutation = useMutation({
    mutationFn: () => {
      const items: ControlCalidadItemInput[] = GRUPOS_CONTROL_CALIDAD.flatMap(grupo =>
        ITEMS_CONTROL_CALIDAD[grupo]
          .filter(({ item }) => resultados[item])
          .map(({ item }) => ({ grupo, item, resultado: resultados[item] }))
      )
      return controlCalidadApi.registrar(orden.id, { ...form, items })
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['control-calidad', orden.id] })
      setExpandido(false)
    },
  })

  const toggleResultado = (item: string, valor: 'ok' | 'mal') =>
    setResultados(r => ({ ...r, [item]: r[item] === valor ? null : valor }))

  const numeroOUndefined = (v: string) => (v === '' ? undefined : parseInt(v))

  if (isLoading) return null

  return (
    <div>
      <div className="flex items-center justify-between mb-3">
        <h4 className="font-semibold text-white flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}>
          <ClipboardCheck size={16} style={{ color: '#3B82F6' }} /><span className="text-white">Control de calidad</span>
          {control && <span className="badge badge-success">Registrado</span>}
        </h4>
        {ESTADOS_EDITABLES.has(orden.estado) && (
          <button onClick={() => setExpandido(v => !v)} className="btn-ghost text-xs py-1 px-2 flex items-center gap-1">
            <Plus size={12} /> {control ? 'Editar' : 'Registrar'}
          </button>
        )}
      </div>

      {expandido && (
        <div className="space-y-4 p-3 rounded-lg" style={{ background: '#F1F3F5', border: '1px solid rgba(120,125,130,0.12)' }}>
          {GRUPOS_CONTROL_CALIDAD.map(grupo => (
            <div key={grupo}>
              <p className="form-label">{LABEL_GRUPO_CONTROL_CALIDAD[grupo]}</p>
              <div className="space-y-1">
                {ITEMS_CONTROL_CALIDAD[grupo].map(({ item, label }) => (
                  <div key={item} className="flex items-center justify-between text-xs py-1">
                    <span style={{ color: '#5B6167' }}>{label}</span>
                    <div className="flex gap-1 shrink-0">
                      <button type="button" onClick={() => toggleResultado(item, 'ok')} className="px-2 py-0.5 rounded text-[11px] font-medium"
                        style={resultados[item] === 'ok' ? { background: 'rgba(16,185,129,0.2)', color: '#047857' } : { background: 'rgba(120,125,130,0.1)', color: '#6B7280' }}>
                        OK
                      </button>
                      <button type="button" onClick={() => toggleResultado(item, 'mal')} className="px-2 py-0.5 rounded text-[11px] font-medium"
                        style={resultados[item] === 'mal' ? { background: 'rgba(239,68,68,0.2)', color: '#DC2626' } : { background: 'rgba(120,125,130,0.1)', color: '#6B7280' }}>
                        MAL
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="form-label">Incidentes reportados</label>
              <input type="number" min={0} className="input" value={form.numero_incidentes_reportados ?? ''}
                onChange={(e) => setForm(f => ({ ...f, numero_incidentes_reportados: numeroOUndefined(e.target.value) }))} />
            </div>
            <div>
              <label className="form-label">Incidentes resueltos</label>
              <input type="number" min={0} className="input" value={form.numero_incidentes_resueltos ?? ''}
                onChange={(e) => setForm(f => ({ ...f, numero_incidentes_resueltos: numeroOUndefined(e.target.value) }))} />
            </div>
          </div>

          <label className="flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}>
            <input type="checkbox" checked={!!form.requiere_retrabajo} onChange={(e) => setForm(f => ({ ...f, requiere_retrabajo: e.target.checked }))} />
            Vehículo requiere retrabajo
          </label>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="form-label">Inmediato</label>
              <textarea className="input resize-none" rows={2} value={form.trabajos_pendientes_inmediato ?? ''}
                onChange={(e) => setForm(f => ({ ...f, trabajos_pendientes_inmediato: e.target.value }))} />
            </div>
            <div>
              <label className="form-label">De ser posible</label>
              <textarea className="input resize-none" rows={2} value={form.trabajos_pendientes_de_ser_posible ?? ''}
                onChange={(e) => setForm(f => ({ ...f, trabajos_pendientes_de_ser_posible: e.target.value }))} />
            </div>
            <div>
              <label className="form-label">A prever</label>
              <textarea className="input resize-none" rows={2} value={form.trabajos_pendientes_a_prever ?? ''}
                onChange={(e) => setForm(f => ({ ...f, trabajos_pendientes_a_prever: e.target.value }))} />
            </div>
          </div>

          <button onClick={() => guardarMutation.mutate()} disabled={guardarMutation.isPending} className="btn-primary text-sm w-full flex items-center justify-center gap-2">
            {guardarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : 'Guardar control de calidad'}
          </button>
          {guardarMutation.isError && (
            <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(guardarMutation.error, 'No se pudo guardar el control de calidad')}</p>
          )}
        </div>
      )}
    </div>
  )
}

// WHY: expedición de formatos CCV (Documento 4 — Constancia de Reparación).
//      Las operaciones/repuestos autorizados o no ya existen (aprobado_cliente
//      vía Cotización) — este formulario solo agrega lo que falta:
//      autorización de entrega a un tercero + inspecciones periódicas.
function ConstanciaSection({ orden }: { orden: Orden }) {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: ['constancia-reparacion', orden.id],
    queryFn: () => constanciaApi.get(orden.id),
    retry: false,
  })
  const constancia = data?.data.data ?? null

  const [expandido, setExpandido] = useState(false)
  const [inicializado, setInicializado] = useState(false)
  const [form, setForm] = useState<ConstanciaReparacionInput>({})

  if (constancia && !inicializado) {
    setForm({ ...constancia })
    setInicializado(true)
  }

  const guardarMutation = useMutation({
    mutationFn: () => constanciaApi.registrar(orden.id, form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['constancia-reparacion', orden.id] })
      setExpandido(false)
    },
  })

  const inspecciones: { campo: 'inspeccion_5000' | 'inspeccion_10000' | 'inspeccion_15000'; label: string }[] = [
    { campo: 'inspeccion_5000', label: '5.000 km' },
    { campo: 'inspeccion_10000', label: '10.000 km' },
    { campo: 'inspeccion_15000', label: '15.000 km' },
  ]

  if (isLoading) return null

  return (
    <div>
      <div className="flex items-center justify-between mb-3">
        <h4 className="font-semibold text-white flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}>
          <FileCheck2 size={16} style={{ color: '#3B82F6' }} /><span className="text-white">Constancia de reparación</span>
          {constancia && <span className="badge badge-success">Registrada</span>}
        </h4>
        {ESTADOS_EDITABLES.has(orden.estado) && (
          <button onClick={() => setExpandido(v => !v)} className="btn-ghost text-xs py-1 px-2 flex items-center gap-1">
            <Plus size={12} /> {constancia ? 'Editar' : 'Registrar'}
          </button>
        )}
      </div>

      {expandido && (
        <div className="space-y-3 p-3 rounded-lg" style={{ background: '#F1F3F5', border: '1px solid rgba(120,125,130,0.12)' }}>
          <p className="text-xs" style={{ color: '#6B7280' }}>Diligenciar solo si el vehículo lo retira alguien distinto al cliente titular.</p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="form-label">Persona autorizada a retirar</label>
              <input className="input" value={form.persona_autorizada_retiro ?? ''} onChange={(e) => setForm(f => ({ ...f, persona_autorizada_retiro: e.target.value }))} />
            </div>
            <div>
              <label className="form-label">Dirección</label>
              <input className="input" value={form.direccion_autorizada_retiro ?? ''} onChange={(e) => setForm(f => ({ ...f, direccion_autorizada_retiro: e.target.value }))} />
            </div>
            <div>
              <label className="form-label">Teléfono</label>
              <input className="input" value={form.telefono_autorizada_retiro ?? ''} onChange={(e) => setForm(f => ({ ...f, telefono_autorizada_retiro: e.target.value }))} />
            </div>
          </div>

          <div>
            <label className="form-label">Inspecciones periódicas preventivas (fabricante)</label>
            <div className="flex gap-4">
              {inspecciones.map(({ campo, label }) => (
                <label key={campo} className="flex items-center gap-1.5 text-sm" style={{ color: '#5B6167' }}>
                  <input type="checkbox" checked={!!form[campo]} onChange={(e) => setForm(f => ({ ...f, [campo]: e.target.checked }))} />
                  {label}
                </label>
              ))}
            </div>
          </div>

          <label className="flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}>
            <input type="checkbox" checked={!!form.entrega_repuestos} onChange={(e) => setForm(f => ({ ...f, entrega_repuestos: e.target.checked }))} />
            Se entregaron al cliente los repuestos reemplazados
          </label>

          <button onClick={() => guardarMutation.mutate()} disabled={guardarMutation.isPending} className="btn-primary text-sm w-full flex items-center justify-center gap-2">
            {guardarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : 'Guardar constancia'}
          </button>
          {guardarMutation.isError && (
            <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(guardarMutation.error, 'No se pudo guardar la constancia')}</p>
          )}
        </div>
      )}
    </div>
  )
}

// WHY (auditoría CTI v2, RN-AST): Inspección y Asignación de Técnico
// separadas en 2 pasos — antes una sola llamada. Mientras orden.fecha_inspeccion
// esté vacío se muestra el paso de Inspección; una vez completado, el paso
// de Asignación (que además bloquea si se marcó que requiere prueba de
// ruta y esta todavía no está finalizada — ver PruebaRutaSection arriba).
function InspeccionForm({ orden }: { orden: Orden }) {
  const qc = useQueryClient()
  const [nuevoHallazgo, setNuevoHallazgo] = useState('')

  const { data: sintomas, refetch: refetchSintomas } = useQuery({
    queryKey: ['sintomas', orden.id],
    queryFn: () => recepcionApi.listarSintomas(orden.id),
  })
  const { data: pruebasData } = useQuery({
    queryKey: ['pruebas-ruta', orden.id],
    queryFn: () => diagnosticoApi.listarPruebasRuta(orden.id),
    enabled: !!orden.fecha_inspeccion && orden.requiere_prueba_ruta,
  })
  const hayPruebaRutaFinalizada = (pruebasData?.data.data ?? []).some(p => p.finalizada)

  const invalidarOrden = () => {
    qc.invalidateQueries({ queryKey: ['ordenes'] })
    qc.invalidateQueries({ queryKey: ['orden', orden.id] })
  }

  const hallazgoMutation = useMutation({
    mutationFn: () => recepcionApi.agregarSintoma(orden.id, {
      descripcion_problema: nuevoHallazgo,
      origen: 'inspeccion',
    }),
    onSuccess: () => { setNuevoHallazgo(''); refetchSintomas() },
  })

  const sintomasYHallazgos = (
    <div>
      <p className="text-xs mb-1.5" style={{ color: '#5B6167' }}>Síntomas y hallazgos</p>
      <div className="space-y-1 mb-2">
        {sintomas?.data.data.map(s => (
          <div key={s.id} className="text-xs px-2 py-1 rounded flex justify-between" style={{ background: '#E4E7EB' }}>
            <span className="text-white">{s.descripcion_problema}</span>
            <span style={{ color: s.origen === 'inspeccion' ? '#3B82F6' : '#6B7280' }}>{s.origen}</span>
          </div>
        ))}
      </div>
      <div className="flex gap-2">
        <input value={nuevoHallazgo} onChange={(e) => setNuevoHallazgo(e.target.value)} placeholder="Agregar hallazgo de inspección..." className="input flex-1 text-sm" />
        <button onClick={() => hallazgoMutation.mutate()} disabled={nuevoHallazgo.trim().length < 5 || hallazgoMutation.isPending} className="btn-ghost text-xs px-2">
          {hallazgoMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />}
        </button>
      </div>
    </div>
  )

  if (!orden.fecha_inspeccion) {
    return <InspeccionarPaso orden={orden} sintomasYHallazgos={sintomasYHallazgos} onDone={invalidarOrden} />
  }

  if (orden.requiere_prueba_ruta && !hayPruebaRutaFinalizada) {
    return (
      <div className="p-4 rounded-lg space-y-2" style={{ background: '#F1F3F5', border: '1px solid rgba(245,158,11,0.35)' }}>
        <h4 className="font-semibold text-white flex items-center gap-2 text-sm"><ClipboardCheck size={16} style={{ color: '#F59E0B' }} /> Inspección completada</h4>
        <p className="text-xs" style={{ color: '#F59E0B' }}>
          Esta orden requiere prueba de ruta antes de asignar técnico (RN-INS-007/008) — complétala en la sección "Prueba de ruta" arriba.
        </p>
      </div>
    )
  }

  return <AsignarTecnicoPaso orden={orden} sintomasYHallazgos={sintomasYHallazgos} onDone={invalidarOrden} />
}

function InspeccionarPaso({ orden, sintomasYHallazgos, onDone }: { orden: Orden; sintomasYHallazgos: React.ReactNode; onDone: () => void }) {
  const [requierePruebaRuta, setRequierePruebaRuta] = useState<'si' | 'no' | ''>('')
  const [observaciones, setObservaciones] = useState('')

  const inspeccionarMutation = useMutation({
    mutationFn: () => ordenesApi.inspeccionar(orden.id, {
      requiere_prueba_ruta: requierePruebaRuta === 'si',
      observaciones_inspeccion: observaciones || undefined,
    }),
    onSuccess: onDone,
  })

  return (
    <div className="p-4 rounded-lg space-y-3" style={{ background: '#F1F3F5', border: '1px solid rgba(59,130,246,0.35)' }}>
      <h4 className="font-semibold text-white flex items-center gap-2 text-sm"><ClipboardCheck size={16} style={{ color: '#3B82F6' }} /> Inspección</h4>

      {sintomasYHallazgos}

      <select value={requierePruebaRuta} onChange={(e) => setRequierePruebaRuta(e.target.value as 'si' | 'no' | '')} className="input text-sm w-full">
        <option value="">¿Requiere prueba de ruta?...</option>
        <option value="si">Sí requiere prueba de ruta</option>
        <option value="no">No requiere prueba de ruta</option>
      </select>
      <textarea value={observaciones} onChange={(e) => setObservaciones(e.target.value)} placeholder="Observaciones de inspección (opcional)" className="input text-sm w-full" rows={2} />

      {inspeccionarMutation.isError && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(inspeccionarMutation.error, 'Error al completar la inspección')}
        </p>
      )}

      <button
        onClick={() => inspeccionarMutation.mutate()}
        disabled={requierePruebaRuta === '' || inspeccionarMutation.isPending}
        className="btn-primary text-sm w-full flex items-center justify-center gap-2"
      >
        {inspeccionarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <ChevronRight size={14} />}
        Completar inspección
      </button>
    </div>
  )
}

function AsignarTecnicoPaso({ orden, sintomasYHallazgos, onDone }: { orden: Orden; sintomasYHallazgos: React.ReactNode; onDone: () => void }) {
  const [tecnicoId, setTecnicoId] = useState('')
  const { data: empleados } = useQuery({ queryKey: ['empleados-disponibles'], queryFn: () => empleadosApi.disponibles() })

  const asignarMutation = useMutation({
    mutationFn: () => ordenesApi.asignarTecnico(orden.id, { tecnico_id: tecnicoId }),
    onSuccess: onDone,
  })

  return (
    <div className="p-4 rounded-lg space-y-3" style={{ background: '#F1F3F5', border: '1px solid rgba(59,130,246,0.35)' }}>
      <h4 className="font-semibold text-white flex items-center gap-2 text-sm"><ClipboardCheck size={16} style={{ color: '#3B82F6' }} /> Asignar técnico responsable</h4>

      {sintomasYHallazgos}

      <select value={tecnicoId} onChange={(e) => setTecnicoId(e.target.value)} className="input text-sm w-full">
        <option value="">Técnico responsable...</option>
        {empleados?.data.data.map(e => <option key={e.id} value={e.id}>{e.nombre_completo}</option>)}
      </select>

      {asignarMutation.isError && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(asignarMutation.error, 'Error al asignar técnico')}
        </p>
      )}

      <button
        onClick={() => asignarMutation.mutate()}
        disabled={!tecnicoId || asignarMutation.isPending}
        className="btn-primary text-sm w-full flex items-center justify-center gap-2"
      >
        {asignarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <ChevronRight size={14} />}
        Asignar técnico y pasar a diagnóstico
      </button>
    </div>
  )
}

// WHY: atajo para traer de una vez la mano de obra + repuestos de un
//      paquete ya armado (módulo Paquetes de Servicio), en vez de agregar
//      cada servicio/repuesto uno por uno. No es todo o nada: lo que no se
//      pudo agregar (repuesto sin vincular a inventario o sin stock) queda
//      como alerta, no bloquea el resto.
function AgregarPaqueteSection({ orden }: { orden: Orden }) {
  const qc = useQueryClient()
  const [addPaquete, setAddPaquete] = useState(false)
  const [paqueteId, setPaqueteId] = useState('')
  const [resultado, setResultado] = useState<AplicarPaqueteResultado | null>(null)

  const { data: paquetes, isError: paquetesError, isLoading: paquetesLoading, refetch: refetchPaquetes } = useQuery({
    queryKey: ['paquetes-activos'],
    queryFn: () => paquetesApi.list({ estado: 'activo', per_page: 100 }),
    enabled: addPaquete,
  })

  const aplicarMutation = useMutation({
    mutationFn: () => paquetesApi.aplicarAOrden(orden.id, paqueteId),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['ordenes'] })
      qc.invalidateQueries({ queryKey: ['orden', orden.id] })
      qc.invalidateQueries({ queryKey: ['cotizacion-resumen', orden.id] })
      qc.invalidateQueries({ queryKey: ['paquetes-aplicados', orden.id] })
      setResultado(res.data.data ?? null)
      setAddPaquete(false)
      setPaqueteId('')
    },
  })

  if (!ESTADOS_EDITABLES.has(orden.estado) && !resultado) return null

  return (
    <div>
      <div className="flex items-center justify-between mb-3">
        <h4 className="font-semibold flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}><Boxes size={16} style={{ color: '#3B82F6' }} /><span className="text-white">Paquetes de servicio</span></h4>
        {ESTADOS_EDITABLES.has(orden.estado) && !addPaquete && (
          <button onClick={() => setAddPaquete(true)} className="btn-ghost text-xs py-1 px-2 flex items-center gap-1"><Plus size={12} /> Agregar paquete</button>
        )}
      </div>
      {addPaquete && (
        <div>
          <div className="flex gap-2">
            <select value={paqueteId} onChange={(e) => setPaqueteId(e.target.value)} disabled={paquetesLoading || paquetesError} className="input flex-1">
              <option value="">{paquetesLoading ? 'Cargando paquetes...' : 'Seleccionar paquete...'}</option>
              {paquetes?.data.data.map(p => <option key={p.id} value={p.id}>{p.nombre} ({p.codigo})</option>)}
            </select>
            <button onClick={() => aplicarMutation.mutate()} disabled={!paqueteId || aplicarMutation.isPending} className="btn-primary text-sm px-3">
              {aplicarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : 'OK'}
            </button>
            <button onClick={() => setAddPaquete(false)} className="btn-ghost text-sm px-2"><X size={14} /></button>
          </div>
          {paquetesError && (
            <p className="mt-1.5 text-xs flex items-center gap-1.5" style={{ color: '#EF4444' }}>
              <AlertTriangle size={12} className="shrink-0" /> No se pudieron cargar los paquetes — revisa tu conexión con el servidor.
              <button onClick={() => refetchPaquetes()} className="underline">Reintentar</button>
            </p>
          )}
        </div>
      )}
      {resultado && (
        <div className="mt-2 p-3 rounded-lg text-xs space-y-1.5" style={{ background: '#F1F3F5', border: '1px solid rgba(120,125,130,0.15)' }}>
          <p style={{ color: '#5B6167' }}>
            Se agregaron {resultado.mano_obra_agregada} línea(s) de mano de obra y {resultado.productos_agregados} repuesto(s).
          </p>
          {resultado.alertas.length > 0 && (
            <ul className="space-y-1">
              {resultado.alertas.map((a, i) => (
                <li key={i} className="flex items-start gap-1.5" style={{ color: '#F59E0B' }}>
                  <AlertTriangle size={12} className="shrink-0 mt-0.5" /> {a}
                </li>
              ))}
            </ul>
          )}
          <button onClick={() => setResultado(null)} className="btn-ghost text-xs px-2 py-1">Cerrar</button>
        </div>
      )}
    </div>
  )
}

// WHY: compartido entre DocumentoRow (6 formatos genéricos) y
//      PaqueteAplicadoRow (Paquete de Reparación) — pre-llena email/celular
//      con los datos ya guardados del Cliente de la orden, pero deja ambos
//      campos editables (el asesor puede mandarlo a otro destinatario).
function EnviarDocumentoModal({
  orden, tipo, paqueteAplicadoId, onClose,
}: { orden: Orden; tipo: TipoDocumento; paqueteAplicadoId?: string; onClose: () => void }) {
  const { data: clienteData } = useQuery({
    queryKey: ['cliente', orden.cliente_id],
    queryFn: () => clientesApi.get(orden.cliente_id),
  })
  const cliente = clienteData?.data.data
  const [email, setEmail] = useState('')
  const [telefono, setTelefono] = useState('')
  const [emailPrecargado, setEmailPrecargado] = useState(false)
  const [telefonoPrecargado, setTelefonoPrecargado] = useState(false)

  useEffect(() => {
    if (cliente && !emailPrecargado) {
      setEmail(cliente.email ?? '')
      setEmailPrecargado(true)
    }
    if (cliente && !telefonoPrecargado) {
      setTelefono(cliente.telefono ?? '')
      setTelefonoPrecargado(true)
    }
  }, [cliente, emailPrecargado, telefonoPrecargado])

  const emailMutation = useMutation({
    mutationFn: () => documentosApi.enviarEmail(orden.id, tipo, email, paqueteAplicadoId),
  })
  const whatsappMutation = useMutation({
    mutationFn: () => documentosApi.enviarWhatsApp(orden.id, tipo, telefono, paqueteAplicadoId),
  })

  return (
    <Modal title="Enviar documento" onClose={onClose}>
      <div className="space-y-4">
        <div>
          <label className="text-xs" style={{ color: '#5B6167' }}>Correo electrónico</label>
          <div className="flex gap-2 mt-1">
            <input
              type="email" value={email} onChange={(e) => setEmail(e.target.value)}
              placeholder="cliente@correo.com" className="input flex-1 text-sm"
            />
            <button
              onClick={() => emailMutation.mutate()} disabled={!email || emailMutation.isPending}
              className="btn-primary text-xs px-3 flex items-center gap-1"
            >
              {emailMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : <Mail size={12} />} Enviar
            </button>
          </div>
          {emailMutation.isError && (
            <p className="text-xs mt-1" style={{ color: '#EF4444' }}>{apiErrorMessage(emailMutation.error, 'No se pudo enviar el correo')}</p>
          )}
          {emailMutation.isSuccess && <p className="text-xs mt-1" style={{ color: '#22C55E' }}>Correo enviado.</p>}
        </div>
        <div>
          <label className="text-xs" style={{ color: '#5B6167' }}>WhatsApp</label>
          <div className="flex gap-2 mt-1">
            <input
              type="tel" value={telefono} onChange={(e) => setTelefono(e.target.value)}
              placeholder="3001234567" className="input flex-1 text-sm"
            />
            <button
              onClick={() => whatsappMutation.mutate()} disabled={!telefono || whatsappMutation.isPending}
              className="btn-primary text-xs px-3 flex items-center gap-1"
            >
              {whatsappMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : <Send size={12} />} Enviar
            </button>
          </div>
          {whatsappMutation.isError && (
            <p className="text-xs mt-1" style={{ color: '#EF4444' }}>{apiErrorMessage(whatsappMutation.error, 'No se pudo enviar por WhatsApp')}</p>
          )}
          {whatsappMutation.isSuccess && <p className="text-xs mt-1" style={{ color: '#22C55E' }}>Enviado por WhatsApp.</p>}
        </div>
      </div>
    </Modal>
  )
}

// WHY: checklist de ejecución del Documento 7 (Paquete de Reparación) — cada
//      vez que se aplica un paquete a la orden (AgregarPaqueteSection) se
//      crea una entrada acá; el técnico marca "OK" por línea a medida que
//      ejecuta y solo entonces tiene sentido expedir el PDF firmado.
function PaqueteAplicadoRow({ orden, aplicado }: { orden: Orden; aplicado: PaqueteAplicado }) {
  const qc = useQueryClient()
  const [expandido, setExpandido] = useState(false)
  const [firmando, setFirmando] = useState(false)
  const [enviando, setEnviando] = useState(false)

  const invalidar = () => qc.invalidateQueries({ queryKey: ['paquetes-aplicados', orden.id] })

  const marcarMutation = useMutation({
    mutationFn: ({ itemId, completado }: { itemId: string; completado: boolean }) =>
      paquetesAplicadosApi.marcarItem(orden.id, aplicado.id, itemId, completado),
    onSuccess: invalidar,
  })

  const { data: firmasData } = useQuery({
    queryKey: ['documento-firmas', orden.id, 'paquete_reparacion', aplicado.id],
    queryFn: () => documentosApi.listarFirmas(orden.id, 'paquete_reparacion', aplicado.id),
  })
  const firmado = (firmasData?.data.data ?? []).some(f => f.rol_firmante === 'asesor')

  const firmarMutation = useMutation({
    mutationFn: (archivo: Blob) =>
      documentosApi.capturarFirma(orden.id, 'paquete_reparacion', 'asesor', archivo, undefined, undefined, aplicado.id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['documento-firmas', orden.id, 'paquete_reparacion', aplicado.id] })
      setFirmando(false)
    },
  })

  const pdfMutation = useMutation({
    mutationFn: async () => {
      try {
        const res = await documentosApi.descargarPdf(orden.id, 'paquete_reparacion', aplicado.id)
        const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
        window.open(url, '_blank')
      } catch (err) {
        throw new Error(await blobErrorMessage(err, 'No se pudo generar el PDF'))
      }
    },
  })

  const completados = aplicado.items.filter(i => i.completado).length

  return (
    <div className="p-3 rounded-lg" style={{ background: '#F1F3F5', border: '1px solid rgba(120,125,130,0.12)' }}>
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <button onClick={() => setExpandido(e => !e)} className="text-sm text-white flex items-center gap-2 text-left">
          <ChevronRight size={14} style={{ color: '#5B6167', transform: expandido ? 'rotate(90deg)' : undefined }} />
          {aplicado.paquete_nombre} <span style={{ color: '#6B7280' }}>[{aplicado.paquete_codigo}]</span>
        </button>
        <div className="flex items-center gap-2 shrink-0">
          <span className="badge badge-neutral">{completados}/{aplicado.items.length} OK</span>
          <span className={`badge ${firmado ? 'badge-success' : 'badge-neutral'}`}>{firmado ? 'Firmado' : 'Sin firmar'}</span>
          <button onClick={() => setFirmando(true)} className="btn-ghost p-1" title="Firmar como Asesor de Servicio">
            <PenTool size={12} />
          </button>
          <button onClick={() => pdfMutation.mutate()} disabled={pdfMutation.isPending} className="btn-ghost text-xs px-2 flex items-center gap-1">
            {pdfMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : <Download size={12} />} PDF
          </button>
          <button onClick={() => setEnviando(true)} className="btn-ghost text-xs px-2 flex items-center gap-1">
            <Send size={12} /> Enviar
          </button>
        </div>
      </div>
      {pdfMutation.isError && (
        <p className="text-xs mt-1.5" style={{ color: '#EF4444' }}>{pdfMutation.error instanceof Error ? pdfMutation.error.message : 'No se pudo generar el PDF'}</p>
      )}
      {expandido && (
        <div className="mt-2 space-y-1">
          {aplicado.items.map(item => (
            <label key={item.id} className="flex items-center gap-2 py-1.5 px-2 rounded text-xs" style={{ background: '#E4E7EB' }}>
              <input
                type="checkbox"
                checked={item.completado}
                onChange={(e) => marcarMutation.mutate({ itemId: item.id, completado: e.target.checked })}
              />
              <span style={{ color: '#6B7280' }} className="w-20 shrink-0">{item.codigo || '—'}</span>
              <span className="text-white flex-1">{item.descripcion}</span>
              <span className="badge badge-neutral shrink-0">{item.tipo_formato === 'operacion' ? 'OPERACION' : 'REFERENCIA'}</span>
            </label>
          ))}
        </div>
      )}
      {firmando && (
        <Modal title="Firma — Asesor de Servicio" onClose={() => setFirmando(false)}>
          <FirmaCanvas onGuardar={(archivo) => firmarMutation.mutate(archivo)} guardando={firmarMutation.isPending} />
          {firmarMutation.isError && (
            <p className="text-xs mt-2" style={{ color: '#EF4444' }}>{apiErrorMessage(firmarMutation.error, 'No se pudo guardar la firma')}</p>
          )}
        </Modal>
      )}
      {enviando && (
        <EnviarDocumentoModal orden={orden} tipo="paquete_reparacion" paqueteAplicadoId={aplicado.id} onClose={() => setEnviando(false)} />
      )}
    </div>
  )
}

function PaquetesAplicadosSection({ orden }: { orden: Orden }) {
  const { data } = useQuery({
    queryKey: ['paquetes-aplicados', orden.id],
    queryFn: () => paquetesAplicadosApi.listarPorOrden(orden.id),
  })
  const aplicados = data?.data.data ?? []

  if (aplicados.length === 0) return null

  return (
    <div>
      <h4 className="font-semibold text-white flex items-center gap-2 text-sm mb-3" style={{ color: '#5B6167' }}>
        <ClipboardCheck size={16} style={{ color: '#3B82F6' }} /><span className="text-white">Paquetes de Reparación — checklist de ejecución</span>
      </h4>
      <div className="space-y-2">
        {aplicados.map(a => <PaqueteAplicadoRow key={a.id} orden={orden} aplicado={a} />)}
      </div>
    </div>
  )
}

// WHY: aprobación del cliente por línea (mano de obra + repuestos) vía
//      link mágico — extiende M3 en vez de duplicar el presupuesto, ver
//      docs/Requerimientos/04_aprobacion_cliente.md.
function CotizacionSection({ orden }: { orden: Orden }) {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: ['cotizacion-resumen', orden.id],
    queryFn: () => cotizacionApi.resumen(orden.id),
  })
  // WHY (Fase 9 CTI v2, RN-PLA): solo se necesita la lista de técnicos
  // cuando la orden ya está 'aprobada' — evita el fetch en el resto de
  // estados donde la sección de ejecutor no se muestra.
  const { data: empleadosData } = useQuery({
    queryKey: ['empleados-disponibles'],
    queryFn: () => empleadosApi.disponibles(),
    enabled: orden.estado === 'aprobada',
  })
  const compartirMutation = useMutation({
    mutationFn: () => cotizacionApi.compartir(orden.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['cotizacion-resumen', orden.id] }),
  })
  const nuevaVersionMutation = useMutation({
    mutationFn: () => cotizacionApi.nuevaVersion(orden.id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['cotizacion-resumen', orden.id] })
      qc.invalidateQueries({ queryKey: ['orden', orden.id] })
    },
  })
  const invalidarResumen = () => qc.invalidateQueries({ queryKey: ['cotizacion-resumen', orden.id] })
  const ejecutorManoObraMutation = useMutation({
    mutationFn: ({ manoObraId, ejecutorId }: { manoObraId: string; ejecutorId: string }) =>
      planificacionApi.asignarEjecutorManoObra(orden.id, manoObraId, ejecutorId),
    onSuccess: invalidarResumen,
  })
  const ejecutorServicioMutation = useMutation({
    mutationFn: ({ servicioId, ejecutorId }: { servicioId: string; ejecutorId: string }) =>
      planificacionApi.asignarEjecutorServicio(orden.id, servicioId, ejecutorId),
    onSuccess: invalidarResumen,
  })

  const resumen = data?.data.data
  const empleados = empleadosData?.data.data ?? []
  const tecnicoSugerido = empleados.find(e => e.id === orden.tecnico_id)

  if (isLoading) return null
  if (!resumen || (resumen.mano_obra.length === 0 && resumen.servicios.length === 0 && resumen.productos.length === 0)) return null

  const estadoLinea = (aprobado: boolean | null) => {
    if (aprobado === null) return <span className="badge badge-neutral">Pendiente</span>
    return aprobado ? <span className="badge badge-success">Aprobado</span> : <span className="badge badge-danger">Rechazado</span>
  }

  // WHY (RN-PLA-007/008/009/014): solo se pide ejecutor sobre líneas ya
  // aprobadas por el cliente y mientras la orden está 'aprobada' — una vez
  // se pasa a 'en_reparacion' el gate del backend ya exigió que todas lo
  // tuvieran, así que dejaría de tener sentido seguir editándolo aquí.
  const ejecutorSelector = (lineaId: string, ejecutorId: string | null, tipo: 'mano_obra' | 'servicio') => (
    <select
      value={ejecutorId ?? ''}
      onChange={(e) => {
        if (!e.target.value) return
        if (tipo === 'mano_obra') ejecutorManoObraMutation.mutate({ manoObraId: lineaId, ejecutorId: e.target.value })
        else ejecutorServicioMutation.mutate({ servicioId: lineaId, ejecutorId: e.target.value })
      }}
      className="input py-1 text-xs w-auto min-w-[10rem]"
    >
      <option value="">Ejecutor...</option>
      {empleados.map(e => (
        <option key={e.id} value={e.id}>{e.nombre_completo}{e.tipo_tecnico === 'externo' ? ' (externo)' : ''}</option>
      ))}
    </select>
  )

  return (
    <div className="p-4 rounded-lg space-y-3" style={{ background: '#F1F3F5', border: '1px solid rgba(34,197,94,0.35)' }}>
      <h4 className="font-semibold text-white flex items-center gap-2 text-sm"><FileCheck2 size={16} style={{ color: '#22C55E' }} /> Cotización — aprobación del cliente</h4>

      {orden.estado === 'aprobada' && (
        <p className="text-xs" style={{ color: '#5B6167' }}>
          Asigna un ejecutor a cada línea aprobada antes de pasar a "en reparación" (RN-PLA-014).
          {tecnicoSugerido && <> Sugerido: <strong className="text-white">{tecnicoSugerido.nombre_completo}</strong> (técnico del diagnóstico).</>}
        </p>
      )}

      <div className="space-y-1.5">
        {resumen.mano_obra.map(m => (
          <div key={m.id} className="flex justify-between items-center py-2 px-3 rounded-lg text-sm gap-2 flex-wrap" style={{ background: '#E4E7EB' }}>
            <span className="text-white truncate mr-2">{m.descripcion}</span>
            <div className="flex items-center gap-2 shrink-0">
              <span style={{ color: '#5B6167' }}>${parseFloat(m.valor_final_aplicado).toLocaleString()}</span>
              {estadoLinea(m.aprobado_cliente)}
              {orden.estado === 'aprobada' && m.aprobado_cliente && ejecutorSelector(m.id, m.ejecutor_id, 'mano_obra')}
            </div>
          </div>
        ))}
        {resumen.servicios.map(s => (
          <div key={s.id} className="flex justify-between items-center py-2 px-3 rounded-lg text-sm gap-2 flex-wrap" style={{ background: '#E4E7EB' }}>
            <span className="text-white truncate mr-2">{s.descripcion} x{s.cantidad}</span>
            <div className="flex items-center gap-2 shrink-0">
              <span style={{ color: '#5B6167' }}>${parseFloat(s.subtotal).toLocaleString()}</span>
              {estadoLinea(s.aprobado_cliente)}
              {orden.estado === 'aprobada' && s.aprobado_cliente && ejecutorSelector(s.id, s.ejecutor_id, 'servicio')}
            </div>
          </div>
        ))}
        {resumen.productos.map(p => (
          <div key={p.id} className="flex justify-between items-center py-2 px-3 rounded-lg text-sm" style={{ background: '#E4E7EB' }}>
            <span className="text-white truncate mr-2">{p.descripcion} x{p.cantidad}</span>
            <div className="flex items-center gap-2 shrink-0">
              <span style={{ color: '#5B6167' }}>${parseFloat(p.subtotal).toLocaleString()}</span>
              {estadoLinea(p.aprobado_cliente)}
            </div>
          </div>
        ))}
      </div>

      {orden.estado === 'pendiente_aprobacion' && (
        resumen.token_activo ? (
          <div className="text-xs space-y-1.5" style={{ color: '#5B6167' }}>
            <p>Link compartido con el cliente{resumen.fecha_expiracion_activa ? ` — vence el ${new Date(resumen.fecha_expiracion_activa).toLocaleDateString('es-CO')}` : ''}:</p>
            <div className="flex items-center gap-2">
              <input readOnly value={resumen.url_activa ?? ''} onFocus={(e) => e.target.select()} className="input flex-1 text-xs" />
              <button onClick={() => navigator.clipboard.writeText(resumen.url_activa ?? '')} className="btn-ghost text-xs px-2 flex items-center gap-1"><Copy size={12} /> Copiar</button>
            </div>
          </div>
        ) : (
          <button onClick={() => compartirMutation.mutate()} disabled={compartirMutation.isPending} className="btn-primary text-sm w-full flex items-center justify-center gap-2">
            {compartirMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />}
            Enviar cotización al cliente
          </button>
        )
      )}
      {compartirMutation.isError && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(compartirMutation.error, 'Error al compartir cotización')}
        </p>
      )}
      {(ejecutorManoObraMutation.isError || ejecutorServicioMutation.isError) && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(ejecutorManoObraMutation.error ?? ejecutorServicioMutation.error, 'Error al asignar ejecutor')}
        </p>
      )}

      {orden.estado === 'rechazada' && (
        <button
          onClick={() => nuevaVersionMutation.mutate()}
          disabled={nuevaVersionMutation.isPending}
          className="btn-primary text-sm w-full flex items-center justify-center gap-2"
        >
          {nuevaVersionMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />}
          Generar nueva versión de cotización (v{resumen.version_cotizacion + 1})
        </button>
      )}
      {nuevaVersionMutation.isError && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(nuevaVersionMutation.error, 'Error al generar nueva versión')}
        </p>
      )}
    </div>
  )
}

const ROL_LABEL: Record<RolFirmante, string> = { asesor: 'Asesor', cliente: 'Cliente', jefe_taller: 'Jefe de Taller' }

// WHY: piloto de expedición de formatos CCV (docs/FORMATOS_CCV_Yas_16072026) —
// solo estos 2 formatos por ahora (datos ya existentes en la orden); el resto
// del mapeo queda documentado como roadmap.
const DOCUMENTOS: { tipo: TipoDocumento; titulo: string; roles: RolFirmante[] }[] = [
  { tipo: 'sintomas_solicitud', titulo: 'Síntomas y Solicitud de Reparación', roles: ['asesor', 'jefe_taller'] },
  { tipo: 'cotizacion', titulo: 'Presupuesto y Autorización de Reparación', roles: ['asesor', 'cliente'] },
  { tipo: 'inventario', titulo: 'Inventario', roles: ['asesor', 'cliente'] },
  { tipo: 'prueba_ruta', titulo: 'Prueba de Ruta', roles: [] },
  { tipo: 'control_calidad', titulo: 'Control de Calidad en Reparación', roles: ['jefe_taller', 'asesor'] },
  { tipo: 'constancia_reparacion', titulo: 'Constancia de Reparación', roles: ['cliente', 'asesor', 'jefe_taller'] },
]

function DocumentoRow({ orden, tipo, titulo, roles }: { orden: Orden; tipo: TipoDocumento; titulo: string; roles: RolFirmante[] }) {
  const qc = useQueryClient()
  const [rolFirmando, setRolFirmando] = useState<RolFirmante | null>(null)
  const [enviando, setEnviando] = useState(false)

  const { data } = useQuery({
    queryKey: ['documento-firmas', orden.id, tipo],
    queryFn: () => documentosApi.listarFirmas(orden.id, tipo),
  })
  const firmasPorRol = new Set((data?.data.data ?? []).map(f => f.rol_firmante))

  const firmarMutation = useMutation({
    mutationFn: (archivo: Blob) => documentosApi.capturarFirma(orden.id, tipo, rolFirmando as RolFirmante, archivo),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['documento-firmas', orden.id, tipo] })
      setRolFirmando(null)
    },
  })

  const pdfMutation = useMutation({
    mutationFn: async () => {
      try {
        const res = await documentosApi.descargarPdf(orden.id, tipo)
        const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
        window.open(url, '_blank')
      } catch (err) {
        throw new Error(await blobErrorMessage(err, 'No se pudo generar el PDF'))
      }
    },
  })

  return (
    <div className="p-3 rounded-lg" style={{ background: '#F1F3F5', border: '1px solid rgba(120,125,130,0.12)' }}>
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <span className="text-sm text-white flex items-center gap-2"><FileText size={14} style={{ color: '#5B6167' }} /> {titulo}</span>
        <div className="flex items-center gap-2">
          <button onClick={() => pdfMutation.mutate()} disabled={pdfMutation.isPending} className="btn-ghost text-xs px-2 flex items-center gap-1">
            {pdfMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : <Download size={12} />} Generar PDF
          </button>
          <button onClick={() => setEnviando(true)} className="btn-ghost text-xs px-2 flex items-center gap-1">
            <Send size={12} /> Enviar
          </button>
        </div>
      </div>
      <div className="flex items-center gap-2 flex-wrap mt-2">
        {roles.map(rol => (
          <div key={rol} className="flex items-center gap-1.5">
            <span className={`badge ${firmasPorRol.has(rol) ? 'badge-success' : 'badge-neutral'}`}>
              {ROL_LABEL[rol]}: {firmasPorRol.has(rol) ? 'Firmado' : 'Pendiente'}
            </span>
            <button onClick={() => setRolFirmando(rol)} className="btn-ghost p-1" title={`Firmar como ${ROL_LABEL[rol]}`}>
              <PenTool size={12} />
            </button>
          </div>
        ))}
      </div>
      {pdfMutation.isError && (
        <p className="text-xs mt-1.5" style={{ color: '#EF4444' }}>{pdfMutation.error instanceof Error ? pdfMutation.error.message : 'No se pudo generar el PDF'}</p>
      )}
      {rolFirmando && (
        <Modal title={`Firma — ${ROL_LABEL[rolFirmando]}`} onClose={() => setRolFirmando(null)}>
          <FirmaCanvas onGuardar={(archivo) => firmarMutation.mutate(archivo)} guardando={firmarMutation.isPending} />
          {firmarMutation.isError && (
            <p className="text-xs mt-2" style={{ color: '#EF4444' }}>{apiErrorMessage(firmarMutation.error, 'No se pudo guardar la firma')}</p>
          )}
        </Modal>
      )}
      {enviando && (
        <EnviarDocumentoModal orden={orden} tipo={tipo} onClose={() => setEnviando(false)} />
      )}
    </div>
  )
}

// WHY (Fase 10.5 CTI v2, RN-SAL): solo tiene sentido con la orden
// 'en_reparacion' — antes de eso no hay repuestos aprobados que despachar
// (o la OS todavía no llegó a ese punto), y después el ciclo de entregas
// ya se resuelve dentro de esta misma sección.
function NotaSalidaSection({ orden }: { orden: Orden }) {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: ['nota-salida', orden.id],
    queryFn: () => notasSalidaApi.get(orden.id),
    enabled: orden.estado === 'en_reparacion',
    retry: false,
  })
  const { data: bodegas } = useQuery({
    queryKey: ['bodegas-select'], queryFn: () => bodegasApi.list({ per_page: 100 }),
    enabled: orden.estado === 'en_reparacion',
  })

  const [bodegaPorItem, setBodegaPorItem] = useState<Record<string, string>>({})
  const [cantidadPorItem, setCantidadPorItem] = useState<Record<string, number>>({})

  const generarMutation = useMutation({
    mutationFn: () => notasSalidaApi.generar(orden.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['nota-salida', orden.id] }),
  })
  const entregarMutation = useMutation({
    mutationFn: ({ itemId, bodegaId, cantidad }: { itemId: string; bodegaId: string; cantidad: number }) =>
      notasSalidaApi.entregar(orden.id, itemId, bodegaId, cantidad),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['nota-salida', orden.id] }),
  })

  if (orden.estado !== 'en_reparacion') return null
  if (isLoading) return null

  const nota = data?.data.data

  return (
    <div className="p-4 rounded-lg space-y-3" style={{ background: '#F1F3F5', border: '1px solid rgba(59,130,246,0.35)' }}>
      <h4 className="font-semibold text-white flex items-center gap-2 text-sm"><Boxes size={16} style={{ color: '#3B82F6' }} /> Entrega de repuestos a la orden</h4>

      {!nota && (
        <button onClick={() => generarMutation.mutate()} disabled={generarMutation.isPending} className="btn-primary text-sm w-full flex items-center justify-center gap-2">
          {generarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <ChevronRight size={14} />}
          Generar nota de salida
        </button>
      )}
      {generarMutation.isError && (
        <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(generarMutation.error, 'No se pudo generar la nota de salida')}</p>
      )}

      {nota && (
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs" style={{ color: '#5B6167' }}>
            <span className="mono">{nota.numero_nota}</span>
            <span className={`badge ${nota.estado === 'completa' ? 'badge-success' : 'badge-warning'}`}>{nota.estado}</span>
          </div>
          {nota.items.map(item => {
            const pendiente = item.cantidad_solicitada - item.cantidad_entregada
            return (
              <div key={item.id} className="p-3 rounded-lg text-sm space-y-2" style={{ background: '#E4E7EB' }}>
                <div className="flex justify-between items-center">
                  <span className="text-white">{item.producto_descripcion}</span>
                  <span style={{ color: '#5B6167' }}>{item.cantidad_entregada}/{item.cantidad_solicitada} entregado</span>
                </div>
                {pendiente > 0 && (
                  <div className="flex items-center gap-2">
                    <select
                      value={bodegaPorItem[item.id] ?? ''}
                      onChange={(e) => setBodegaPorItem(prev => ({ ...prev, [item.id]: e.target.value }))}
                      className="input py-1 text-xs flex-1"
                    >
                      <option value="">Bodega...</option>
                      {bodegas?.data.data.map(b => <option key={b.id} value={b.id}>{b.nombre}</option>)}
                    </select>
                    <input
                      type="number" min={1} max={pendiente}
                      value={cantidadPorItem[item.id] ?? pendiente}
                      onChange={(e) => setCantidadPorItem(prev => ({ ...prev, [item.id]: parseInt(e.target.value) || 0 }))}
                      className="input py-1 text-xs w-20"
                    />
                    <button
                      onClick={() => entregarMutation.mutate({
                        itemId: item.id,
                        bodegaId: bodegaPorItem[item.id],
                        cantidad: cantidadPorItem[item.id] ?? pendiente,
                      })}
                      disabled={!bodegaPorItem[item.id] || entregarMutation.isPending}
                      className="btn-primary text-xs py-1 px-3"
                    >
                      Entregar
                    </button>
                  </div>
                )}
              </div>
            )
          })}
          {entregarMutation.isError && (
            <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(entregarMutation.error, 'No se pudo registrar la entrega')}</p>
          )}
        </div>
      )}
    </div>
  )
}

function DocumentosSection({ orden }: { orden: Orden }) {
  return (
    <div>
      <h4 className="font-semibold text-white flex items-center gap-2 text-sm mb-3" style={{ color: '#5B6167' }}>
        <FileText size={16} style={{ color: '#3B82F6' }} /><span className="text-white">Documentos</span>
      </h4>
      <div className="space-y-2">
        {DOCUMENTOS.map(d => <DocumentoRow key={d.tipo} orden={orden} tipo={d.tipo} titulo={d.titulo} roles={d.roles} />)}
      </div>
    </div>
  )
}

function OrdenDetalle({ orden: ordenResumen }: { orden: OrdenListItem }) {
  const qc = useQueryClient()
  const [addServicio, setAddServicio] = useState(false)
  const [addProducto, setAddProducto] = useState(false)
  const [servicioId, setServicioId] = useState('')
  const [productoId, setProductoId] = useState('')
  const [cantidad, setCantidad] = useState(1)
  const [nuevoEstado, setNuevoEstado] = useState('')

  // WHY: el listado de órdenes trae un resumen (OrdenListItem, sin
  //      servicios/productos/totales de detalle) — sin este fetch, la
  //      sección quedaba siempre vacía y los totales daban NaN porque
  //      esos campos no existen en el objeto que llega desde la lista.
  const { data: detalle, isLoading: detalleLoading } = useQuery({
    queryKey: ['orden', ordenResumen.id],
    queryFn: () => ordenesApi.get(ordenResumen.id),
  })
  // WHY: si el detalle todavía no cargó (o falló), las secciones de abajo
  // reciben el resumen de la lista — les faltan campos (servicios,
  // productos, totales de detalle); ya acceden a ellos de forma defensiva
  // (?., valores por defecto). El cast documenta esta deuda existente sin
  // forzar a tipar cada sub-sección con un tipo unión.
  const orden = (detalle?.data.data ?? ordenResumen) as Orden

  const { data: servicios, isError: serviciosError, isLoading: serviciosLoading, refetch: refetchServicios } = useQuery({ queryKey: ['servicios-select'], queryFn: () => serviciosApi.list({ activo: true }) })
  const { data: productos, isError: productosError, isLoading: productosLoading, refetch: refetchProductos } = useQuery({ queryKey: ['productos-select'], queryFn: () => productosApi.list({ per_page: 100, solo_con_stock: true }) })

  const invalidarOrden = () => {
    qc.invalidateQueries({ queryKey: ['ordenes'] })
    qc.invalidateQueries({ queryKey: ['orden', ordenResumen.id] })
  }

  const estadoMutation = useMutation({
    mutationFn: ({ estado }: { estado: string }) => ordenesApi.cambiarEstado(orden.id, estado),
    onSuccess: () => { invalidarOrden(); setNuevoEstado('') },
  })
  const servicioMutation = useMutation({
    mutationFn: () => ordenesApi.agregarServicio(orden.id, servicioId),
    onSuccess: () => { invalidarOrden(); setAddServicio(false); setServicioId('') },
  })
  const productoMutation = useMutation({
    mutationFn: () => ordenesApi.agregarProducto(orden.id, productoId, cantidad),
    onSuccess: () => { invalidarOrden(); setAddProducto(false); setProductoId(''); setCantidad(1) },
  })
  const quitarProductoMutation = useMutation({
    mutationFn: (ordenProductoId: string) => ordenesApi.quitarProducto(orden.id, ordenProductoId),
    onSuccess: invalidarOrden,
  })

  const opcionesEstado = TRANSICIONES_VALIDAS[orden.estado] ?? []

  // WHY (Fase 12, alcance acordado): mismas query keys que
  // ControlCalidadSection/ConstanciaSection más abajo en esta misma
  // página — TanStack Query comparte la caché, así que esto no duplica
  // llamadas de red. Solo se usan para anticipar en el dropdown el gate
  // que ya aplica el backend en cambiar_estado, no para bloquear nada
  // que el backend no bloquee.
  const { data: controlCalidadData } = useQuery({
    queryKey: ['control-calidad', orden.id],
    queryFn: () => controlCalidadApi.get(orden.id),
    retry: false,
  })
  const { data: constanciaData } = useQuery({
    queryKey: ['constancia-reparacion', orden.id],
    queryFn: () => constanciaApi.get(orden.id),
    retry: false,
  })
  const controlCalidad = controlCalidadData?.data.data ?? null
  const constancia = constanciaData?.data.data ?? null

  const avisoCierre =
    nuevoEstado === 'lista_entrega' && (!controlCalidad || controlCalidad.requiere_retrabajo !== false)
      ? 'Falta registrar el Control de Calidad con "No requiere retrabajo" para poder avanzar.'
      : nuevoEstado === 'entregada' && !constancia
        ? 'Falta registrar la Constancia de Reparación para poder avanzar.'
        : null

  if (detalleLoading && !detalle) {
    return (
      <div className="text-center py-6" style={{ color: '#5B6167' }}>
        <Loader2 className="animate-spin inline mr-2" size={16} /> Cargando orden...
      </div>
    )
  }

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2 flex-wrap">
        <span className={`badge ${estadoBadge(orden.estado)}`}>{orden.estado.replace(/_/g, ' ')}</span>
        {opcionesEstado.length > 0 && (
          <>
            <select
              value={nuevoEstado}
              onChange={(e) => setNuevoEstado(e.target.value)}
              className="input py-1.5 text-xs w-auto min-w-[9rem]"
              style={{ minHeight: '2.25rem' }}
            >
              <option value="">Cambiar estado a...</option>
              {opcionesEstado.map(e => (
                <option key={e} value={e}>{e.replace(/_/g, ' ')}</option>
              ))}
            </select>
            <button
              onClick={() => estadoMutation.mutate({ estado: nuevoEstado })}
              disabled={!nuevoEstado || !!avisoCierre || estadoMutation.isPending}
              className="btn-primary text-xs py-1.5 px-3 flex items-center gap-1"
              style={{ minHeight: '2.25rem' }}
            >
              {estadoMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <ChevronRight size={14} />} Aplicar
            </button>
          </>
        )}
      </div>
      {avisoCierre && (
        <p className="text-xs flex items-center gap-1.5" style={{ color: '#F59E0B' }}>
          <AlertTriangle size={12} className="shrink-0" /> {avisoCierre}
        </p>
      )}
      {estadoMutation.isError && (
        <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(estadoMutation.error, 'No se pudo cambiar el estado')}</p>
      )}

      <InventarioSection orden={orden} />

      <PruebaRutaSection orden={orden} />

      <ControlDiagnosticoSection orden={orden} />

      <ControlCalidadSection orden={orden} />

      <ConstanciaSection orden={orden} />

      {orden.estado === 'abierta' && <InspeccionForm orden={orden} />}

      <AgregarPaqueteSection orden={orden} />

      <PaquetesAplicadosSection orden={orden} />

      <div>
        <div className="flex items-center justify-between mb-3">
          <h4 className="font-semibold text-white flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}><Wrench size={16} style={{ color: '#3B82F6' }} /><span className="text-white">Servicios</span></h4>
          {ESTADOS_EDITABLES.has(orden.estado) && (
            <button onClick={() => setAddServicio(true)} className="btn-ghost text-xs py-1 px-2 flex items-center gap-1"><Plus size={12} /> Agregar</button>
          )}
        </div>
        {orden.servicios && orden.servicios.length > 0 ? (
          <div className="space-y-1.5">
            {orden.servicios.map(s => (
              <div key={s.id} className="flex justify-between items-center py-2 px-3 rounded-lg text-sm" style={{ background: '#F1F3F5', border: '1px solid rgba(120,125,130,0.12)' }}>
                <span style={{ color: '#5B6167' }}>{s.nombre}</span>
                <span className="font-medium text-white">${parseFloat(s.precio_unitario).toLocaleString()}</span>
              </div>
            ))}
          </div>
        ) : <p className="text-sm" style={{ color: '#6B7280' }}>Sin servicios agregados</p>}
        {addServicio && (
          <div className="mt-3">
            <div className="flex gap-2">
              <select value={servicioId} onChange={(e) => setServicioId(e.target.value)} disabled={serviciosLoading || serviciosError} className="input flex-1">
                <option value="">{serviciosLoading ? 'Cargando servicios...' : 'Seleccionar servicio...'}</option>
                {servicios?.data.data.map(s => <option key={s.id} value={s.id}>{s.nombre} — ${parseFloat(s.precio_mano_obra).toLocaleString()}</option>)}
              </select>
              <button onClick={() => servicioMutation.mutate()} disabled={!servicioId || servicioMutation.isPending} className="btn-primary text-sm px-3">
                {servicioMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : 'OK'}
              </button>
              <button onClick={() => setAddServicio(false)} className="btn-ghost text-sm px-2"><X size={14} /></button>
            </div>
            {serviciosError && (
              <p className="mt-1.5 text-xs flex items-center gap-1.5" style={{ color: '#EF4444' }}>
                <AlertTriangle size={12} className="shrink-0" /> No se pudieron cargar los servicios — revisa tu conexión con el servidor.
                <button onClick={() => refetchServicios()} className="underline">Reintentar</button>
              </p>
            )}
          </div>
        )}
      </div>

      <div>
        <div className="flex items-center justify-between mb-3">
          <h4 className="font-semibold flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}><Package size={16} style={{ color: '#3B82F6' }} /><span className="text-white">Repuestos</span></h4>
          {ESTADOS_EDITABLES.has(orden.estado) && (
            <button onClick={() => setAddProducto(true)} className="btn-ghost text-xs py-1 px-2 flex items-center gap-1"><Plus size={12} /> Agregar</button>
          )}
        </div>
        {orden.productos && orden.productos.length > 0 ? (
          <div className="space-y-1.5">
            {orden.productos.map(p => (
              <div key={p.id} className="flex justify-between items-center py-2 px-3 rounded-lg text-sm gap-2" style={{ background: '#F1F3F5', border: '1px solid rgba(120,125,130,0.12)' }}>
                <span style={{ color: '#5B6167' }} className="truncate">{p.descripcion} x{p.cantidad}</span>
                <div className="flex items-center gap-2 shrink-0">
                  <span className="font-medium text-white">${(parseFloat(p.precio_unitario) * parseFloat(p.cantidad)).toLocaleString()}</span>
                  {ESTADOS_EDITABLES.has(orden.estado) && (
                    <button
                      onClick={() => quitarProductoMutation.mutate(p.id)}
                      disabled={quitarProductoMutation.isPending && quitarProductoMutation.variables === p.id}
                      className="btn-ghost p-1"
                      style={{ color: '#EF4444' }}
                      title="Quitar repuesto"
                    >
                      {quitarProductoMutation.isPending && quitarProductoMutation.variables === p.id
                        ? <Loader2 size={13} className="animate-spin" />
                        : <Trash2 size={13} />}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : <p className="text-sm" style={{ color: '#6B7280' }}>Sin repuestos agregados</p>}
        {quitarProductoMutation.isError && (
          <p className="mt-1.5 text-xs flex items-center gap-1.5" style={{ color: '#EF4444' }}>
            <AlertTriangle size={12} className="shrink-0" />
            {apiErrorMessage(quitarProductoMutation.error, 'No se pudo quitar el repuesto')}
          </p>
        )}
        {addProducto && (
          <div className="mt-3 space-y-2">
            <div className="flex gap-2">
              <select value={productoId} onChange={(e) => setProductoId(e.target.value)} disabled={productosLoading || productosError} className="input flex-1">
                <option value="">{productosLoading ? 'Cargando repuestos...' : 'Seleccionar repuesto...'}</option>
                {productos?.data.data.map(p => <option key={p.id} value={p.id}>{p.descripcion} — Disponible: {p.stock_disponible}</option>)}
              </select>
              <input type="number" min={1} value={cantidad} onChange={(e) => setCantidad(parseInt(e.target.value) || 1)} className="input w-20" placeholder="Cant." />
              <button onClick={() => productoMutation.mutate()} disabled={!productoId || productoMutation.isPending} className="btn-primary text-sm px-3">
                {productoMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : 'OK'}
              </button>
              <button onClick={() => setAddProducto(false)} className="btn-ghost text-sm px-2"><X size={14} /></button>
            </div>
            {productosError && (
              <p className="text-xs flex items-center gap-1.5" style={{ color: '#EF4444' }}>
                <AlertTriangle size={12} className="shrink-0" /> No se pudieron cargar los repuestos — revisa tu conexión con el servidor.
                <button onClick={() => refetchProductos()} className="underline">Reintentar</button>
              </p>
            )}
          </div>
        )}
      </div>

      <CotizacionSection orden={orden} />

      <NotaSalidaSection orden={orden} />

      <PruebaRutaFinalSection orden={orden} />

      <DocumentosSection orden={orden} />

      <div className="pt-4 space-y-1.5 text-sm" style={{ borderTop: '1px solid rgba(120,125,130,0.15)' }}>
        <div className="flex justify-between" style={{ color: '#5B6167' }}><span>Mano de obra</span><span>${parseFloat(orden.total_mano_obra).toLocaleString()}</span></div>
        <div className="flex justify-between" style={{ color: '#5B6167' }}><span>Repuestos</span><span>${parseFloat(orden.total_repuestos).toLocaleString()}</span></div>
        <div className="flex justify-between font-bold text-white text-base pt-2" style={{ borderTop: '1px solid rgba(120,125,130,0.3)' }}><span>Total</span><span>${parseFloat(orden.total_general).toLocaleString()}</span></div>
      </div>
    </div>
  )
}

export default function Ordenes() {
  const qc = useQueryClient()
  const [showModal, setShowModal] = useState(false)
  const [selectedOrden, setSelectedOrden] = useState<OrdenListItem | null>(null)
  const [filtroEstado, setFiltroEstado] = useState('')
  const [busqueda, setBusqueda] = useState('')
  const [busquedaDebounced, setBusquedaDebounced] = useState('')

  // WHY: buscador rápido de órdenes/clientes por número de orden, placa o
  // nombre del cliente (pedido explícito del usuario) — debounced para no
  // golpear el endpoint en cada tecla, mismo patrón que PropietarioBuscador
  // en Vehiculos.tsx.
  useEffect(() => {
    const t = setTimeout(() => setBusquedaDebounced(busqueda.trim()), 300)
    return () => clearTimeout(t)
  }, [busqueda])

  const { data, isLoading } = useQuery({
    queryKey: ['ordenes', filtroEstado, busquedaDebounced],
    queryFn: () => ordenesApi.list({ estado: filtroEstado || undefined, q: busquedaDebounced || undefined }),
  })

  const createMutation = useMutation({
    mutationFn: (d: OrdenCreate) => ordenesApi.create(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['ordenes'] }); setShowModal(false) },
  })

  const ordenes = data?.data.data ?? []

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
            <ClipboardList size={16} />
            <span>Gestión de órdenes</span>
          </div>
          <h1 className="page-title">Órdenes de servicio</h1>
          <p className="page-subtitle mt-0.5">{data?.data.meta.total ?? 0} órdenes</p>
        </div>
        <button onClick={() => setShowModal(true)} className="btn-primary flex items-center gap-2">
          <Plus size={18} /> Nueva orden
        </button>
      </div>

      <div className="relative max-w-md w-full">
        <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2" style={{ color: '#5B6167' }} />
        <input
          value={busqueda}
          onChange={(e) => setBusqueda(e.target.value)}
          placeholder="Buscar por número de orden, placa o cliente..."
          className="input pl-10 w-full"
        />
      </div>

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
          <div className="text-center py-12" style={{ color: '#5B6167' }}>
            <Loader2 className="animate-spin inline mr-2" size={18} />Cargando...
          </div>
        )}
        {!isLoading && ordenes.length === 0 && (
          <div className="empty-state py-12">
            <ClipboardList className="empty-state-icon" size={40} />
            <p className="empty-state-text">No hay órdenes</p>
          </div>
        )}
        {ordenes.map((orden) => (
          <div key={orden.id} className="card overflow-hidden">
            <button
              className="w-full px-5 py-4 text-left transition-colors flex items-center gap-4"
              style={{ background: 'transparent' }}
              onMouseEnter={e => (e.currentTarget.style.background = 'rgba(255,255,255,0.03)')}
              onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
              onClick={() => setSelectedOrden(selectedOrden?.id === orden.id ? null : orden)}
            >
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-3">
                  <span className="mono text-sm font-bold" style={{ color: '#3B82F6' }}>{orden.numero_orden}</span>
                  <span className={`badge ${estadoBadge(orden.estado)}`}>{orden.estado.replace(/_/g, ' ')}</span>
                </div>
                <p className="text-sm mt-0.5 truncate" style={{ color: '#5B6167' }}>
                  {orden.cliente_nombre} <span className="mono">· {orden.vehiculo_placa}</span>
                </p>
              </div>
              <div className="text-right shrink-0">
                <p className="font-bold text-white">${parseFloat(orden.total_general).toLocaleString()}</p>
                <p className="text-xs" style={{ color: '#6B7280' }}>{new Date(orden.created_at).toLocaleDateString('es-CO')}</p>
              </div>
            </button>
            {selectedOrden?.id === orden.id && (
              <div className="px-5 py-4" style={{ borderTop: '1px solid rgba(120,125,130,0.12)', background: 'rgba(255,255,255,0.02)' }}>
                <OrdenDetalle orden={orden} />
              </div>
            )}
          </div>
        ))}
      </div>

      {showModal && (
        <Modal title="Nueva orden de servicio" onClose={() => setShowModal(false)}>
          <NuevaOrdenForm onSubmit={(d) => createMutation.mutate(d)} loading={createMutation.isPending} error={createMutation.isError ? apiErrorMessage(createMutation.error, 'No se pudo crear la orden') : null} />
        </Modal>
      )}
    </div>
  )
}
