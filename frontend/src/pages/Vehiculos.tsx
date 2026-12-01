import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  vehiculosApi, clientesApi, catalogosApi, vehiculoCatalogosApi, vehiculoFotosApi, vehiculoOcrApi, ordenesApi, apiErrorMessage,
  type VehiculoCreate, type VehiculoListItem, type Vehiculo, type VehiculoWithCliente, type OrdenListItem,
  type CatalogoInventarioItem, type ClienteListItem,
} from '../lib/api'
import { Search, Plus, Loader2, X, AlertTriangle, Car, Gauge, Camera, ScanLine, CheckCircle2, ChevronRight, Pencil, ClipboardList, Armchair, Cog, ShieldAlert } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { ConfirmDescartar } from '../components/ConfirmDescartar'
import { PhotoSlotGrid, type PhotoSlotDef } from '../components/PhotoSlotGrid'
import { aMayusculas } from '../lib/texto'
import { useFormDirty } from '../hooks/useFormDirty'
import { useAuth } from '../contexts/AuthContext'

// WHY (QA Yasmin #23): estructura de placa colombiana — 3 letras + 3 números.
const PLACA_REGEX = /^[A-Z]{3}[0-9]{3}$/
const AÑO_ACTUAL = new Date().getFullYear()

// WHY: grilla de slots estilo MercadoLibre (pedido explícito del usuario) —
// mismas 6 categorías que CATEGORIAS_FOTO_VEHICULO en src/models/vehiculos.py.
const SLOTS_FOTO_VEHICULO: PhotoSlotDef[] = [
  { categoria: 'frontal', label: 'Frontal', icon: Car },
  { categoria: 'trasera', label: 'Trasera', icon: Car },
  { categoria: 'izquierdo', label: 'Izquierdo', icon: Car },
  { categoria: 'derecho', label: 'Derecho', icon: Car },
  { categoria: 'interior', label: 'Interior', icon: Armchair },
  { categoria: 'motor', label: 'Motor', icon: Cog },
]

// WHY: match de texto libre (OCR) contra el nombre de un catálogo — sin
// distinguir mayúsculas ni tildes, para que "sedan" calce con "Sedán".
const normalizar = (s: string) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
const matchCatalogo = (texto: string | null | undefined, lista?: CatalogoInventarioItem[]): string | undefined => {
  if (!texto || !lista) return undefined
  const norm = normalizar(texto)
  return lista.find(item => normalizar(item.nombre) === norm)?.id
}
const nombrePorId = (id: string | null | undefined, lista?: CatalogoInventarioItem[]): string =>
  lista?.find(item => item.id === id)?.nombre ?? '—'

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

