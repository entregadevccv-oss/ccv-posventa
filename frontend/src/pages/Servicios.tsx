import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { serviciosApi, type Servicio, type ServicioCreate } from '../lib/api'
import { Search, Plus, Trash2, X, Loader2, Clock, ShieldCheck, Wrench } from 'lucide-react'
import { useAuth } from '../contexts/AuthContext'
import { aMayusculas } from '../lib/texto'
import { useFormDirty } from '../hooks/useFormDirty'

const FORM_VACIO_SERVICIO: ServicioCreate = {
  nombre: '', descripcion: '', categoria: '',
  precio_mano_obra: 0, tiempo_estimado_horas: 1, nivel_complejidad: 'medio',
}
const CAMPOS_MAYUSCULAS_SERVICIO = new Set<keyof ServicioCreate>(['nombre', 'descripcion', 'categoria'])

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

function ServicioForm({ onSubmit, loading }: { onSubmit: (d: ServicioCreate) => void; loading: boolean }) {
  const [form, setForm] = useState<ServicioCreate>(FORM_VACIO_SERVICIO)
  const isDirty = useFormDirty(FORM_VACIO_SERVICIO, form)
  const set = (k: keyof ServicioCreate) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm(f => ({ ...f, [k]: CAMPOS_MAYUSCULAS_SERVICIO.has(k) ? aMayusculas(e.target.value) : e.target.value }))
  const setNum = (k: keyof ServicioCreate) => (e: React.ChangeEvent<HTMLInputElement>) => setForm(f => ({ ...f, [k]: parseFloat(e.target.value) || 0 }))

  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(form) }} className="space-y-4">
      <div>
        <label className="form-label">Categoría *</label>
        <input value={form.categoria} onChange={set('categoria')} required placeholder="Ej. Mecánica" className="input" />
      </div>
      <div>
        <label className="form-label">Nombre *</label>
        <input value={form.nombre} onChange={set('nombre')} required placeholder="Nombre del servicio" className="input" />
      </div>
      <div>
        <label className="form-label">Descripción *</label>
        <input value={form.descripcion} onChange={set('descripcion')} required placeholder="Descripción detallada" className="input" />
      </div>
      <div className="grid grid-cols-3 gap-4">
        <div>
          <label className="form-label">Precio mano obra *</label>
          <input type="number" value={form.precio_mano_obra} onChange={setNum('precio_mano_obra')} required min={0} step="0.01" className="input" />
        </div>
        <div>
          <label className="form-label">Tiempo (horas) *</label>
          <input type="number" value={form.tiempo_estimado_horas} onChange={setNum('tiempo_estimado_horas')} required min={0.5} step="0.5" className="input" />
        </div>
        <div>
          <label className="form-label">Complejidad</label>
          <select value={form.nivel_complejidad} onChange={set('nivel_complejidad')} className="input">
            <option value="bajo">Bajo</option>
            <option value="medio">Medio</option>
            <option value="alto">Alto</option>
            <option value="especializado">Especializado</option>
          </select>
        </div>
      </div>
      <button type="submit" disabled={loading || !isDirty} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {loading ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Guardar servicio'}
      </button>
    </form>
  )
}

function ComplejidadBadge({ nivel }: { nivel: string }) {
  const colors: Record<string, string> = {
    bajo: 'badge-success',
    medio: 'badge-warning',
    alto: 'badge-danger',
    especializado: 'badge-danger',
  }
  return <span className={`badge capitalize ${colors[nivel] ?? 'badge-neutral'}`}>{nivel}</span>
}

