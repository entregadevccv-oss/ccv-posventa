import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { empleadosApi, seniorityApi, apiErrorMessage, type Empleado, type EmpleadoCreate } from '../lib/api'
import { Search, Plus, Trash2, X, Loader2, UserCheck, UserX, Briefcase, UserCog, Power } from 'lucide-react'
import { useAuth } from '../contexts/AuthContext'
import { aMayusculas } from '../lib/texto'
import { useFormDirty } from '../hooks/useFormDirty'

function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  return (
    <div className="modal-overlay">
      <div className="modal-box w-full max-w-lg">
        <div className="modal-header">
          <h2 className="modal-title">{title}</h2>
          <button onClick={onClose} className="p-1.5 hover:bg-white/10 rounded-lg transition-colors text-corp-gray hover:text-white"><X size={18} /></button>
        </div>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  )
}

const crearFormVacioEmpleado = (): EmpleadoCreate => ({
  codigo_empleado: '', cedula: '', nombre_completo: '', cargo: '',
  especialidades: '', tipo_tecnico: 'interno', fecha_ingreso: new Date().toISOString().split('T')[0],
})
// WHY: mayúsculas obligatorias en texto libre — no aplica a cédula (número
// de identificación, mismo criterio que Cliente.numero_identificacion),
// fecha, ni a los selects (cargo/tipo_tecnico/seniority_id).
const CAMPOS_MAYUSCULAS_EMPLEADO = new Set<keyof EmpleadoCreate>(['codigo_empleado', 'nombre_completo', 'especialidades'])

function EmpleadoForm({ onSubmit, loading, error }: { onSubmit: (d: EmpleadoCreate) => void; loading: boolean; error?: string }) {
  const [formInicial] = useState(crearFormVacioEmpleado)
  const [form, setForm] = useState<EmpleadoCreate>(formInicial)
  const isDirty = useFormDirty(formInicial, form)
  const set = (k: keyof EmpleadoCreate) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm(f => ({ ...f, [k]: CAMPOS_MAYUSCULAS_EMPLEADO.has(k) ? aMayusculas(e.target.value) : e.target.value }))
  const esExterno = form.tipo_tecnico === 'externo'

  const { data: seniorityData } = useQuery({
    queryKey: ['seniority', 'activos'],
    queryFn: () => seniorityApi.list(true),
  })
  const nivelesSeniority = seniorityData?.data.data ?? []

  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(form) }} className="space-y-4">
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Código *</label>
          <input value={form.codigo_empleado} onChange={set('codigo_empleado')} required placeholder="Ej. EMP-001" className="input" />
        </div>
        <div>
          <label className="form-label">Cédula *</label>
          <input value={form.cedula} onChange={set('cedula')} required placeholder="Documento de identidad" className="input" />
        </div>
      </div>
      <div>
        <label className="form-label">Nombre completo *</label>
        <input value={form.nombre_completo} onChange={set('nombre_completo')} required className="input" />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Cargo *</label>
          <select value={form.cargo} onChange={set('cargo')} required className="input">
            <option value="">Seleccionar...</option>
            <option value="tecnico">Técnico</option>
            <option value="tecnico senior">Técnico Senior</option>
            <option value="mecanico">Mecánico</option>
            <option value="electricista">Electricista</option>
            <option value="pintor">Pintor</option>
            <option value="asesor">Asesor de servicio</option>
            <option value="administrativo">Administrativo</option>
            <option value="gerente">Gerente</option>
          </select>
        </div>
        <div>
          <label className="form-label">Fecha ingreso *</label>
          <input type="date" value={form.fecha_ingreso} onChange={set('fecha_ingreso')} required className="input" />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Tipo de técnico *</label>
          <select value={form.tipo_tecnico} onChange={set('tipo_tecnico')} required className="input">
            <option value="interno">Interno</option>
            <option value="externo">Externo</option>
          </select>
          <p className="text-xs mt-1" style={{ color: '#6B7280' }}>
            Externo: requiere especialidades y solo puede asignarse a órdenes junto con un asesor de posventa.
          </p>
        </div>
        <div>
          <label className="form-label">Especialidades{esExterno ? ' *' : ''}</label>
          <input
            value={form.especialidades ?? ''} onChange={set('especialidades')}
            required={esExterno} placeholder="Ej. Motor, transmisión, frenos" className="input"
          />
        </div>
      </div>
      <div>
        <label className="form-label">Seniority</label>
        <select
          value={form.seniority_id ?? ''}
          onChange={(e) => setForm(f => ({ ...f, seniority_id: e.target.value || null }))}
          className="input"
        >
          <option value="">Sin asignar</option>
          {nivelesSeniority.map(s => (
            <option key={s.id} value={s.id} className="capitalize">{s.nombre} ({s.porcentaje_comision}% comisión)</option>
          ))}
        </select>
      </div>
      {error && <p className="text-xs" style={{ color: '#EF4444' }}>{error}</p>}
      <button type="submit" disabled={loading || !isDirty} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {loading ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Guardar empleado'}
      </button>
    </form>
  )
}

