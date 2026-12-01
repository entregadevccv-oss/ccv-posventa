import { useEffect, useRef, useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { clientesApi, catalogosApi, type Cliente, type ClienteCreate, type ClienteListItem } from '../lib/api'
import { Search, Plus, Car, Phone, Mail, Trash2, X, Loader2, Users } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'
import { ConfirmDescartar } from '../components/ConfirmDescartar'
import { TelefonoConIndicativo } from '../components/TelefonoConIndicativo'
import { aMayusculas } from '../lib/texto'
import { calcularDigitoVerificacionNit, validarDireccionDian } from '../lib/dian'
import { useFormDirty } from '../hooks/useFormDirty'

function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  return (
    <div className="modal-overlay">
      <div className="modal-box w-full max-w-lg">
        <div className="modal-header">
          <h2 className="modal-title">{title}</h2>
          <button onClick={onClose} className="btn-ghost p-1.5 rounded-lg transition-colors"><X size={18} /></button>
        </div>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  )
}

const FORM_VACIO: ClienteCreate = {
  tipo_persona_id: '', tipo_identificacion_id: '', numero_identificacion: '',
  digito_verificacion: '', razon_social: '', direccion: '',
  pais_id: '', departamento_id: '', ciudad_id: '',
  indicativo_telefono: '+57', telefono: '',
  email: '', nombre_contacto: '',
  indicativo_contacto_telefono: '+57', contacto_telefono: '',
  whatsapp_usuario: '', es_aseguradora: false,
}

// WHY: mayúsculas obligatorias en todo texto libre (pedido explícito del
// usuario, "en todo el entorno") — solo aplica a estos campos de texto
// libre, no a email (semántica distinta) ni a selects/números/teléfonos.
const CAMPOS_MAYUSCULAS = new Set<keyof ClienteCreate>(['razon_social', 'direccion', 'nombre_contacto'])