export default function Servicios() {
  const qc = useQueryClient()
  const { isAdmin } = useAuth()
  const [search, setSearch] = useState('')
  const [showModal, setShowModal] = useState(false)
  const [filtroCategoria, setFiltroCategoria] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['servicios', search, filtroCategoria],
    queryFn: () => search.length >= 2
      ? serviciosApi.search(search)
      : serviciosApi.list({ categoria: filtroCategoria || undefined }),
  })

  const createMutation = useMutation({
    mutationFn: (d: ServicioCreate) => serviciosApi.create(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['servicios'] }); setShowModal(false) },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => serviciosApi.delete(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['servicios'] }),
  })

  const servicios: Servicio[] = data?.data.data ?? []
  const meta = data?.data.meta
  const categorias = [...new Set(servicios.map(s => s.categoria))].filter(Boolean)

  return (
    <div className="space-y-6">
      <div className="page-header flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
            <Wrench size={16} />
            <span>Catálogo de servicios</span>
          </div>
          <h1 className="page-title">Servicios</h1>
          <p className="page-subtitle mt-0.5">{meta?.total ?? 0} servicios registrados</p>
        </div>
        <button onClick={() => setShowModal(true)} className="btn-primary flex items-center gap-2">
          <Plus size={18} /> Nuevo servicio
        </button>
      </div>

      <div className="flex gap-3">
        <div className="relative flex-1 max-w-md">
          <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2" style={{ color: '#5B6167' }} />
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Buscar servicios..." className="input pl-10 w-full" />
        </div>
        <select value={filtroCategoria} onChange={(e) => setFiltroCategoria(e.target.value)} className="input w-auto">
          <option value="">Todas las categorías</option>
          {categorias.map(c => <option key={c} value={c}>{c}</option>)}
        </select>
      </div>

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">Código</th>
                <th className="text-left px-5 py-3.5">Servicio</th>
                <th className="text-left px-5 py-3.5 hidden md:table-cell">Categoría</th>
                <th className="text-right px-5 py-3.5">Precio</th>
                <th className="text-center px-5 py-3.5 hidden md:table-cell">Tiempo</th>
                <th className="text-center px-5 py-3.5 hidden lg:table-cell">Complejidad</th>
                <th className="text-center px-5 py-3.5 hidden lg:table-cell">Estado</th>
                <th className="text-right px-5 py-3.5">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td colSpan={8} className="text-center py-12" style={{ color: '#5B6167' }}>
                    <Loader2 className="animate-spin inline mr-2" size={18} />Cargando...
                  </td>
                </tr>
              )}
              {!isLoading && servicios.length === 0 && (
                <tr>
                  <td colSpan={8} className="text-center py-12" style={{ color: '#5B6167' }}>
                    No se encontraron servicios
                  </td>
                </tr>
              )}
              {servicios.map((s) => (
                <tr key={s.id} className="hover:bg-white/5 transition-colors">
                  <td className="px-5 py-3.5">
                    <span className="mono text-xs" style={{ color: '#5B6167' }}>{s.codigo_servicio}</span>
                  </td>
                  <td className="px-5 py-3.5">
                    <p className="font-medium text-white">{s.nombre}</p>
                    <p className="text-xs truncate max-w-xs" style={{ color: '#5B6167' }}>{s.descripcion}</p>
                  </td>
                  <td className="px-5 py-3.5 hidden md:table-cell">
                    <span className="badge badge-neutral">{s.categoria}</span>
                  </td>
                  <td className="px-5 py-3.5 text-right font-medium text-white">${parseFloat(s.precio_mano_obra).toLocaleString()}</td>
                  <td className="px-5 py-3.5 hidden md:table-cell text-center">
                    <div className="flex items-center justify-center gap-1" style={{ color: '#5B6167' }}>
                      <Clock size={13} /><span>{s.tiempo_estimado_horas}h</span>
                    </div>
                  </td>
                  <td className="px-5 py-3.5 hidden lg:table-cell text-center">
                    <ComplejidadBadge nivel={s.nivel_complejidad} />
                  </td>
                  <td className="px-5 py-3.5 hidden lg:table-cell text-center">
                    {s.activo ? <span className="badge badge-success">Activo</span> : <span className="badge badge-neutral">Inactivo</span>}
                  </td>
                  <td className="px-5 py-3.5">
                    <div className="flex items-center justify-end gap-1">
                      {s.es_mantenimiento_preventivo && (
                        <span title="Mantenimiento preventivo">
                          <ShieldCheck size={16} className="text-corp-accent" />
                        </span>
                      )}
                      {isAdmin && (
                        <button
                          onClick={() => deleteMutation.mutate(s.id)}
                          className="p-2 rounded-lg transition-colors btn-ghost hover:text-red-400"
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
        <Modal title="Nuevo servicio" onClose={() => setShowModal(false)}>
          <ServicioForm onSubmit={(d) => createMutation.mutate(d)} loading={createMutation.isPending} />
        </Modal>
      )}
    </div>
  )
}
