import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { proveedoresApi, type Proveedor, type ProveedorCreate } from '../lib/api'
import { Search, Plus, Phone, Mail, Trash2, X, Loader2, Star, Globe, Truck } from 'lucide-react'
import { useAuth } from '../contexts/AuthContext'
import { aMayusculas } from '../lib/texto'
import { validarDireccionDian } from '../lib/dian'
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

// WHY: mayúsculas obligatorias en texto libre — no aplica a identificación
// tributaria/documento (mismo criterio que Cliente.numero_identificacion),
// teléfono/fax, email, ni sitio_web (URLs son sensibles a mayúsculas).
const CAMPOS_MAYUSCULAS_PROVEEDOR = new Set<keyof ProveedorCreate>([
  'codigo_proveedor', 'razon_social', 'direccion', 'ubicacion', 'contacto', 'condiciones_pago', 'notas',
])

function ProveedorForm({ initial, onSubmit, loading }: { initial?: Partial<ProveedorCreate>; onSubmit: (d: ProveedorCreate) => void; loading: boolean }) {
  const [formInicial] = useState<ProveedorCreate>({
    codigo_proveedor: initial?.codigo_proveedor ?? '',
    razon_social: initial?.razon_social ?? '',
    tipo_proveedor: initial?.tipo_proveedor ?? 'repuestos',
    identificacion_tributaria: initial?.identificacion_tributaria ?? '',
    documento_identidad: initial?.documento_identidad ?? '',
    telefono: initial?.telefono ?? '',
    fax: initial?.fax ?? '',
    email: initial?.email ?? '',
    direccion: initial?.direccion ?? '',
    ubicacion: initial?.ubicacion ?? '',
    contacto: initial?.contacto ?? '',
    sitio_web: initial?.sitio_web ?? '',
    condiciones_pago: initial?.condiciones_pago ?? '',
    calificacion: initial?.calificacion ?? undefined,
    notas: initial?.notas ?? '',
  })
  const [form, setForm] = useState<ProveedorCreate>(formInicial)
  const isDirty = useFormDirty(formInicial, form)
  const set = (k: keyof ProveedorCreate) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm(f => ({ ...f, [k]: CAMPOS_MAYUSCULAS_PROVEEDOR.has(k) ? aMayusculas(e.target.value) : e.target.value }))
  const direccionInvalida = !!form.direccion && !validarDireccionDian(form.direccion)

  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(form) }} className="space-y-4">
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Código *</label>
          <input value={form.codigo_proveedor} onChange={set('codigo_proveedor')} required placeholder="Ej. PROV-001" className="input" />
        </div>
        <div>
          <label className="form-label">Tipo *</label>
          <select value={form.tipo_proveedor} onChange={set('tipo_proveedor')} required className="input">
            <option value="repuestos">Repuestos</option>
            <option value="servicios">Servicios</option>
            <option value="ambos">Ambos</option>
          </select>
        </div>
      </div>
      <div>
        <label className="form-label">Razón social *</label>
        <input value={form.razon_social} onChange={set('razon_social')} required placeholder="Nombre o empresa" className="input" />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">NIT / RUT</label>
          <input value={form.identificacion_tributaria ?? ''} onChange={set('identificacion_tributaria')} className="input" />
        </div>
        <div>
          <label className="form-label">Documento identidad</label>
          <input value={form.documento_identidad ?? ''} onChange={set('documento_identidad')} className="input" />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Teléfono</label>
          <input value={form.telefono ?? ''} onChange={set('telefono')} type="tel" className="input" />
        </div>
        <div>
          <label className="form-label">Email</label>
          <input value={form.email ?? ''} onChange={set('email')} type="email" className="input" />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Contacto</label>
          <input value={form.contacto ?? ''} onChange={set('contacto')} placeholder="Persona de contacto" className="input" />
        </div>
        <div>
          <label className="form-label">Sitio web</label>
          <input value={form.sitio_web ?? ''} onChange={set('sitio_web')} placeholder="https://..." className="input" />
        </div>
      </div>
      <div>
        <label className="form-label">Dirección</label>
        <input value={form.direccion ?? ''} onChange={set('direccion')} placeholder="Ej. CL 26 # 68-35" className="input" />
        {direccionInvalida && (
          <p className="text-xs mt-1" style={{ color: '#EF4444' }}>
            La dirección debe seguir la nomenclatura urbana nacional, ej: CL 26 # 68-35
          </p>
        )}
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Ciudad / Distrito</label>
          <input value={form.ubicacion ?? ''} onChange={set('ubicacion')} className="input" />
        </div>
        <div>
          <label className="form-label">Condiciones de pago</label>
          <input value={form.condiciones_pago ?? ''} onChange={set('condiciones_pago')} placeholder="Ej. 30 días" className="input" />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Calificación (1-5)</label>
          <input type="number" value={form.calificacion ?? ''} onChange={(e) => setForm(f => ({ ...f, calificacion: parseInt(e.target.value) || undefined }))} min={1} max={5} className="input" />
        </div>
        <div>
          <label className="form-label">Fax</label>
          <input value={form.fax ?? ''} onChange={set('fax')} className="input" />
        </div>
      </div>
      <div>
        <label className="form-label">Notas</label>
        <input value={form.notas ?? ''} onChange={set('notas')} placeholder="Observaciones adicionales" className="input" />
      </div>
      <button type="submit" disabled={loading || !isDirty} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {loading ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Guardar proveedor'}
      </button>
    </form>
  )
}