// WHY (QA Yasmin #38): campo de texto libre para el nombre/razón social del
// propietario (tomado de la tarjeta de propiedad), con búsqueda opcional
// contra Cliente — si el asesor selecciona un resultado, el propietario
// queda enlazado a ese Cliente; si solo escribe un nombre, se guarda igual
// sin obligar a crear un Cliente. Combobox con búsqueda debounced
// (RN-CLI-007/008 vía clientesApi.buscar) en vez de cargar los primeros 100
// clientes en un <select>.
// WHY (QA Yasmin #22): la consulta por identificación no funcionaba porque
// solo se buscaba por razón social — ahora, si lo digitado es solo dígitos,
// se busca por identificación en vez de por nombre.
function PropietarioBuscador({ nombreSeleccionado, onSeleccionar }: {
  nombreSeleccionado: string
  onSeleccionar: (id: string, nombre: string) => void
}) {
  const [texto, setTexto] = useState(nombreSeleccionado)
  const [debounced, setDebounced] = useState('')
  const [abierto, setAbierto] = useState(false)

  useEffect(() => setTexto(nombreSeleccionado), [nombreSeleccionado])
  useEffect(() => {
    const t = setTimeout(() => setDebounced(texto.trim()), 300)
    return () => clearTimeout(t)
  }, [texto])

  const esIdentificacion = /^\d+$/.test(debounced)
  const { data, isFetching } = useQuery({
    queryKey: ['clientes-buscar', debounced],
    queryFn: () => esIdentificacion
      ? clientesApi.buscar({ identificacion: debounced })
      : clientesApi.buscar({ razon_social: debounced }),
    enabled: debounced.length >= 2,
  })
  const resultados: ClienteListItem[] = data?.data.data ?? []

  return (
    <div className="relative">
      <div className="relative">
        <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: '#6B7280' }} />
        <input
          value={texto}
          onChange={(e) => { const v = e.target.value; setTexto(v); onSeleccionar('', v); setAbierto(true) }}
          onFocus={() => setAbierto(true)}
          onBlur={() => setTimeout(() => setAbierto(false), 150)}
          placeholder="Nombre del propietario, o buscar cliente por nombre/identificación..."
          autoComplete="off"
          className="input pl-9"
        />
      </div>
      {abierto && debounced.length >= 2 && (
        <div
          className="absolute z-10 w-full mt-1 rounded-lg overflow-hidden max-h-56 overflow-y-auto"
          style={{ background: '#F1F3F5', border: '1px solid rgba(120,125,130,0.18)' }}
        >
          {isFetching && (
            <div className="px-3 py-2 text-xs flex items-center gap-1.5" style={{ color: '#6B7280' }}>
              <Loader2 size={12} className="animate-spin" /> Buscando...
            </div>
          )}
          {!isFetching && resultados.length === 0 && (
            <div className="px-3 py-2 text-xs" style={{ color: '#6B7280' }}>Sin resultados</div>
          )}
          {resultados.map(c => (
            <button
              key={c.id}
              type="button"
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => { onSeleccionar(c.id, c.razon_social); setTexto(c.razon_social); setAbierto(false) }}
              className="w-full text-left px-3 py-2 text-sm hover:bg-black/5 transition-colors"
              style={{ color: '#1A1D1F' }}
            >
              {c.razon_social}
              {c.numero_identificacion && <span style={{ color: '#6B7280' }}> · {c.numero_identificacion}</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

function VehiculoForm({
  onSubmit, loading, onRequestCancel, onDirtyChange, error,
}: {
  onSubmit: (d: VehiculoCreate) => void
  loading: boolean
  onRequestCancel: () => void
  onDirtyChange: (dirty: boolean) => void
  error?: string
}) {
  const qc = useQueryClient()
  const { data: marcas } = useQuery({ queryKey: ['marcas'], queryFn: () => catalogosApi.marcas() })
  const { data: colores } = useQuery({ queryKey: ['colores'], queryFn: () => catalogosApi.colores() })
  const { data: clasesVehiculo } = useQuery({ queryKey: ['clases-vehiculo'], queryFn: () => vehiculoCatalogosApi.clasesVehiculo.list() })
  const { data: tiposCarroceria } = useQuery({ queryKey: ['tipos-carroceria'], queryFn: () => vehiculoCatalogosApi.tiposCarroceria.list() })
  const { data: combustibles } = useQuery({ queryKey: ['combustibles'], queryFn: () => vehiculoCatalogosApi.combustibles.list() })

  const [propietarioNombre, setPropietarioNombre] = useState('')
  const [propietarioClienteId, setPropietarioClienteId] = useState('')
  const [propietarioError, setPropietarioError] = useState('')
  const [marcaNombre, setMarcaNombre] = useState('')
  const [marcaId, setMarcaId] = useState('')
  const [lineaNombre, setLineaNombre] = useState('')
  const [lineaId, setLineaId] = useState('')
  const [colorNombre, setColorNombre] = useState('')
  const [colorId, setColorId] = useState('')

  // WHY (QA Yasmin #33): año arranca vacío (sin default) para obligar
  // selección explícita — antes precargaba el año en curso.
  const [form, setForm] = useState({
    patente: '', vin: '', motor: '', año: undefined as number | undefined,
    clase_vehiculo_id: '', tipo_carroceria_id: '', combustible_id: '',
  })

  // WHY: snapshot para el botón "Guardar sin cambios" (useFormDirty) — se
  // actualiza junto con el default de combustible más abajo para que ese
  // autocompletado no cuente como "cambio del usuario".
  const [snapshotInicial, setSnapshotInicial] = useState({
    propietarioNombre: '', marcaNombre: '', lineaNombre: '', colorNombre: '', ...form,
  })
  const isDirty = useFormDirty(snapshotInicial, { propietarioNombre, marcaNombre, lineaNombre, colorNombre, ...form })
  useEffect(() => { onDirtyChange(isDirty) }, [isDirty])

  // WHY: preselecciona Gasolina apenas cargan los catálogos — mismo default
  // que antes tenía el form hardcodeado, ahora resuelto contra el catálogo
  // real en vez de un string fijo.
  useEffect(() => {
    if (combustibles?.data.data.length && !form.combustible_id) {
      const gasolina = combustibles.data.data.find(c => normalizar(c.nombre) === 'gasolina')
      if (gasolina) {
        setForm(f => ({ ...f, combustible_id: gasolina.id }))
        setSnapshotInicial(s => ({ ...s, combustible_id: gasolina.id }))
      }
    }
  }, [combustibles])

  const [extrayendo, setExtrayendo] = useState(false)
  const [ocrError, setOcrError] = useState('')
  const [camposNoDetectados, setCamposNoDetectados] = useState<string[]>([])

  // WHY: extrae datos de la foto de la tarjeta de propiedad (Claude Vision)
  // y precarga el formulario — el asesor SIEMPRE revisa antes de guardar,
  // esto nunca envía el formulario automáticamente.
  const handleExtraerFoto = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const archivo = e.target.files?.[0]
    e.target.value = ''
    if (!archivo) return

    setExtrayendo(true)
    setOcrError('')
    setCamposNoDetectados([])
    try {
      const res = await vehiculoOcrApi.extraerTarjetaPropiedad(archivo)
      const d = res.data.data!
      setForm(f => ({
        ...f,
        patente: d.placa ?? f.patente,
        vin: d.vin ?? f.vin,
        motor: d.motor ?? f.motor,
        año: d.anio ?? f.año,
        clase_vehiculo_id: matchCatalogo(d.clase_vehiculo, clasesVehiculo?.data.data) ?? f.clase_vehiculo_id,
        tipo_carroceria_id: matchCatalogo(d.tipo_carroceria, tiposCarroceria?.data.data) ?? f.tipo_carroceria_id,
        combustible_id: matchCatalogo(d.combustible, combustibles?.data.data) ?? f.combustible_id,
      }))
      if (d.marca) handleMarcaChange(d.marca)
      if (d.linea) setLineaNombre(d.linea)
      if (d.color) setColorNombre(d.color)
      setCamposNoDetectados(d.campos_no_detectados ?? [])
    } catch (err) {
      setOcrError(apiErrorMessage(err, 'No se pudo extraer datos de la foto'))
    } finally {
      setExtrayendo(false)
    }
  }

  // RN-VEH-005/VEH009: líneas filtradas por la marca ya resuelta
  const { data: lineasDeMarca } = useQuery({
    queryKey: ['lineas', marcaId],
    queryFn: () => catalogosApi.lineas(marcaId),
    enabled: !!marcaId,
  })

  // WHY: mayúsculas obligatorias en texto libre — no aplica a los selects
  // (clase/carrocería/combustible, que son IDs) ni al año.
  const CAMPOS_MAYUSCULAS = new Set(['patente', 'vin', 'motor'])
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm(f => ({ ...f, [k]: CAMPOS_MAYUSCULAS.has(k) ? aMayusculas(e.target.value) : e.target.value }))

  // WHY (QA Yasmin #23): filtra a solo letras/dígitos mientras se digita —
  // mismo patrón preventivo que TelefonoConIndicativo (Cliente).
  const setPlaca = (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm(f => ({ ...f, patente: e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 6) }))
  const placaInvalida = form.patente.length > 0 && !PLACA_REGEX.test(form.patente)

  // RN-VEH-021: cambiar la marca limpia la línea ya elegida
  const handleMarcaChange = (nombre: string) => {
    setMarcaNombre(aMayusculas(nombre))
    setMarcaId('')
    setLineaNombre('')
    setLineaId('')
  }

  // RN-VEH-006/007: crear "al vuelo" o reutilizar si ya existe (case-insensitive)
  // WHY (QA Yasmin #35): invalidar los catálogos tras crear "al vuelo" — sin
  // esto, el staleTime de 30s dejaba una marca recién creada invisible en
  // cualquier otro formulario/pestaña abierto en ese momento.
  const resolveMarca = async () => {
    if (!marcaNombre.trim() || marcaId) return
    const res = await catalogosApi.crearOReusarMarca(marcaNombre.trim())
    setMarcaId(res.data.data.id)
    setMarcaNombre(res.data.data.nombre)
    qc.invalidateQueries({ queryKey: ['marcas'] })
  }
  const resolveLinea = async () => {
    if (!lineaNombre.trim() || lineaId || !marcaId) return
    const res = await catalogosApi.crearOReusarLinea(marcaId, lineaNombre.trim())
    setLineaId(res.data.data.id)
    setLineaNombre(res.data.data.nombre)
    qc.invalidateQueries({ queryKey: ['lineas', marcaId] })
  }
  const resolveColor = async () => {
    if (!colorNombre.trim() || colorId) return
    const res = await catalogosApi.crearOReusarColor(colorNombre.trim())
    setColorId(res.data.data.id)
    setColorNombre(res.data.data.nombre)
    qc.invalidateQueries({ queryKey: ['colores'] })
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!propietarioNombre.trim()) {
      setPropietarioError('Escribe el nombre del propietario (tarjeta de propiedad)')
      return
    }
    setPropietarioError('')
    // WHY: resolver cualquier combo pendiente (el usuario pudo no disparar blur)
    await resolveMarca()
    await resolveLinea()
    await resolveColor()

    const marca = marcaId || (await catalogosApi.crearOReusarMarca(marcaNombre.trim())).data.data.id
    const linea = lineaId || (await catalogosApi.crearOReusarLinea(marca, lineaNombre.trim())).data.data.id
    const color = colorId || (await catalogosApi.crearOReusarColor(colorNombre.trim())).data.data.id

    onSubmit({
      propietario_nombre: propietarioNombre,
      propietario_cliente_id: propietarioClienteId || undefined,
      marca_id: marca,
      linea_id: linea,
      color_id: color,
      ...form,
      año: form.año!,
    })
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {/* OCR: extraer datos desde la foto de la tarjeta de propiedad */}
      <div className="p-3 rounded-lg" style={{ background: '#F1F3F5', border: '1px dashed rgba(59,130,246,0.4)' }}>
        <div className="flex items-center justify-between gap-2">
          <span className="flex items-center gap-2 text-sm font-medium text-white">
            <ScanLine size={16} style={{ color: '#60A5FA' }} />
            Extraer datos de foto de tarjeta de propiedad
          </span>
          {extrayendo && <Loader2 size={16} className="animate-spin shrink-0" style={{ color: '#60A5FA' }} />}
        </div>
        {!extrayendo && (
          <div className="flex gap-2 mt-2">
            {/* WHY: dos inputs separados — `capture="environment"` fuerza la
                cámara trasera en navegadores móviles (Android Chrome/iOS
                Safari) en vez de abrir el selector de archivos/galería. En
                desktop el atributo se ignora sin efecto, así que "Tomar
                foto" ahí simplemente se comporta igual que "Subir foto". */}
            <label className="btn-ghost text-xs py-1.5 px-2.5 flex items-center gap-1.5 cursor-pointer">
              <Camera size={14} /> Tomar foto
              <input
                type="file" accept="image/jpeg,image/png,image/webp" capture="environment"
                onChange={handleExtraerFoto} disabled={extrayendo} className="hidden"
              />
            </label>
            <label className="btn-ghost text-xs py-1.5 px-2.5 flex items-center gap-1.5 cursor-pointer">
              <ScanLine size={14} /> Subir foto
              <input
                type="file" accept="image/jpeg,image/png,image/webp"
                onChange={handleExtraerFoto} disabled={extrayendo} className="hidden"
              />
            </label>
          </div>
        )}
        <p className="text-xs mt-1" style={{ color: '#6B7280' }}>
          La IA precarga los campos de abajo — revísalos antes de guardar.
        </p>
        {ocrError && <p className="text-xs mt-1" style={{ color: '#EF4444' }}>{ocrError}</p>}
        {camposNoDetectados.length > 0 && (
          <p className="text-xs mt-1" style={{ color: '#F59E0B' }}>
            No se pudieron leer: {camposNoDetectados.join(', ')} — complétalos manualmente.
          </p>
        )}
      </div>

      <div>
        <label className="form-label">Propietario *</label>
        <PropietarioBuscador
          nombreSeleccionado={propietarioNombre}
          onSeleccionar={(id, nombre) => { setPropietarioClienteId(id); setPropietarioNombre(nombre); if (nombre.trim()) setPropietarioError('') }}
        />
        <p className="text-xs mt-1" style={{ color: '#6B7280' }}>
          {propietarioClienteId
            ? 'Enlazado a un cliente registrado.'
            : 'No necesariamente es un Cliente registrado — puedes escribir el nombre tal como aparece en la tarjeta de propiedad.'}
        </p>
        {propietarioError && <p className="text-xs mt-1" style={{ color: '#EF4444' }}>{propietarioError}</p>}
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Placa *</label>
          <input
            value={form.patente} onChange={setPlaca} required maxLength={6}
            placeholder="Ej. ABC123" className="input"
          />
          {placaInvalida && (
            <p className="text-xs mt-1" style={{ color: '#EF4444' }}>
              La placa debe tener el formato AAA123 (3 letras + 3 números).
            </p>
          )}
        </div>
        <div>
          <label className="form-label">Año *</label>
          <input
            type="number" value={form.año ?? ''}
            onChange={(e) => setForm(f => ({ ...f, año: e.target.value ? parseInt(e.target.value, 10) : undefined }))}
            required min={1900} max={AÑO_ACTUAL} placeholder={String(AÑO_ACTUAL)} className="input"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Marca *</label>
          <input
            list="marcas-list" value={marcaNombre} onChange={(e) => handleMarcaChange(e.target.value)}
            onBlur={resolveMarca} required placeholder="Ej. Toyota" className="input"
          />
          <datalist id="marcas-list">
            {marcas?.data.data.map(m => <option key={m.id} value={m.nombre} />)}
          </datalist>
        </div>
        <div>
          <label className="form-label">Línea *</label>
          <input
            list="lineas-list" value={lineaNombre} onChange={(e) => setLineaNombre(aMayusculas(e.target.value))}
            onBlur={resolveLinea} required disabled={!marcaId} placeholder="Ej. Corolla" className="input"
          />
          <datalist id="lineas-list">
            {lineasDeMarca?.data.data.map(l => <option key={l.id} value={l.nombre} />)}
          </datalist>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">VIN *</label>
          <input
            value={form.vin} onChange={set('vin')} required minLength={17} maxLength={17}
            title="El VIN debe tener exactamente 17 caracteres" placeholder="17 caracteres" className="input"
          />
        </div>
        <div>
          <label className="form-label">Número de motor *</label>
          <input value={form.motor} onChange={set('motor')} required className="input" />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Clase de vehículo *</label>
          <select value={form.clase_vehiculo_id} onChange={set('clase_vehiculo_id')} required className="input">
            <option value="">Seleccionar...</option>
            {clasesVehiculo?.data.data.map(c => <option key={c.id} value={c.id}>{c.nombre}</option>)}
          </select>
        </div>
        <div>
          <label className="form-label">Tipo de carrocería *</label>
          <select value={form.tipo_carroceria_id} onChange={set('tipo_carroceria_id')} required className="input">
            <option value="">Seleccionar...</option>
            {tiposCarroceria?.data.data.map(t => <option key={t.id} value={t.id}>{t.nombre}</option>)}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Color *</label>
          <input
            list="colores-list" value={colorNombre} onChange={(e) => setColorNombre(aMayusculas(e.target.value))}
            onBlur={resolveColor} required placeholder="Ej. Blanco" className="input"
          />
          <datalist id="colores-list">
            {colores?.data.data.map(c => <option key={c.id} value={c.nombre} />)}
          </datalist>
        </div>
        <div>
          <label className="form-label">Combustible *</label>
          <select value={form.combustible_id} onChange={set('combustible_id')} required className="input">
            <option value="">Seleccionar...</option>
            {combustibles?.data.data.map(c => <option key={c.id} value={c.id}>{c.nombre}</option>)}
          </select>
        </div>
      </div>

      {error && <p className="text-xs" style={{ color: '#EF4444' }}>{error}</p>}

      <div className="flex gap-2">
        <button type="button" onClick={onRequestCancel} className="btn-ghost flex-1 py-3">Cancelar</button>
        <button type="submit" disabled={loading || !isDirty} className="flex-1 btn-primary flex items-center justify-center gap-2 py-3">
          {loading ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Registrar vehículo'}
        </button>
      </div>
    </form>
  )
}

// WHY: grilla de slots categorizados estilo MercadoLibre — pedido explícito
// del usuario. Se usa tanto como paso posterior a la creación (wizard, con
// onFinish) como galería persistente dentro de la "hoja de vida" del
// vehículo (sin onFinish, visible/editable en cualquier momento).
function VehiculoFotosStep({ vehiculoId, onFinish }: { vehiculoId: string; onFinish?: () => void }) {
  const qc = useQueryClient()
  const [error, setError] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['vehiculo-fotos', vehiculoId],
    queryFn: () => vehiculoFotosApi.list(vehiculoId),
  })
  const fotos = data?.data.data ?? []

  const uploadMutation = useMutation({
    mutationFn: ({ categoria, archivo }: { categoria: string; archivo: File }) =>
      vehiculoFotosApi.upload(vehiculoId, categoria, archivo),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['vehiculo-fotos', vehiculoId] }); setError('') },
    onError: (err: unknown) => {
      setError(apiErrorMessage(err, 'No se pudo subir la foto'))
    },
  })
  const deleteMutation = useMutation({
    mutationFn: (fotoId: string) => vehiculoFotosApi.delete(fotoId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['vehiculo-fotos', vehiculoId] }),
  })

  return (
    <div className="space-y-4">
      <p className="text-sm" style={{ color: '#5B6167' }}>
        Registro fotográfico del vehículo ({fotos.length}/{SLOTS_FOTO_VEHICULO.length}).
      </p>

      {error && <p className="text-xs" style={{ color: '#EF4444' }}>{error}</p>}

      {isLoading
        ? <Loader2 className="animate-spin" size={18} style={{ color: '#5B6167' }} />
        : (
          <PhotoSlotGrid
            slots={SLOTS_FOTO_VEHICULO}
            fotos={fotos}
            uploadingCategoria={uploadMutation.isPending ? uploadMutation.variables?.categoria ?? null : null}
            onUpload={(categoria, archivo) => uploadMutation.mutate({ categoria, archivo })}
            onDelete={(fotoId) => deleteMutation.mutate(fotoId)}
          />
        )}

      {onFinish && (
        <button onClick={onFinish} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
          <CheckCircle2 size={16} /> Finalizar
        </button>
      )}
    </div>
  )
}