function ClienteForm({
  initial, onSubmit, loading, onRequestCancel, onDirtyChange, datosCompletos, idActual,
  onNumeroIdentificacionBlur,
}: {
  initial?: Partial<{ [K in keyof ClienteCreate]: ClienteCreate[K] | null }>
  onSubmit: (d: ClienteCreate) => void
  loading: boolean
  onRequestCancel: () => void
  onDirtyChange: (dirty: boolean) => void
  datosCompletos?: boolean
  idActual?: string
  onNumeroIdentificacionBlur: (tipoIdentificacionId: string, numeroIdentificacion: string, idActual?: string) => void
}) {
  const formInicial = useRef<ClienteCreate>({ ...FORM_VACIO, ...Object.fromEntries(
    Object.entries(initial ?? {}).map(([k, v]) => [k, v ?? FORM_VACIO[k as keyof ClienteCreate]])
  ) })
  const [form, setForm] = useState<ClienteCreate>(formInicial.current)
  // WHY (QA Yasmin #8/#9): numero_identificacion mostraba errores solo al
  // intentar guardar — se restringe a solo dígitos mientras se digita
  // (mismo patrón que TelefonoConIndicativo, todos los tipos de
  // identificación colombianos —CC/CE/NIT— son numéricos) y se marca
  // "tocado" al perder el foco para mostrar el error inline de inmediato.
  const [numeroIdTocado, setNumeroIdTocado] = useState(false)

  const isDirty = useFormDirty(formInicial.current, form)
  useEffect(() => { onDirtyChange(isDirty) }, [isDirty])

  const { data: tiposPersona } = useQuery({ queryKey: ['tipos-persona'], queryFn: () => catalogosApi.tiposPersona() })
  const { data: paises } = useQuery({ queryKey: ['paises'], queryFn: () => catalogosApi.paises() })
  const { data: departamentos } = useQuery({ queryKey: ['departamentos'], queryFn: () => catalogosApi.departamentos() })

  // WHY: mismo criterio de default que el backend (crear_cliente_rapido) —
  // Colombia preseleccionada solo en un formulario nuevo (pais_id vacío),
  // nunca sobrescribe lo que ya trae un cliente existente al editar.
  useEffect(() => {
    if (form.pais_id || !paises?.data.data.length) return
    const colombia = paises.data.data.find(p => p.nombre.toLowerCase() === 'colombia')
    if (colombia) setForm(f => (f.pais_id ? f : { ...f, pais_id: colombia.id }))
  }, [paises, form.pais_id])

  // RN-CLI-001 / CL009 / CL010: solo se muestran los tipos de identificación válidos para el tipo de persona elegido
  const { data: tiposIdentificacion } = useQuery({
    queryKey: ['tipos-identificacion', form.tipo_persona_id],
    queryFn: () => catalogosApi.tiposIdentificacion(form.tipo_persona_id),
    enabled: !!form.tipo_persona_id,
  })
  // RN-CLI-005 / CL019: ciudades filtradas por departamento
  const { data: ciudades } = useQuery({
    queryKey: ['ciudades', form.departamento_id],
    queryFn: () => catalogosApi.ciudades(form.departamento_id),
    enabled: !!form.departamento_id,
  })

  const tipoPersonaSeleccionado = tiposPersona?.data.data.find(t => t.id === form.tipo_persona_id)
  const tipoIdentificacionSeleccionado = tiposIdentificacion?.data.data.find(t => t.id === form.tipo_identificacion_id)
  const esJuridica = tipoPersonaSeleccionado?.codigo === 'juridica'
  const esNit = tipoIdentificacionSeleccionado?.codigo === 'NIT'

  // WHY: dígito de verificación ya NO se digita — se calcula en vivo con el
  // mismo algoritmo módulo-11 de la DIAN que usa el backend (fuente de
  // verdad real al guardar), esto es solo para que el usuario lo vea antes.
  useEffect(() => {
    if (esNit && form.numero_identificacion) {
      const dv = calcularDigitoVerificacionNit(form.numero_identificacion)
      setForm(f => (f.digito_verificacion === (dv ?? '') ? f : { ...f, digito_verificacion: dv ?? '' }))
    }
  }, [esNit, form.numero_identificacion])

  // WHY: es_aseguradora solo es válido para NIT (validado también en el
  // servicio) — si el tipo de identificación deja de ser NIT, se limpia
  // para no enviar un valor que el backend rechazaría.
  useEffect(() => {
    if (!esNit && form.es_aseguradora) setForm(f => ({ ...f, es_aseguradora: false }))
  }, [esNit, form.es_aseguradora])

  // RN-CLI-001: si cambia el tipo de persona, limpiar tipo de identificación (puede dejar de ser válido)
  const handleTipoPersonaChange = (id: string) => setForm(f => ({ ...f, tipo_persona_id: id, tipo_identificacion_id: '' }))
  // RN-CLI-005: si cambia el departamento, limpiar ciudad
  const handleDepartamentoChange = (id: string) => setForm(f => ({ ...f, departamento_id: id, ciudad_id: '' }))

  const set = (k: keyof ClienteCreate) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    const valor = CAMPOS_MAYUSCULAS.has(k) ? aMayusculas(e.target.value) : e.target.value
    setForm(f => ({ ...f, [k]: valor }))
  }

  const direccionInvalida = form.direccion.length > 0 && !validarDireccionDian(form.direccion)

  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(form) }} className="space-y-4">
      {datosCompletos === false && (
        <div className="p-3 rounded-lg text-xs" style={{ background: 'rgba(245,158,11,0.1)', border: '1px solid rgba(245,158,11,0.3)', color: '#F59E0B' }}>
          Este cliente se registró desde WhatsApp con datos mínimos. Completa los campos marcados
          con * para cerrar el registro.
        </div>
      )}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Tipo de persona *</label>
          <select value={form.tipo_persona_id} onChange={(e) => handleTipoPersonaChange(e.target.value)} required className="input">
            <option value="">Seleccionar...</option>
            {tiposPersona?.data.data.map(t => <option key={t.id} value={t.id}>{t.nombre}</option>)}
          </select>
        </div>
        <div>
          <label className="form-label">Tipo de identificación *</label>
          <select value={form.tipo_identificacion_id} onChange={set('tipo_identificacion_id')} required disabled={!form.tipo_persona_id} className="input">
            <option value="">Seleccionar...</option>
            {tiposIdentificacion?.data.data.map(t => <option key={t.id} value={t.id}>{t.nombre}</option>)}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Número de identificación *</label>
          <input
            value={form.numero_identificacion}
            onChange={(e) => setForm(f => ({ ...f, numero_identificacion: e.target.value.replace(/\D/g, '').slice(0, 50) }))}
            onBlur={() => {
              setNumeroIdTocado(true)
              onNumeroIdentificacionBlur(form.tipo_identificacion_id, form.numero_identificacion, idActual)
            }}
            required inputMode="numeric" className="input" placeholder="Sin puntos ni guiones"
          />
          {numeroIdTocado && !form.numero_identificacion && (
            <p className="text-xs mt-1" style={{ color: '#EF4444' }}>Este campo es obligatorio.</p>
          )}
        </div>
        {esNit && (
          <div>
            <label className="form-label">Dígito de verificación</label>
            <input value={form.digito_verificacion} readOnly disabled className="input" placeholder="Se calcula solo" />
          </div>
        )}
      </div>

      <div>
        <label className="form-label">Razón social / Nombre completo *</label>
        <input value={form.razon_social} onChange={set('razon_social')} required className="input" placeholder="Nombre completo o empresa" />
      </div>

      {esJuridica && (
        <div>
          <label className="form-label">Nombre de contacto</label>
          <input value={form.nombre_contacto} onChange={set('nombre_contacto')} className="input" placeholder="Persona de contacto en la empresa" />
        </div>
      )}

      <div>
        <label className="form-label">Dirección *</label>
        <input value={form.direccion} onChange={set('direccion')} required className="input" placeholder="Ej. CL 26 # 68-35" />
        {direccionInvalida && (
          <p className="text-xs mt-1" style={{ color: '#EF4444' }}>
            La dirección debe seguir la nomenclatura urbana nacional, ej: CL 26 # 68-35
          </p>
        )}
      </div>

      <div>
        <label className="form-label">País *</label>
        <select value={form.pais_id} onChange={set('pais_id')} required className="input">
          <option value="">Seleccionar...</option>
          {paises?.data.data.map(p => <option key={p.id} value={p.id}>{p.nombre}</option>)}
        </select>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Departamento *</label>
          <select value={form.departamento_id} onChange={(e) => handleDepartamentoChange(e.target.value)} required className="input">
            <option value="">Seleccionar...</option>
            {departamentos?.data.data.map(d => <option key={d.id} value={d.id}>{d.nombre}</option>)}
          </select>
        </div>
        <div>
          <label className="form-label">Ciudad *</label>
          <select value={form.ciudad_id} onChange={set('ciudad_id')} required disabled={!form.departamento_id} className="input">
            <option value="">Seleccionar...</option>
            {ciudades?.data.data.map(c => <option key={c.id} value={c.id}>{c.nombre}</option>)}
          </select>
        </div>
      </div>

      <TelefonoConIndicativo
        label="Teléfono" required
        indicativo={form.indicativo_telefono} telefono={form.telefono}
        onIndicativoChange={(v) => setForm(f => ({ ...f, indicativo_telefono: v }))}
        onTelefonoChange={(v) => setForm(f => ({ ...f, telefono: v }))}
      />

      {esJuridica && (
        <TelefonoConIndicativo
          label="Teléfono de contacto"
          indicativo={form.indicativo_contacto_telefono || '+57'} telefono={form.contacto_telefono ?? ''}
          onIndicativoChange={(v) => setForm(f => ({ ...f, indicativo_contacto_telefono: v }))}
          onTelefonoChange={(v) => setForm(f => ({ ...f, contacto_telefono: v }))}
        />
      )}

      <div>
        <label className="form-label">Email *</label>
        <input value={form.email} onChange={set('email')} required type="email" className="input" placeholder="correo@ejemplo.com" />
      </div>

      <div>
        <label className="form-label">Usuario de WhatsApp</label>
        <input
          value={form.whatsapp_usuario ?? ''}
          onChange={(e) => setForm(f => ({ ...f, whatsapp_usuario: e.target.value.replace(/\D/g, '').slice(0, 15) }))}
          className="input" placeholder="Si es distinto al teléfono principal"
        />
      </div>

      {esNit && (
        <label className="flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}>
          <input
            type="checkbox" checked={form.es_aseguradora ?? false}
            onChange={(e) => setForm(f => ({ ...f, es_aseguradora: e.target.checked }))}
          />
          Este cliente es una aseguradora
        </label>
      )}

      <div className="flex gap-2">
        <button type="button" onClick={onRequestCancel} className="btn-ghost flex-1 py-3">Cancelar</button>
        <button type="submit" disabled={loading || !isDirty} className="flex-1 btn-primary flex items-center justify-center gap-2 py-3">
          {loading ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Guardar cliente'}
        </button>
      </div>
    </form>
  )
}