function Stars({ rating }: { rating?: number }) {
  if (!rating) return <span style={{ color: '#6B7280' }}>—</span>
  return (
    <div className="flex gap-0.5">
      {Array.from({ length: 5 }, (_, i) => (
        <Star key={i} size={14} className={i < rating ? 'text-amber-400 fill-amber-400' : 'text-corp-gray opacity-30'} />
      ))}
    </div>
  )
}

export default function Proveedores() {
  const qc = useQueryClient()
  const { isAdmin } = useAuth()
  const [search, setSearch] = useState('')
  const [showModal, setShowModal] = useState(false)
  const [page, setPage] = useState(1)

  const { data, isLoading } = useQuery({
    queryKey: ['proveedores', page, search],
    queryFn: () => search.length >= 2
      ? proveedoresApi.search(search)
      : proveedoresApi.list({ page, per_page: 50 }),
  })

  const createMutation = useMutation({
    mutationFn: (d: ProveedorCreate) => proveedoresApi.create(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['proveedores'] }); setShowModal(false) },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => proveedoresApi.delete(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['proveedores'] }),
  })

  const proveedores: Proveedor[] = data?.data.data ?? []
  const meta = data?.data.meta
  const tipoLabel: Record<string, string> = { repuestos: 'Repuestos', servicios: 'Servicios', ambos: 'Ambos' }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
            <Truck size={16} />
            <span>Gestión de proveedores</span>
          </div>
          <h1 className="page-title">Proveedores</h1>
          <p className="page-subtitle mt-0.5">{meta?.total ?? 0} proveedores registrados</p>
        </div>
        <button onClick={() => setShowModal(true)} className="btn-primary flex items-center gap-2">
          <Plus size={18} /> Nuevo proveedor
        </button>
      </div>

      <div className="relative max-w-md">
        <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2" style={{ color: '#5B6167' }} />
        <input value={search} onChange={(e) => { setSearch(e.target.value); setPage(1) }} placeholder="Buscar por nombre, código o documento..." className="input pl-10 w-full" />
      </div>

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">Código</th>
                <th className="text-left px-5 py-3.5">Razón social</th>
                <th className="text-left px-5 py-3.5 hidden md:table-cell">Tipo</th>
                <th className="text-left px-5 py-3.5 hidden lg:table-cell">Contacto</th>
                <th className="text-center px-5 py-3.5 hidden md:table-cell">Calificación</th>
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
              {!isLoading && proveedores.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-16">
                    <div className="empty-state">
                      <div className="empty-state-icon"><Truck size={32} /></div>
                      <p className="empty-state-text">No se encontraron proveedores</p>
                    </div>
                  </td>
                </tr>
              )}
              {proveedores.map((p) => (
                <tr key={p.id} className="hover:bg-white/5 transition-colors">
                  <td className="px-5 py-3.5">
                    <span className="mono text-xs" style={{ color: '#5B6167' }}>{p.codigo_proveedor}</span>
                  </td>
                  <td className="px-5 py-3.5 font-medium text-white">{p.razon_social}</td>
                  <td className="px-5 py-3.5 hidden md:table-cell">
                    <span className="badge badge-info capitalize">{tipoLabel[p.tipo_proveedor] ?? p.tipo_proveedor}</span>
                  </td>
                  <td className="px-5 py-3.5 hidden lg:table-cell" style={{ color: '#5B6167' }}>
                    {p.telefono && (
                      <div className="flex items-center gap-1.5 text-xs">
                        <Phone size={12} />{p.telefono}
                      </div>
                    )}
                    {p.email && (
                      <div className="flex items-center gap-1.5 text-xs mt-0.5">
                        <Mail size={12} />{p.email}
                      </div>
                    )}
                    {!p.telefono && !p.email && <span style={{ color: '#6B7280' }}>—</span>}
                  </td>
                  <td className="px-5 py-3.5 hidden md:table-cell text-center">
                    <Stars rating={p.calificacion} />
                  </td>
                  <td className="px-5 py-3.5">
                    <div className="flex items-center justify-end gap-1">
                      {p.sitio_web && (
                        <a
                          href={p.sitio_web}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="p-2 rounded-lg transition-colors"
                          style={{ color: '#5B6167' }}
                          onMouseEnter={e => { (e.currentTarget as HTMLElement).style.color = '#3B82F6'; (e.currentTarget as HTMLElement).style.background = 'rgba(59,130,246,0.1)' }}
                          onMouseLeave={e => { (e.currentTarget as HTMLElement).style.color = '#5B6167'; (e.currentTarget as HTMLElement).style.background = 'transparent' }}
                          title="Sitio web"
                        >
                          <Globe size={16} />
                        </a>
                      )}
                      {isAdmin && (
                        <button
                          onClick={() => deleteMutation.mutate(p.id)}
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

        {meta && meta.total_pages > 1 && (
          <div
            className="px-5 py-3.5 flex items-center justify-between text-sm"
            style={{ borderTop: '1px solid rgba(120,125,130,0.12)', color: '#5B6167' }}
          >
            <span>Página {meta.page} de {meta.total_pages}</span>
            <div className="flex gap-2">
              <button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1} className="btn-ghost text-xs">Anterior</button>
              <button onClick={() => setPage(p => Math.min(meta.total_pages, p + 1))} disabled={page === meta.total_pages} className="btn-ghost text-xs">Siguiente</button>
            </div>
          </div>
        )}
      </div>

      {showModal && (
        <Modal title="Nuevo proveedor" onClose={() => setShowModal(false)}>
          <ProveedorForm onSubmit={(d) => createMutation.mutate(d)} loading={createMutation.isPending} />
        </Modal>
      )}
    </div>
  )
}