function estadoOrdenBadge(estado: string) {
  if (estado === 'cerrada') return 'badge-success'
  if (estado === 'cancelada') return 'badge-neutral'
  return 'badge-warning'
}

// WHY: "hoja de vida" del vehículo — pedido explícito del usuario para poder
// consultar el registro fotográfico y el historial completo de un vehículo
// ya registrado (antes solo existía el modal de creación en 2 pasos).
function VehiculoHistorialOrdenes({ vehiculoId }: { vehiculoId: string }) {
  const { data, isLoading } = useQuery({
    queryKey: ['ordenes-vehiculo', vehiculoId],
    queryFn: () => ordenesApi.list({ vehiculo_id: vehiculoId }),
  })
  const ordenes: OrdenListItem[] = data?.data.data ?? []

  if (isLoading) return <Loader2 className="animate-spin" size={18} style={{ color: '#5B6167' }} />
  if (ordenes.length === 0) {
    return <p className="text-sm" style={{ color: '#6B7280' }}>Este vehículo no tiene órdenes de servicio registradas.</p>
  }
  return (
    <div className="space-y-2">
      {ordenes.map(o => (
        <div key={o.id} className="flex items-center justify-between px-3 py-2.5 rounded-lg" style={{ background: '#F1F3F5' }}>
          <div>
            <p className="mono text-sm font-medium text-white">{o.numero_orden}</p>
            <p className="text-xs mt-0.5" style={{ color: '#6B7280' }}>{new Date(o.created_at).toLocaleDateString('es-CO')}</p>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-sm text-white">${Number(o.total_general).toLocaleString('es-CO')}</span>
            <span className={`badge ${estadoOrdenBadge(o.estado)}`}>{o.estado.replace('_', ' ')}</span>
          </div>
        </div>
      ))}
    </div>
  )
}