export default function Clientes() {
  const qc = useQueryClient()
  const { isAdmin } = useAuth()
  const [buscarIdentificacion, setBuscarIdentificacion] = useState('')
  const [buscarRazonSocial, setBuscarRazonSocial] = useState('')
  const [showModal, setShowModal] = useState(false)
  const [editCliente, setEditCliente] = useState<Cliente | null>(null)
  const [pendingCancel, setPendingCancel] = useState<'crear' | 'editar' | null>(null)
  const [mensaje, setMensaje] = useState<string | null>(null)
  const [page, setPage] = useState(1)
  const [soloPendientes, setSoloPendientes] = useState(false)
  const [formDirty, setFormDirty] = useState(false)
  const [clienteExistente, setClienteExistente] = useState<Cliente | null>(null)

  const buscando = buscarIdentificacion.trim().length >= 2 || buscarRazonSocial.trim().length >= 2

  const { data, isLoading } = useQuery({
    queryKey: ['clientes', page, buscarIdentificacion, buscarRazonSocial, soloPendientes],
    queryFn: () => buscando
      ? clientesApi.buscar({
          identificacion: buscarIdentificacion.trim() || undefined,
          razon_social: buscarRazonSocial.trim() || undefined,
        })
      : clientesApi.list(page, 50, soloPendientes ? false : undefined),
  })

  const createMutation = useMutation({
    mutationFn: (d: ClienteCreate) => clientesApi.create(d),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['clientes'] })
      setShowModal(false)
      // CL013: red de seguridad — si de todos modos llega a enviarse un
      // duplicado (el usuario ignoró la pregunta de verificar-existente),
      // el backend responde 200 (no 201) con el existente en vez de fallar.
      if (res.status === 200) {
        setMensaje('Ya existía un cliente con esa identificación — se cargaron sus datos, puedes actualizarlo.')
        setEditCliente(res.data.data)
      } else {
        setMensaje('Cliente creado correctamente.')
      }
    },
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: ClienteCreate }) => clientesApi.update(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['clientes'] })
      setEditCliente(null)
      setMensaje('Cliente actualizado correctamente.')
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => clientesApi.delete(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['clientes'] }),
  })

  // WHY: botón Guardar inactivo sin cambios (pedido explícito) implica que
  // cerrar sin cambios tampoco debe preguntar si se descartan — solo se
  // pide confirmación (ConfirmDescartar) cuando el formulario SÍ tiene
  // cambios sin guardar.
  const handleRequestClose = (modo: 'crear' | 'editar') => {
    if (formDirty) {
      setPendingCancel(modo)
    } else if (modo === 'crear') {
      setShowModal(false)
    } else {
      setEditCliente(null)
    }
  }

  // WHY: a partir del número de identificación (con tipo ya elegido) se
  // pregunta al usuario si quiere cargar los datos de un cliente que ya
  // existe con esa identificación — en vez del auto-cargado silencioso
  // que había antes. idActual evita preguntar por el mismo registro que
  // ya se está editando.
  const handleVerificarExistente = async (tipoIdentificacionId: string, numeroIdentificacion: string, idActual?: string) => {
    if (!tipoIdentificacionId || !numeroIdentificacion) return
    try {
      const res = await clientesApi.verificarExistente(tipoIdentificacionId, numeroIdentificacion)
      const encontrado = res.data.data
      if (encontrado && encontrado.id !== idActual) {
        setClienteExistente(encontrado)
      }
    } catch {
      // WHY: si la verificación falla no debe bloquear el diligenciamiento del formulario
    }
  }

  const clientes: ClienteListItem[] = data?.data.data ?? []
  const meta = data?.data.meta

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="page-header">
        <div>
          <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
            <Users size={16} />
            <span>Gestión de clientes</span>
          </div>
          <h1 className="page-title">Clientes</h1>
          <p className="page-subtitle mt-0.5">{meta?.total ?? 0} clientes registrados</p>
        </div>
        <button onClick={() => setShowModal(true)} className="btn-primary flex items-center gap-2">
          <Plus size={18} /> Nuevo cliente
        </button>
      </div>

      {mensaje && (
        <div className="card px-4 py-3 flex items-center justify-between text-sm" style={{ color: '#5B6167' }}>
          <span>{mensaje}</span>
          <button onClick={() => setMensaje(null)} className="btn-ghost p-1"><X size={14} /></button>
        </div>
      )}

      {/* Buscador: RN-CLI-007/RN-CLI-008 — por identificación o por razón social */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-2xl">
        <div className="relative">
          <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2" style={{ color: '#5B6167' }} />
          <input
            value={buscarIdentificacion}
            onChange={(e) => { setBuscarIdentificacion(e.target.value); setPage(1) }}
            placeholder="Buscar por identificación..."
            className="input pl-10 w-full"
          />
        </div>
        <div className="relative">
          <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2" style={{ color: '#5B6167' }} />
          <input
            value={buscarRazonSocial}
            onChange={(e) => { setBuscarRazonSocial(e.target.value); setPage(1) }}
            placeholder="Buscar por razón social..."
            className="input pl-10 w-full"
          />
        </div>
      </div>

      {!buscando && (
        <button
          onClick={() => { setSoloPendientes(v => !v); setPage(1) }}
          className="text-xs px-4 py-2 rounded-full font-medium border transition-colors"
          style={soloPendientes
            ? { background: '#F59E0B', color: '#ECEEF1', borderColor: '#F59E0B' }
            : { color: '#5B6167', borderColor: 'rgba(120,125,130,0.3)', background: 'transparent' }}
        >
          Solo datos pendientes (WhatsApp)
        </button>
      )}

      {/* Tabla */}
      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5 text-xs uppercase tracking-wider">Identificación</th>
                <th className="text-left px-5 py-3.5 text-xs uppercase tracking-wider">Razón social</th>
                <th className="text-left px-5 py-3.5 text-xs uppercase tracking-wider hidden md:table-cell">Contacto</th>
                <th className="text-right px-5 py-3.5 text-xs uppercase tracking-wider">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td colSpan={4} className="text-center py-12" style={{ color: '#5B6167' }}>
                    <Loader2 className="animate-spin inline mr-2" size={18} />Cargando...
                  </td>
                </tr>
              )}
              {!isLoading && clientes.length === 0 && (
                <tr>
                  <td colSpan={4} className="py-12">
                    <div className="empty-state">
                      <div className="empty-state-icon"><Users size={32} /></div>
                      <p className="empty-state-text">No se encontraron clientes</p>
                    </div>
                  </td>
                </tr>
              )}
              {clientes.map((c) => (
                <tr
                  key={c.id}
                  className="hover:bg-white/5 transition-colors cursor-pointer"
                  onClick={() => clientesApi.get(c.id).then(res => setEditCliente(res.data.data))}
                >
                  <td className="px-5 py-3.5">
                    <span className="mono text-xs" style={{ color: '#5B6167' }}>{c.numero_identificacion}</span>
                  </td>
                  <td className="px-5 py-3.5 font-medium text-white">
                    <div className="flex items-center gap-2">
                      {c.razon_social}
                      {!c.datos_completos && (
                        <span className="badge badge-warning" title="Registrado por WhatsApp — faltan datos por completar">
                          Datos pendientes
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="px-5 py-3.5 hidden md:table-cell" style={{ color: '#5B6167' }}>
                    <div className="flex items-center gap-1.5 text-xs">
                      <Phone size={12} />{c.telefono}
                    </div>
                    <div className="flex items-center gap-1.5 text-xs mt-0.5">
                      <Mail size={12} />{c.email}
                    </div>
                  </td>
                  <td className="px-5 py-3.5" onClick={(e) => e.stopPropagation()}>
                    <div className="flex items-center justify-end gap-1">
                      <Link
                        to={`/vehiculos?cliente_id=${c.id}`}
                        className="p-2 rounded-lg transition-colors"
                        style={{ color: '#5B6167' }}
                        onMouseEnter={e => { (e.currentTarget as HTMLElement).style.color = '#3B82F6'; (e.currentTarget as HTMLElement).style.background = 'rgba(59,130,246,0.1)' }}
                        onMouseLeave={e => { (e.currentTarget as HTMLElement).style.color = '#5B6167'; (e.currentTarget as HTMLElement).style.background = 'transparent' }}
                        title="Ver vehículos"
                      >
                        <Car size={16} />
                      </Link>
                      {isAdmin && (
                        <button
                          onClick={() => deleteMutation.mutate(c.id)}
                          className="p-2 rounded-lg transition-colors"
                          style={{ color: '#5B6167' }}
                          onMouseEnter={e => { (e.currentTarget as HTMLElement).style.color = '#EF4444'; (e.currentTarget as HTMLElement).style.background = 'rgba(239,68,68,0.1)' }}
                          onMouseLeave={e => { (e.currentTarget as HTMLElement).style.color = '#5B6167'; (e.currentTarget as HTMLElement).style.background = 'transparent' }}
                          title="Eliminar"
                        >
                          <Trash2 size={16} />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {!buscando && meta && meta.total_pages > 1 && (
          <div className="px-5 py-3.5 flex items-center justify-between text-sm" style={{ borderTop: '1px solid rgba(120,125,130,0.12)', color: '#5B6167' }}>
            <span>Página {meta.page} de {meta.total_pages}</span>
            <div className="flex gap-2">
              <button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1} className="btn-ghost text-xs">Anterior</button>
              <button onClick={() => setPage(p => Math.min(meta.total_pages, p + 1))} disabled={page === meta.total_pages} className="btn-ghost text-xs">Siguiente</button>
            </div>
          </div>
        )}
      </div>

      {showModal && (
        <Modal title="Nuevo cliente" onClose={() => handleRequestClose('crear')}>
          <ClienteForm
            onSubmit={(d) => createMutation.mutate(d)}
            loading={createMutation.isPending}
            onRequestCancel={() => handleRequestClose('crear')}
            onDirtyChange={setFormDirty}
            onNumeroIdentificacionBlur={handleVerificarExistente}
          />
        </Modal>
      )}

      {editCliente && (
        <Modal title="Editar cliente" onClose={() => handleRequestClose('editar')}>
          <ClienteForm
            initial={editCliente}
            datosCompletos={editCliente.datos_completos}
            idActual={editCliente.id}
            onSubmit={(d) => updateMutation.mutate({ id: editCliente.id, data: d })}
            loading={updateMutation.isPending}
            onRequestCancel={() => handleRequestClose('editar')}
            onDirtyChange={setFormDirty}
            onNumeroIdentificacionBlur={handleVerificarExistente}
          />
        </Modal>
      )}

      {pendingCancel && (
        <ConfirmDescartar
          onSeguir={() => setPendingCancel(null)}
          onConfirm={() => {
            if (pendingCancel === 'crear') setShowModal(false)
            if (pendingCancel === 'editar') setEditCliente(null)
            setPendingCancel(null)
          }}
        />
      )}

      {clienteExistente && (
        <Modal title="Cliente existente" onClose={() => setClienteExistente(null)}>
          <p className="text-sm mb-4" style={{ color: '#5B6167' }}>
            Ya existe un cliente con esta identificación: <strong className="text-white">{clienteExistente.razon_social}</strong>. ¿Deseas cargar sus datos?
          </p>
          <div className="flex gap-2">
            <button onClick={() => setClienteExistente(null)} className="btn-ghost flex-1 py-2.5">No</button>
            <button
              onClick={() => {
                setEditCliente(clienteExistente)
                setShowModal(false)
                setClienteExistente(null)
              }}
              className="btn-primary flex-1 py-2.5"
            >
              Sí, cargar
            </button>
          </div>
        </Modal>
      )}
    </div>
  )
}
