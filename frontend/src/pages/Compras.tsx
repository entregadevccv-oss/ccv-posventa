import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  notasEntradaApi, proveedoresApi, bodegasApi, productosApi, apiErrorMessage,
  type NotaEntradaCreate, type NotaEntradaItemCreate, type NotaEntradaListItem,
} from '../lib/api'
import { ShoppingCart, Plus, X, Loader2, Trash2 } from 'lucide-react'

function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  return (
    <div className="modal-overlay">
      <div className="modal-box w-full max-w-2xl">
        <div className="modal-header">
          <h2 className="modal-title">{title}</h2>
          <button onClick={onClose} className="p-1.5 hover:bg-white/10 rounded-lg transition-colors text-corp-gray hover:text-white"><X size={18} /></button>
        </div>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  )
}

function NotaEntradaForm({ onSubmit, loading, errorMessage }: { onSubmit: (d: NotaEntradaCreate) => void; loading: boolean; errorMessage?: string }) {
  const { data: proveedores } = useQuery({ queryKey: ['proveedores-select'], queryFn: () => proveedoresApi.list({ per_page: 100 }) })
  const { data: bodegas } = useQuery({ queryKey: ['bodegas-select'], queryFn: () => bodegasApi.list({ per_page: 100 }) })
  const { data: productos } = useQuery({ queryKey: ['productos-select-compra'], queryFn: () => productosApi.list({ per_page: 100 }) })

  const [tipoCompra, setTipoCompra] = useState<'nacional' | 'importacion'>('nacional')
  const [proveedorId, setProveedorId] = useState('')
  const [bodegaId, setBodegaId] = useState('')
  const [numeroFactura, setNumeroFactura] = useState('')
  const [items, setItems] = useState<NotaEntradaItemCreate[]>([{ producto_id: '', cantidad: 1, costo_unitario: 0 }])

  const actualizarItem = (idx: number, cambios: Partial<NotaEntradaItemCreate>) =>
    setItems(prev => prev.map((it, i) => i === idx ? { ...it, ...cambios } : it))

  const items_validos = items.filter(it => it.producto_id && it.cantidad > 0 && it.costo_unitario > 0)
  const puedeGuardar = !!proveedorId && !!bodegaId && items_validos.length > 0

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        onSubmit({
          tipo_compra: tipoCompra, proveedor_id: proveedorId, bodega_id: bodegaId,
          numero_factura: numeroFactura || undefined, items: items_validos,
        })
      }}
      className="space-y-4"
    >
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Tipo de compra *</label>
          <select value={tipoCompra} onChange={(e) => setTipoCompra(e.target.value as 'nacional' | 'importacion')} className="input">
            <option value="nacional">Nacional</option>
            <option value="importacion">Importación</option>
          </select>
        </div>
        <div>
          <label className="form-label">N° factura</label>
          <input value={numeroFactura} onChange={(e) => setNumeroFactura(e.target.value)} className="input" />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Proveedor *</label>
          <select value={proveedorId} onChange={(e) => setProveedorId(e.target.value)} required className="input">
            <option value="">Seleccionar...</option>
            {proveedores?.data.data.map(p => <option key={p.id} value={p.id}>{p.razon_social}</option>)}
          </select>
        </div>
        <div>
          <label className="form-label">Bodega destino *</label>
          <select value={bodegaId} onChange={(e) => setBodegaId(e.target.value)} required className="input">
            <option value="">Seleccionar...</option>
            {bodegas?.data.data.map(b => <option key={b.id} value={b.id}>{b.nombre}</option>)}
          </select>
        </div>
      </div>

      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <label className="form-label mb-0">Repuestos</label>
          <button type="button" onClick={() => setItems(prev => [...prev, { producto_id: '', cantidad: 1, costo_unitario: 0 }])} className="btn-ghost text-xs py-1 px-2 flex items-center gap-1">
            <Plus size={12} /> Agregar línea
          </button>
        </div>
        {items.map((item, idx) => (
          <div key={idx} className="flex items-center gap-2">
            <select
              value={item.producto_id}
              onChange={(e) => actualizarItem(idx, { producto_id: e.target.value })}
              className="input flex-1 text-sm"
            >
              <option value="">Producto...</option>
              {productos?.data.data.map(p => <option key={p.id} value={p.id}>{p.descripcion}</option>)}
            </select>
            <input
              type="number" min={1} value={item.cantidad}
              onChange={(e) => actualizarItem(idx, { cantidad: parseInt(e.target.value) || 0 })}
              placeholder="Cant." className="input w-20 text-sm"
            />
            <input
              type="number" min={0} step="0.01" value={item.costo_unitario || ''}
              onChange={(e) => actualizarItem(idx, { costo_unitario: parseFloat(e.target.value) || 0 })}
              placeholder="Costo unit." className="input w-28 text-sm"
            />
            {items.length > 1 && (
              <button type="button" onClick={() => setItems(prev => prev.filter((_, i) => i !== idx))} className="p-2 text-corp-gray hover:text-red-400">
                <Trash2 size={14} />
              </button>
            )}
          </div>
        ))}
      </div>

      {errorMessage && <p className="text-xs" style={{ color: '#EF4444' }}>{errorMessage}</p>}
      <button type="submit" disabled={loading || !puedeGuardar} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {loading ? <><Loader2 size={16} className="animate-spin" /> Registrando...</> : 'Registrar compra'}
      </button>
    </form>
  )
}