// WHY: edición de datos básicos de un vehículo ya registrado (Editable
// basics, pedido explícito del usuario). Reutiliza el mismo patrón de
// "crear o reutilizar" marca/línea/color que VehiculoForm, pero precargado
// con los datos existentes del vehículo.
function VehiculoEditForm({ vehiculo, onSaved, onCancel }: { vehiculo: VehiculoWithCliente; onSaved: () => void; onCancel: () => void }) {
  const qc = useQueryClient()
  const { isAdmin } = useAuth()
  const { data: marcas } = useQuery({ queryKey: ['marcas'], queryFn: () => catalogosApi.marcas() })
  const { data: colores } = useQuery({ queryKey: ['colores'], queryFn: () => catalogosApi.colores() })
  const { data: clasesVehiculo } = useQuery({ queryKey: ['clases-vehiculo'], queryFn: () => vehiculoCatalogosApi.clasesVehiculo.list() })
  const { data: tiposCarroceria } = useQuery({ queryKey: ['tipos-carroceria'], queryFn: () => vehiculoCatalogosApi.tiposCarroceria.list() })
  const { data: combustibles } = useQuery({ queryKey: ['combustibles'], queryFn: () => vehiculoCatalogosApi.combustibles.list() })

  // WHY (QA Yasmin #32 — VEH005): la placa solo es editable si el vehículo
  // no tiene ninguna orden de trabajo asociada; si tiene y quedó mal, la
  // salida es inactivar el vehículo (rol Administrador), no editar la placa.
  const { data: ordenesDelVehiculo } = useQuery({
    queryKey: ['ordenes-vehiculo', vehiculo.id],
    queryFn: () => ordenesApi.list({ vehiculo_id: vehiculo.id }),
  })
  const placaBloqueada = (ordenesDelVehiculo?.data.data.length ?? 0) > 0

  const [marcaNombre, setMarcaNombre] = useState('')
  const [marcaId, setMarcaId] = useState(vehiculo.marca_id ?? '')
  const [lineaNombre, setLineaNombre] = useState('')
  const [lineaId, setLineaId] = useState(vehiculo.linea_id ?? '')
  const [colorNombre, setColorNombre] = useState('')
  const [colorId, setColorId] = useState(vehiculo.color_id ?? '')
  const [propietarioNombre, setPropietarioNombre] = useState(vehiculo.propietario_nombre)
  const [propietarioClienteId, setPropietarioClienteId] = useState(vehiculo.propietario_cliente_id ?? '')

  const { data: lineasDeMarca } = useQuery({
    queryKey: ['lineas', marcaId],
    queryFn: () => catalogosApi.lineas(marcaId),
    enabled: !!marcaId,
  })

  // WHY: precargar los nombres una vez llegan los catálogos — el vehículo
  // solo trae los IDs de marca/línea/color, no sus nombres. El snapshot
  // inicial (useFormDirty) se actualiza junto con estos — no son "cambios
  // del usuario", son la carga inicial real del registro.
  useEffect(() => {
    const m = marcas?.data.data.find(x => x.id === vehiculo.marca_id)
    if (m) {
      setMarcaNombre(m.nombre)
      setSnapshotInicial(s => ({ ...s, marcaNombre: m.nombre }))
    }
  }, [marcas, vehiculo.marca_id])
  useEffect(() => {
    const l = lineasDeMarca?.data.data.find(x => x.id === vehiculo.linea_id)
    if (l) {
      setLineaNombre(l.nombre)
      setSnapshotInicial(s => ({ ...s, lineaNombre: l.nombre }))
    }
  }, [lineasDeMarca, vehiculo.linea_id])
  useEffect(() => {
    const c = colores?.data.data.find(x => x.id === vehiculo.color_id)
    if (c) {
      setColorNombre(c.nombre)
      setSnapshotInicial(s => ({ ...s, colorNombre: c.nombre }))
    }
  }, [colores, vehiculo.color_id])

  // WHY: un vehículo de registro rápido (Fase 2, WhatsApp) puede tener estos
  // campos en null — se coalesce a valores por defecto razonables para que
  // los inputs controlados no reciban null (React los trataría como
  // "uncontrolled" y el asesor no vería nada seleccionado). año NO cae a un
  // valor por defecto (QA Yasmin #33) — si viene null queda vacío de verdad.
  const [form, setForm] = useState({
    patente: vehiculo.patente, vin: vehiculo.vin ?? '', motor: vehiculo.motor ?? '',
    año: vehiculo.año ?? undefined as number | undefined,
    clase_vehiculo_id: vehiculo.clase_vehiculo_id ?? '', tipo_carroceria_id: vehiculo.tipo_carroceria_id ?? '',
    combustible_id: vehiculo.combustible_id ?? '',
    // WHY (QA Yasmin #27): "Kilometraje" pasa a "Último Kilometraje
    // Registrado" — solo visible/editable acá (edición), nunca en creación.
    kilometraje: vehiculo.kilometraje, estado: vehiculo.estado,
  })

  // WHY: botón "Guardar sin cambios" inactivo (pedido ago 2026) — marca/
  // línea/color arrancan vacíos y se completan async (ver efectos arriba),
  // por eso el snapshot inicial también se actualiza ahí en vez de quedar
  // fijo en useState().
  const [snapshotInicial, setSnapshotInicial] = useState({
    marcaNombre: '', lineaNombre: '', colorNombre: '', propietarioNombre, ...form,
  })
  const isDirty = useFormDirty(snapshotInicial, { marcaNombre, lineaNombre, colorNombre, propietarioNombre, ...form })

  const CAMPOS_MAYUSCULAS = new Set(['vin', 'motor'])
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm(f => ({ ...f, [k]: CAMPOS_MAYUSCULAS.has(k) ? aMayusculas(e.target.value) : e.target.value }))

  // WHY (QA Yasmin #23): mismo filtro preventivo que en VehiculoForm.
  const setPlaca = (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm(f => ({ ...f, patente: e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 6) }))
  const placaInvalida = form.patente.length > 0 && !PLACA_REGEX.test(form.patente)

  const handleMarcaChange = (nombre: string) => {
    setMarcaNombre(aMayusculas(nombre))
    setMarcaId('')
    setLineaNombre('')
    setLineaId('')
  }
  // WHY (QA Yasmin #35): invalidar catálogos tras crear "al vuelo" — ver
  // misma nota en VehiculoForm.resolveMarca.
  const resolveMarca = async () => {
    if (!marcaNombre.trim() || marcaId) return
    const res = await catalogosApi.crearOReusarMarca(marcaNombre.trim())
    setMarcaId(res.data.data.id)
    setMarcaNombre(res.data.data.nombre)
    qc.invalidateQueries({ queryKey: ['marcas'] })
  }
  const resolveLinea = async () => {
    if (!lineaNombre.trim() || lineaId || !marcaId) return
    const res = await catalogosApi.crearOReusarLinea(marcaId, lineaNombre.trim())
    setLineaId(res.data.data.id)
    setLineaNombre(res.data.data.nombre)
    qc.invalidateQueries({ queryKey: ['lineas', marcaId] })
  }
  const resolveColor = async () => {
    if (!colorNombre.trim() || colorId) return
    const res = await catalogosApi.crearOReusarColor(colorNombre.trim())
    setColorId(res.data.data.id)
    setColorNombre(res.data.data.nombre)
    qc.invalidateQueries({ queryKey: ['colores'] })
  }

  const updateMutation = useMutation({
    mutationFn: (d: Partial<VehiculoCreate>) => vehiculosApi.update(vehiculo.id, d),
    onSuccess: onSaved,
  })

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    await resolveMarca()
    await resolveLinea()
    await resolveColor()
    const marca = marcaId || (await catalogosApi.crearOReusarMarca(marcaNombre.trim())).data.data.id
    const linea = lineaId || (await catalogosApi.crearOReusarLinea(marca, lineaNombre.trim())).data.data.id
    const color = colorId || (await catalogosApi.crearOReusarColor(colorNombre.trim())).data.data.id

    updateMutation.mutate({
      marca_id: marca, linea_id: linea, color_id: color,
      propietario_nombre: propietarioNombre,
      propietario_cliente_id: propietarioClienteId || null,
      ...form,
    })
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label className="form-label">Propietario *</label>
        <PropietarioBuscador
          nombreSeleccionado={propietarioNombre}
          onSeleccionar={(id, nombre) => { setPropietarioClienteId(id); setPropietarioNombre(nombre) }}
        />
        <p className="text-xs mt-1" style={{ color: '#6B7280' }}>
          {propietarioClienteId
            ? 'Enlazado a un cliente registrado.'
            : 'No necesariamente es un Cliente registrado — puedes escribir el nombre tal como aparece en la tarjeta de propiedad.'}
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Placa *</label>
          <input
            value={form.patente} onChange={setPlaca} required maxLength={6}
            disabled={placaBloqueada} className="input"
          />
          {placaBloqueada ? (
            <p className="text-xs mt-1 flex items-center gap-1" style={{ color: '#F59E0B' }}>
              <ShieldAlert size={12} /> Tiene órdenes de servicio asociadas — no se puede editar la placa.
              {isAdmin && ' Si está mal, marca el vehículo como Inactivo más abajo.'}
            </p>
          ) : placaInvalida && (
            <p className="text-xs mt-1" style={{ color: '#EF4444' }}>
              La placa debe tener el formato AAA123 (3 letras + 3 números).
            </p>
          )}
        </div>
        <div>
          <label className="form-label">Año *</label>
          <input
            type="number" value={form.año ?? ''}
            onChange={(e) => setForm(f => ({ ...f, año: e.target.value ? parseInt(e.target.value, 10) : undefined }))}
            required min={1900} max={AÑO_ACTUAL} className="input"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Marca *</label>
          <input list="edit-marcas-list" value={marcaNombre} onChange={(e) => handleMarcaChange(e.target.value)} onBlur={resolveMarca} required className="input" />
          <datalist id="edit-marcas-list">{marcas?.data.data.map(m => <option key={m.id} value={m.nombre} />)}</datalist>
        </div>
        <div>
          <label className="form-label">Línea *</label>
          <input list="edit-lineas-list" value={lineaNombre} onChange={(e) => setLineaNombre(aMayusculas(e.target.value))} onBlur={resolveLinea} required disabled={!marcaId} className="input" />
          <datalist id="edit-lineas-list">{lineasDeMarca?.data.data.map(l => <option key={l.id} value={l.nombre} />)}</datalist>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">VIN *</label>
          <input value={form.vin} onChange={set('vin')} required maxLength={17} className="input" />
        </div>
        <div>
          <label className="form-label">Número de motor *</label>
          <input value={form.motor} onChange={set('motor')} required className="input" />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Clase de vehículo *</label>
          <select value={form.clase_vehiculo_id} onChange={set('clase_vehiculo_id')} required className="input">
            <option value="">Seleccionar...</option>
            {clasesVehiculo?.data.data.map(c => <option key={c.id} value={c.id}>{c.nombre}</option>)}
          </select>
        </div>
        <div>
          <label className="form-label">Tipo de carrocería *</label>
          <select value={form.tipo_carroceria_id} onChange={set('tipo_carroceria_id')} required className="input">
            <option value="">Seleccionar...</option>
            {tiposCarroceria?.data.data.map(t => <option key={t.id} value={t.id}>{t.nombre}</option>)}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Color *</label>
          <input list="edit-colores-list" value={colorNombre} onChange={(e) => setColorNombre(aMayusculas(e.target.value))} onBlur={resolveColor} required className="input" />
          <datalist id="edit-colores-list">{colores?.data.data.map(c => <option key={c.id} value={c.nombre} />)}</datalist>
        </div>
        <div>
          <label className="form-label">Combustible *</label>
          <select value={form.combustible_id} onChange={set('combustible_id')} required className="input">
            <option value="">Seleccionar...</option>
            {combustibles?.data.data.map(c => <option key={c.id} value={c.id}>{c.nombre}</option>)}
          </select>
        </div>
      </div>

      {!vehiculo.datos_completos && (
        <div className="p-3 rounded-lg text-xs" style={{ background: 'rgba(245,158,11,0.1)', border: '1px solid rgba(245,158,11,0.3)', color: '#F59E0B' }}>
          Este vehículo se registró desde WhatsApp con datos mínimos. Completa los campos marcados
          con * para cerrar el registro.
        </div>
      )}

      <div>
        <label className="form-label">Último Kilometraje Registrado</label>
        <input
          type="text" inputMode="numeric" pattern="[0-9]*"
          value={form.kilometraje ?? ''}
          onChange={(e) => {
            const digitos = e.target.value.replace(/\D/g, '')
            setForm(f => ({ ...f, kilometraje: digitos ? parseInt(digitos, 10) : undefined }))
          }}
          className="input"
        />
      </div>

      <div>
        <label className="form-label">Estado</label>
        {/* WHY (QA Yasmin #32): inactivar el vehículo está restringido a
            rol Administrador — mismo permiso que el backend exige. */}
        <select value={form.estado} onChange={set('estado')} className="input">
          <option value="activo">Activo</option>
          <option value="inactivo" disabled={!isAdmin}>Inactivo{!isAdmin ? ' (solo Administrador)' : ''}</option>
          <option value="vendido">Vendido</option>
          <option value="siniestrado">Siniestrado</option>
        </select>
      </div>

      {updateMutation.isError && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(updateMutation.error, 'No se pudo guardar — revisa los datos e intenta de nuevo.')}
        </p>
      )}

      <div className="flex gap-2">
        <button type="button" onClick={onCancel} className="btn-ghost flex-1 py-3">Cancelar</button>
        <button type="submit" disabled={updateMutation.isPending || !isDirty} className="flex-1 btn-primary flex items-center justify-center gap-2 py-3">
          {updateMutation.isPending ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Guardar cambios'}
        </button>
      </div>
    </form>
  )
}