export default function Empleados() {
  const qc = useQueryClient()
  const { isAdmin } = useAuth()
  const [search, setSearch] = useState('')
  const [showModal, setShowModal] = useState(false)
  const [filtroCargo, setFiltroCargo] = useState('')
  const [soloDisponibles, setSoloDisponibles] = useState(false)

  const { data, isLoading } = useQuery({
    queryKey: ['empleados', search, filtroCargo, soloDisponibles],
    queryFn: () => soloDisponibles
      ? empleadosApi.disponibles()
      : search.length >= 2
        ? empleadosApi.list({ cargo: filtroCargo || undefined })
        : empleadosApi.list({ cargo: filtroCargo || undefined }),
  })

  const createMutation = useMutation({
    mutationFn: (d: EmpleadoCreate) => empleadosApi.create(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['empleados'] }); setShowModal(false) },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => empleadosApi.delete(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['empleados'] }),
  })

  const toggleActivoMutation = useMutation({
    mutationFn: ({ id, activo }: { id: string; activo: boolean }) => empleadosApi.update(id, { activo }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['empleados'] }),
  })

  const empleados: Empleado[] = data?.data.data ?? []
  const meta = data?.data.meta

  const filtered = search.length >= 2
    ? empleados.filter(e => e.nombre_completo.toLowerCase().includes(search.toLowerCase()) || e.codigo_empleado.toLowerCase().includes(search.toLowerCase()))
    : empleados

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
            <UserCog size={16} />
            <span>Gestión de personal</span>
          </div>
          <h1 className="page-title">Empleados y Técnicos</h1>
          <p className="page-subtitle mt-0.5">{meta?.total ?? 0} empleados registrados</p>
        </div>
        <button onClick={() => setShowModal(true)} className="btn-primary flex items-center gap-2">
          <Plus size={18} /> Nuevo empleado
        </button>
      </div>

      <div className="flex gap-3 flex-wrap">
        <div className="relative flex-1 min-w-[200px] max-w-md">
          <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2" style={{ color: '#5B6167' }} />
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Buscar por nombre o código..." className="input pl-10 w-full" />
        </div>
        <select value={filtroCargo} onChange={(e) => setFiltroCargo(e.target.value)} className="input w-auto">
          <option value="">Todos los cargos</option>
          <option value="tecnico">Técnico</option>
          <option value="tecnico senior">Técnico Senior</option>
          <option value="mecanico">Mecánico</option>
          <option value="electricista">Electricista</option>
          <option value="pintor">Pintor</option>
          <option value="asesor">Asesor</option>
          <option value="administrativo">Administrativo</option>
        </select>
        <button
          onClick={() => setSoloDisponibles(v => !v)}
          className={`flex items-center gap-2 px-4 py-2 rounded-lg border text-sm font-medium transition-colors ${soloDisponibles ? 'bg-corp-success text-white border-corp-success' : 'border-white/20 hover:border-corp-success'}`}
          style={soloDisponibles ? {} : { color: '#5B6167' }}
        >
          <UserCheck size={16} /> Disponibles
        </button>
      </div>

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">Código</th>
                <th className="text-left px-5 py-3.5">Nombre</th>
                <th className="text-left px-5 py-3.5 hidden md:table-cell">Cargo</th>
                <th className="text-left px-5 py-3.5 hidden lg:table-cell">Especialidades</th>
                <th className="text-center px-5 py-3.5">Estado</th>
                <th className="text-right px-5 py-3.5">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td colSpan={6} className="text-center py-12" style={{ color: '#5B6167' }}>
                    <Loader2 className="animate-spin inline mr-2" size={18} />Cargando...
                  </td>
                </tr>
              )}
              {!isLoading && filtered.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-16">
                    <div className="empty-state">
                      <div className="empty-state-icon"><UserCog size={28} /></div>
                      <p className="empty-state-text">No se encontraron empleados</p>
                    </div>
                  </td>
                </tr>
              )}
              {filtered.map((e) => (
                <tr key={e.id} className="hover:bg-white/5 transition-colors">
                  <td className="px-5 py-3.5">
                    <span className="mono text-xs" style={{ color: '#5B6167' }}>{e.codigo_empleado}</span>
                  </td>
                  <td className="px-5 py-3.5 font-medium text-white">{e.nombre_completo}</td>
                  <td className="px-5 py-3.5 hidden md:table-cell">
                    <div className="flex items-center gap-1.5" style={{ color: '#5B6167' }}>
                      <Briefcase size={13} />
                      <span className="capitalize text-white">{e.cargo}</span>
                      {e.tipo_tecnico === 'externo' && (
                        <span className="badge badge-warning" title="Técnico externo — requiere especialidades, solo asignable con un asesor de posventa">Externo</span>
                      )}
                    </div>
                  </td>
                  <td className="px-5 py-3.5 hidden lg:table-cell text-xs" style={{ color: '#5B6167' }}>
                    {e.especialidades || <span style={{ color: '#6B7280' }}>—</span>}
                  </td>
                  <td className="px-5 py-3.5 text-center">
                    {e.activo ? <span className="badge badge-success">Activo</span> : <span className="badge badge-danger">Inactivo</span>}
                  </td>
                  <td className="px-5 py-3.5">
                    <div className="flex items-center justify-end gap-1">
                      {e.puede_recibir_ordenes
                        ? <span title="Puede recibir órdenes"><UserCheck size={16} className="text-corp-success" /></span>
                        : <span title="No puede recibir órdenes"><UserX size={16} style={{ color: '#6B7280' }} /></span>
                      }
                      {isAdmin && (
                        <button
                          onClick={() => toggleActivoMutation.mutate({ id: e.id, activo: !e.activo })}
                          disabled={toggleActivoMutation.isPending}
                          className="p-2 rounded-lg transition-colors hover:bg-white/10"
                          style={{ color: e.activo ? '#22C55E' : '#6B7280' }}
                          title={e.activo ? 'Inactivar empleado' : 'Activar empleado'}
                        >
                          <Power size={16} />
                        </button>
                      )}
                      {isAdmin && (
                        <button
                          onClick={() => deleteMutation.mutate(e.id)}
                          className="p-2 rounded-lg transition-colors hover:bg-red-500/10"
                          style={{ color: '#6B7280' }}
                          onMouseEnter={ev => (ev.currentTarget.style.color = '#EF4444')}
                          onMouseLeave={ev => (ev.currentTarget.style.color = '#6B7280')}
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
      </div>

      {showModal && (
        <Modal title="Nuevo empleado" onClose={() => setShowModal(false)}>
          <EmpleadoForm
            onSubmit={(d) => createMutation.mutate(d)}
            loading={createMutation.isPending}
            error={createMutation.isError ? apiErrorMessage(createMutation.error, 'No se pudo guardar el empleado') : undefined}
          />
        </Modal>
      )}
    </div>
  )
}