export default function Compras() {
  const qc = useQueryClient()
  const [showModal, setShowModal] = useState(false)
  const [page, setPage] = useState(1)

  const { data, isLoading } = useQuery({
    queryKey: ['notas-entrada', page],
    queryFn: () => notasEntradaApi.list({ page, per_page: 50 }),
  })

  const createMutation = useMutation({
    mutationFn: (d: NotaEntradaCreate) => notasEntradaApi.create(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['notas-entrada'] }); setShowModal(false) },
  })

  const notas: NotaEntradaListItem[] = data?.data.data ?? []
  const meta = data?.data.meta

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
            <ShoppingCart size={16} />
            <span>Inventario — compras</span>
          </div>
          <h1 className="page-title">Compras</h1>
          <p className="page-subtitle mt-0.5">{meta?.total ?? 0} notas de entrada registradas</p>
        </div>
        <button onClick={() => setShowModal(true)} className="btn-primary flex items-center gap-2">
          <Plus size={18} /> Nueva compra
        </button>
      </div>

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">N° nota</th>
                <th className="text-left px-5 py-3.5">Proveedor</th>
                <th className="text-left px-5 py-3.5 hidden md:table-cell">Bodega</th>
                <th className="text-left px-5 py-3.5 hidden md:table-cell">Tipo</th>
                <th className="text-right px-5 py-3.5">Líneas</th>
                <th className="text-right px-5 py-3.5">Valor total</th>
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
              {!isLoading && notas.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-16">
                    <div className="empty-state">
                      <div className="empty-state-icon"><ShoppingCart size={32} /></div>
                      <p className="empty-state-text">No se han registrado compras</p>
                    </div>
                  </td>
                </tr>
              )}
              {notas.map((n) => (
                <tr key={n.id} className="hover:bg-white/5 transition-colors">
                  <td className="px-5 py-3.5"><span className="mono text-xs" style={{ color: '#5B6167' }}>{n.numero_nota}</span></td>
                  <td className="px-5 py-3.5 font-medium text-white">{n.proveedor_nombre}</td>
                  <td className="px-5 py-3.5 hidden md:table-cell" style={{ color: '#5B6167' }}>{n.bodega_nombre}</td>
                  <td className="px-5 py-3.5 hidden md:table-cell">
                    <span className="badge badge-info capitalize">{n.tipo_compra}</span>
                  </td>
                  <td className="px-5 py-3.5 text-right" style={{ color: '#5B6167' }}>{n.total_items}</td>
                  <td className="px-5 py-3.5 text-right font-medium text-white">${parseFloat(n.valor_total).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {meta && meta.total_pages > 1 && (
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
        <Modal title="Nueva compra" onClose={() => setShowModal(false)}>
          <NotaEntradaForm
            onSubmit={(d) => createMutation.mutate(d)}
            loading={createMutation.isPending}
            errorMessage={createMutation.isError ? apiErrorMessage(createMutation.error, 'No se pudo registrar la compra') : undefined}
          />
        </Modal>
      )}
    </div>
  )
}