// WHY: "hoja de vida" completa — datos + edición + galería persistente +
// historial de órdenes, todo en un solo panel expandible por vehículo.
function VehiculoDetalle({ vehiculoId }: { vehiculoId: string }) {
  const qc = useQueryClient()
  const [editando, setEditando] = useState(false)
  const { data, isLoading } = useQuery({
    queryKey: ['vehiculo-detalle', vehiculoId],
    queryFn: () => vehiculosApi.get(vehiculoId),
  })
  const { data: clasesVehiculo } = useQuery({ queryKey: ['clases-vehiculo'], queryFn: () => vehiculoCatalogosApi.clasesVehiculo.list() })
  const { data: tiposCarroceria } = useQuery({ queryKey: ['tipos-carroceria'], queryFn: () => vehiculoCatalogosApi.tiposCarroceria.list() })
  const { data: combustibles } = useQuery({ queryKey: ['combustibles'], queryFn: () => vehiculoCatalogosApi.combustibles.list() })
  const v = data?.data.data

  if (isLoading || !v) {
    return <Loader2 className="animate-spin" size={18} style={{ color: '#5B6167' }} />
  }

  if (editando) {
    return (
      <VehiculoEditForm
        vehiculo={v}
        onCancel={() => setEditando(false)}
        onSaved={() => { qc.invalidateQueries({ queryKey: ['vehiculo-detalle', vehiculoId] }); qc.invalidateQueries({ queryKey: ['vehiculos'] }); setEditando(false) }}
      />
    )
  }

  const mostrar = (valor: string | number | null | undefined, etiqueta?: Record<string, string>) => {
    if (valor === null || valor === undefined || valor === '') return '—'
    return etiqueta?.[valor] ?? valor
  }

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-semibold text-white">Datos del vehículo</h3>
          {!v.datos_completos && <span className="badge badge-warning">Datos pendientes</span>}
        </div>
        <button onClick={() => setEditando(true)} className="btn-ghost text-xs py-1.5 px-3 flex items-center gap-1.5">
          <Pencil size={13} /> Editar
        </button>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 gap-x-4 gap-y-3 text-sm">
        <div><p style={{ color: '#6B7280' }}>Propietario</p><p className="text-white mt-0.5">{v.propietario_nombre}</p></div>
        <div><p style={{ color: '#6B7280' }}>Placa</p><p className="mono text-white mt-0.5">{v.patente}</p></div>
        <div><p style={{ color: '#6B7280' }}>VIN</p><p className="mono text-white mt-0.5">{mostrar(v.vin)}</p></div>
        <div><p style={{ color: '#6B7280' }}>Motor</p><p className="mono text-white mt-0.5">{mostrar(v.motor)}</p></div>
        <div><p style={{ color: '#6B7280' }}>Año</p><p className="text-white mt-0.5">{mostrar(v.año)}</p></div>
        <div><p style={{ color: '#6B7280' }}>Clase</p><p className="text-white mt-0.5">{nombrePorId(v.clase_vehiculo_id, clasesVehiculo?.data.data)}</p></div>
        <div><p style={{ color: '#6B7280' }}>Carrocería</p><p className="text-white mt-0.5">{nombrePorId(v.tipo_carroceria_id, tiposCarroceria?.data.data)}</p></div>
        <div><p style={{ color: '#6B7280' }}>Combustible</p><p className="text-white mt-0.5">{nombrePorId(v.combustible_id, combustibles?.data.data)}</p></div>
        {v.kilometraje != null && <div><p style={{ color: '#6B7280' }}>Kilometraje</p><p className="text-white mt-0.5">{v.kilometraje.toLocaleString()} km</p></div>}
        <div><p style={{ color: '#6B7280' }}>Estado</p><p className="mt-0.5"><span className={`badge ${v.estado === 'activo' ? 'badge-success' : 'badge-neutral'}`}>{v.estado}</span></p></div>
      </div>

      <div>
        <h3 className="text-sm font-semibold text-white mb-2 flex items-center gap-1.5"><Camera size={14} /> Registro fotográfico</h3>
        <VehiculoFotosStep vehiculoId={vehiculoId} />
      </div>

      <div>
        <h3 className="text-sm font-semibold text-white mb-2 flex items-center gap-1.5"><ClipboardList size={14} /> Historial de órdenes de servicio</h3>
        <VehiculoHistorialOrdenes vehiculoId={vehiculoId} />
      </div>
    </div>
  )
}

