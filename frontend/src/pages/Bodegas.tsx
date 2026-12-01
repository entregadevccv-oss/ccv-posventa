import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { bodegasApi, type Bodega, type BodegaCreate, apiErrorMessage } from '../lib/api'
import { Warehouse, Plus, Trash2, X, Loader2, Boxes, User } from 'lucide-react'
import { useAuth } from '../contexts/AuthContext'
import { aMayusculas } from '../lib/texto'
import { validarDireccionDian } from '../lib/dian'
import { useFormDirty } from '../hooks/useFormDirty'

const FORM_VACIO_BODEGA: BodegaCreate = { codigo_bodega: '', nombre: '', direccion: '', responsable: '' }
const CAMPOS_MAYUSCULAS_BODEGA = new Set<keyof BodegaCreate>(['codigo_bodega', 'nombre', 'direccion', 'responsable'])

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

function BodegaForm({ onSubmit, loading, errorMessage }: { onSubmit: (d: BodegaCreate) => void; loading: boolean; errorMessage?: string }) {
  const [form, setForm] = useState<BodegaCreate>(FORM_VACIO_BODEGA)
  const isDirty = useFormDirty(FORM_VACIO_BODEGA, form)
  const set = (k: keyof BodegaCreate) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm(f => ({ ...f, [k]: CAMPOS_MAYUSCULAS_BODEGA.has(k) ? aMayusculas(e.target.value) : e.target.value }))
  const direccionInvalida = !!form.direccion && !validarDireccionDian(form.direccion)

  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(form) }} className="space-y-4">
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Código *</label>
          <input value={form.codigo_bodega} onChange={set('codigo_bodega')} required placeholder="Ej. BOD-002" className="input" />
        </div>
        <div>
          <label className="form-label">Nombre *</label>
          <input value={form.nombre} onChange={set('nombre')} required placeholder="Ej. Bodega Repuestos Norte" className="input" />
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
      <div>
        <label className="form-label">Responsable</label>
        <input value={form.responsable ?? ''} onChange={set('responsable')} placeholder="Persona a cargo" className="input" />
      </div>
      {errorMessage && <p className="text-xs" style={{ color: '#EF4444' }}>{errorMessage}</p>}
      <button type="submit" disabled={loading || !isDirty} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {loading ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Guardar bodega'}
      </button>
    </form>
  )
}

function StockBodegaModal({ bodega, onClose }: { bodega: Bodega; onClose: () => void }) {
  const { data, isLoading } = useQuery({
    queryKey: ['bodega-stock', bodega.id],
    queryFn: () => bodegasApi.stock(bodega.id),
  })
  const filas = data?.data.data ?? []

  return (
    <Modal title={`Existencias — ${bodega.nombre}`} onClose={onClose}>
      {isLoading && (
        <div className="text-center py-8" style={{ color: '#5B6167' }}>
          <Loader2 className="animate-spin inline mr-2" size={16} /> Cargando...
        </div>
      )}
      {!isLoading && filas.length === 0 && (
        <div className="empty-state py-8">
          <div className="empty-state-icon"><Boxes size={28} /></div>
          <p className="empty-state-text">Esta bodega no tiene existencias todavía</p>
        </div>
      )}
      {!isLoading && filas.length > 0 && (
        <div className="space-y-1.5">
          {filas.map(f => (
            <div key={f.producto_id} className="flex justify-between items-center py-2 px-3 rounded-lg text-sm" style={{ background: '#F1F3F5' }}>
              <span className="text-white truncate mr-2">{f.producto_descripcion}</span>
              <div className="flex items-center gap-3 shrink-0">
                <span style={{ color: '#5B6167' }}>{f.stock_actual} un.</span>
                {f.costo_promedio && <span style={{ color: '#5B6167' }}>costo prom. ${parseFloat(f.costo_promedio).toLocaleString()}</span>}
              </div>
            </div>
          ))}
        </div>
      )}
    </Modal>
  )
}