export default function Vehiculos() {
  const qc = useQueryClient()
  const [searchParams] = useSearchParams()
  const [search, setSearch] = useState('')
  const [showModal, setShowModal] = useState(false)
  const [pendingCancel, setPendingCancel] = useState(false)
  const [formDirty, setFormDirty] = useState(false)
  const [mensaje, setMensaje] = useState<string | null>(null)
  const [vehiculoCreado, setVehiculoCreado] = useState<Vehiculo | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [soloPendientes, setSoloPendientes] = useState(false)

  const clienteIdFiltro = searchParams.get('cliente_id') ?? undefined

  const { data, isLoading } = useQuery({
    queryKey: ['vehiculos', search, clienteIdFiltro, soloPendientes],
    queryFn: () => search.length >= 2
      ? vehiculosApi.search(search)
      : vehiculosApi.list({ cliente_id: clienteIdFiltro, datos_completos: soloPendientes ? false : undefined }),
  })

  const createMutation = useMutation({
    mutationFn: (d: VehiculoCreate) => vehiculosApi.create(d),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['vehiculos'] })
      // WHY: no cerramos el modal — pasamos al paso de registro fotográfico
      // (pedido explícito del usuario), tanto si es nuevo como si la placa
      // ya existía (VEH002) — en ambos casos ya hay un vehiculo_id válido.
      setVehiculoCreado(res.data.data!)
      if (res.status === 200) {
        setMensaje('Ya existía un vehículo con esa placa — se cargaron sus datos existentes.')
      } else {
        setMensaje('Vehículo registrado correctamente.')
      }
    },
  })

  const cerrarModal = () => {
    setShowModal(false)
    setVehiculoCreado(null)
  }

  const vehiculos: VehiculoListItem[] = data?.data.data ?? []

  return (
    <div className="space-y-6">
      <div className="page-header flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
            <Car size={16} />
            <span>Gestión de vehículos</span>
          </div>
          <h1 className="page-title">Vehículos</h1>
          <p className="page-subtitle mt-0.5">{data?.data.meta.total ?? 0} registrados</p>
        </div>
        <button onClick={() => setShowModal(true)} className="btn-primary flex items-center gap-2">
          <Plus size={18} /> Registrar vehículo
        </button>
      </div>

      {mensaje && (
        <div className="card px-4 py-3 flex items-center justify-between text-sm" style={{ color: '#5B6167' }}>
          <span>{mensaje}</span>
          <button onClick={() => setMensaje(null)} className="btn-ghost p-1"><X size={14} /></button>
        </div>
      )}

      <div className="flex flex-col sm:flex-row gap-3 items-start sm:items-center">
        <div className="relative max-w-md w-full">
          <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2" style={{ color: '#5B6167' }} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Buscar por placa, VIN o motor..."
            className="input pl-10 w-full"
          />
        </div>
        <button
          onClick={() => setSoloPendientes(v => !v)}
          className="text-xs px-4 py-2 rounded-full font-medium border transition-colors shrink-0"
          style={soloPendientes
            ? { background: '#F59E0B', color: '#ECEEF1', borderColor: '#F59E0B' }
            : { color: '#5B6167', borderColor: 'rgba(120,125,130,0.3)', background: 'transparent' }}
        >
          Solo datos pendientes (WhatsApp)
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {isLoading && (
          <div className="col-span-3 text-center py-12" style={{ color: '#5B6167' }}>
            <Loader2 className="animate-spin inline mr-2" size={18} />Cargando...
          </div>
        )}
        {!isLoading && vehiculos.length === 0 && (
          <div className="col-span-3 empty-state py-12">
            <div className="empty-state-icon"><Car size={32} /></div>
            <p className="empty-state-text">No se encontraron vehículos</p>
          </div>
        )}
        {vehiculos.map((v) => (
          <div key={v.id} className="card p-5 hover:bg-white/5 transition-all duration-200 group cursor-pointer" onClick={() => setSelectedId(selectedId === v.id ? null : v.id)}>
            <div className="flex items-start justify-between mb-4">
              <div className="flex items-start gap-2">
                <ChevronRight size={16} className="shrink-0 mt-1 transition-transform" style={{ color: '#5B6167', transform: selectedId === v.id ? 'rotate(90deg)' : 'none' }} />
                <div>
                  <p className="font-bold text-white">{v.descripcion_completa}</p>
                  <p className="text-sm mt-0.5 flex items-center gap-2" style={{ color: '#5B6167' }}>
                    <span className="flex items-center gap-1">{v.color_nombre}</span>
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                {!v.datos_completos && (
                  <div className="badge badge-warning" title="Registrado por WhatsApp — faltan datos por completar">
                    Datos pendientes
                  </div>
                )}
                {v.necesita_servicio && (
                  <div className="flex items-center gap-1 badge badge-warning">
                    <AlertTriangle size={12} /> Servicio
                  </div>
                )}
              </div>
            </div>

            <div className="space-y-2.5">
              <div className="flex items-center justify-between text-sm">
                <span style={{ color: '#5B6167' }}>Placa</span>
                <span className="mono text-white px-2 py-0.5 rounded" style={{ background: 'rgba(120,125,130,0.12)' }}>{v.patente}</span>
              </div>
              {v.kilometraje && (
                <div className="flex items-center justify-between text-sm">
                  <span style={{ color: '#5B6167' }}>Kilometraje</span>
                  <span className="font-medium text-white flex items-center gap-1"><Gauge size={14} />{v.kilometraje.toLocaleString()} km</span>
                </div>
              )}
              <div className="flex items-center justify-between pt-2" style={{ borderTop: '1px solid rgba(120,125,130,0.12)' }}>
                <span className={`badge ${v.estado === 'activo' ? 'badge-success' : 'badge-neutral'}`}>{v.estado}</span>
              </div>
            </div>
          </div>
        ))}
      </div>

      {selectedId && (
        <div className="card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-bold text-white">Hoja de vida del vehículo</h2>
            <button onClick={() => setSelectedId(null)} className="btn-ghost p-1.5 rounded-lg"><X size={16} /></button>
          </div>
          <VehiculoDetalle vehiculoId={selectedId} />
        </div>
      )}

      {showModal && !vehiculoCreado && (
        <Modal title="Registrar vehículo" onClose={() => (formDirty ? setPendingCancel(true) : setShowModal(false))}>
          <VehiculoForm
            onSubmit={(d) => createMutation.mutate(d)}
            loading={createMutation.isPending}
            onRequestCancel={() => (formDirty ? setPendingCancel(true) : setShowModal(false))}
            onDirtyChange={setFormDirty}
            error={createMutation.isError ? apiErrorMessage(createMutation.error, 'No se pudo registrar el vehículo') : undefined}
          />
        </Modal>
      )}

      {showModal && vehiculoCreado && (
        <Modal title={`Fotos — ${vehiculoCreado.patente}`} onClose={cerrarModal}>
          <VehiculoFotosStep vehiculoId={vehiculoCreado.id} onFinish={cerrarModal} />
        </Modal>
      )}

      {pendingCancel && (
        <ConfirmDescartar
          onSeguir={() => setPendingCancel(false)}
          onConfirm={() => { setShowModal(false); setPendingCancel(false) }}
        />
      )}
    </div>
  )
}