export default function Bodegas() {
  const qc = useQueryClient()
  const { isAdmin } = useAuth()
  const [showModal, setShowModal] = useState(false)
  const [stockBodega, setStockBodega] = useState<Bodega | null>(null)
  const [page, setPage] = useState(1)

  const { data, isLoading } = useQuery({
    queryKey: ['bodegas', page],
    queryFn: () => bodegasApi.list({ page, per_page: 50 }),
  })

  const createMutation = useMutation({
    mutationFn: (d: BodegaCreate) => bodegasApi.create(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['bodegas'] }); setShowModal(false) },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => bodegasApi.delete(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['bodegas'] }),
  })

  const bodegas: Bodega[] = data?.data.data ?? []
  const meta = data?.data.meta

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
            <Warehouse size={16} />
            <span>Inventario — bodegas</span>
          </div>
          <h1 className="page-title">Bodegas</h1>
          <p className="page-subtitle mt-0.5">{meta?.total ?? 0} bodegas registradas</p>
        </div>
        <button onClick={() => setShowModal(true)} className="btn-primary flex items-center gap-2">
          <Plus size={18} /> Nueva bodega
        </button>
      </div>

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">Código</th>
                <th className="text-left px-5 py-3.5">Nombre</th>
                <th className="text-left px-5 py-3.5 hidden md:table-cell">Responsable</th>
                <th className="text-left px-5 py-3.5 hidden lg:table-cell">Dirección</th>
                <th className="text-right px-5 py-3.5">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td colSpan={5} className="text-center py-12" style={{ color: '#5B6167' }}>
                    <Loader2 className="animate-spin inline mr-2" size={18} />Cargando...
                  </td>
                </tr>
              )}
              {!isLoading && bodegas.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-16">
                    <div className="empty-state">
                      <div className="empty-state-icon"><Warehouse size={32} /></div>
                      <p className="empty-state-text">No se encontraron bodegas</p>
                    </div>
                  </td>
                </tr>
              )}
              {bodegas.map((b) => (
                <tr key={b.id} className="hover:bg-white/5 transition-colors">
                  <td className="px-5 py-3.5">
                    <span className="mono text-xs" style={{ color: '#5B6167' }}>{b.codigo_bodega}</span>
                  </td>
                  <td className="px-5 py-3.5 font-medium text-white">{b.nombre}</td>
                  <td className="px-5 py-3.5 hidden md:table-cell" style={{ color: '#5B6167' }}>
                    {b.responsable
                      ? <div className="flex items-center gap-1.5 text-xs"><User size={12} />{b.responsable}</div>
                      : <span style={{ color: '#6B7280' }}>—</span>}
                  </td>
                  <td className="px-5 py-3.5 hidden lg:table-cell" style={{ color: '#5B6167' }}>
                    {b.direccion || <span style={{ color: '#6B7280' }}>—</span>}
                  </td>
                  <td className="px-5 py-3.5">
                    <div className="flex items-center justify-end gap-1">
                      <button
                        onClick={() => setStockBodega(b)}
                        className="p-2 rounded-lg transition-colors"
                        style={{ color: '#5B6167' }}
                        onMouseEnter={e => { (e.currentTarget as HTMLElement).style.color = '#3B82F6'; (e.currentTarget as HTMLElement).style.background = 'rgba(59,130,246,0.1)' }}
                        onMouseLeave={e => { (e.currentTarget as HTMLElement).style.color = '#5B6167'; (e.currentTarget as HTMLElement).style.background = 'transparent' }}
                        title="Ver existencias"
                      >
                        <Boxes size={16} />
                      </button>
                      {isAdmin && (
                        <button
                          onClick={() => deleteMutation.mutate(b.id)}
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

        {deleteMutation.isError && (
          <p className="text-xs px-5 py-2" style={{ color: '#EF4444' }}>
            {apiErrorMessage(deleteMutation.error, 'No se pudo eliminar la bodega')}
          </p>
        )}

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
        <Modal title="Nueva bodega" onClose={() => setShowModal(false)}>
          <BodegaForm
            onSubmit={(d) => createMutation.mutate(d)}
            loading={createMutation.isPending}
            errorMessage={createMutation.isError ? apiErrorMessage(createMutation.error, 'No se pudo crear la bodega') : undefined}
          />
        </Modal>
      )}

      {stockBodega && <StockBodegaModal bodega={stockBodega} onClose={() => setStockBodega(null)} />}
    </div>
  )
}
