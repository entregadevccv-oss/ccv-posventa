import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { productosApi, catalogosInventarioApi, type Producto, type ProductoCreate } from '../lib/api'
import { Search, Plus, Loader2, X, AlertTriangle, TrendingUp, Package } from 'lucide-react'
import { aMayusculas } from '../lib/texto'
import { useFormDirty } from '../hooks/useFormDirty'

const FORM_VACIO_PRODUCTO: ProductoCreate = {
  linea_producto_id: '', tipo_producto_id: '', descripcion: '', unidad_medida_id: '',
  precio_venta: 0, precio_compra: undefined, stock_actual: 0, stock_minimo: undefined,
  categoria_id: undefined, marca_id: undefined,
}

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

function ProductoForm({ onSubmit, loading }: { onSubmit: (d: ProductoCreate) => void; loading: boolean }) {
  const [form, setForm] = useState<ProductoCreate>(FORM_VACIO_PRODUCTO)
  const isDirty = useFormDirty(FORM_VACIO_PRODUCTO, form)
  const set = (k: keyof ProductoCreate) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm(f => ({ ...f, [k]: k === 'descripcion' ? aMayusculas(e.target.value) : e.target.value }))
  const setNum = (k: keyof ProductoCreate) => (e: React.ChangeEvent<HTMLInputElement>) => setForm(f => ({ ...f, [k]: parseFloat(e.target.value) || 0 }))

  // WHY: los maestros de Línea/Tipo/Marca/Categoría/Unidad de Medida se
  // administran desde Parametrización — este formulario solo elige entre
  // los ya creados, no permite texto libre (evita duplicados/typos).
  const { data: lineas } = useQuery({ queryKey: ['catalogo-inventario', 'lineas'], queryFn: () => catalogosInventarioApi.lineas.list() })
  const { data: tipos } = useQuery({ queryKey: ['catalogo-inventario', 'tipos'], queryFn: () => catalogosInventarioApi.tipos.list() })
  const { data: marcas } = useQuery({ queryKey: ['catalogo-inventario', 'marcas'], queryFn: () => catalogosInventarioApi.marcas.list() })
  const { data: categorias } = useQuery({ queryKey: ['catalogo-inventario', 'categorias'], queryFn: () => catalogosInventarioApi.categorias.list() })
  const { data: unidadesMedida } = useQuery({ queryKey: ['catalogo-inventario', 'unidades-medida'], queryFn: () => catalogosInventarioApi.unidadesMedida.list() })

  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(form) }} className="space-y-4">
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Línea *</label>
          <select value={form.linea_producto_id} onChange={set('linea_producto_id')} required className="input">
            <option value="">Seleccionar...</option>
            {lineas?.data.data.map(l => <option key={l.id} value={l.id}>{l.nombre}</option>)}
          </select>
        </div>
        <div>
          <label className="form-label">Tipo *</label>
          <select value={form.tipo_producto_id} onChange={set('tipo_producto_id')} required className="input">
            <option value="">Seleccionar...</option>
            {tipos?.data.data.map(t => <option key={t.id} value={t.id}>{t.nombre}</option>)}
          </select>
        </div>
      </div>
      <div>
        <label className="form-label">Descripción *</label>
        <input value={form.descripcion} onChange={set('descripcion')} required className="input" />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Marca</label>
          <select value={form.marca_id ?? ''} onChange={set('marca_id')} className="input">
            <option value="">Sin marca</option>
            {marcas?.data.data.map(m => <option key={m.id} value={m.id}>{m.nombre}</option>)}
          </select>
        </div>
        <div>
          <label className="form-label">Categoría</label>
          <select value={form.categoria_id ?? ''} onChange={set('categoria_id')} className="input">
            <option value="">Sin categoría</option>
            {categorias?.data.data.map(c => <option key={c.id} value={c.id}>{c.nombre}</option>)}
          </select>
        </div>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Unidad medida *</label>
          <select value={form.unidad_medida_id} onChange={set('unidad_medida_id')} required className="input">
            <option value="">Seleccionar...</option>
            {unidadesMedida?.data.data.map(u => <option key={u.id} value={u.id}>{u.nombre}</option>)}
          </select>
        </div>
        <div>
          <label className="form-label">Precio venta *</label>
          <input type="number" value={form.precio_venta} onChange={setNum('precio_venta')} required min={0} step="0.01" className="input" />
        </div>
      </div>
      <div className="grid grid-cols-3 gap-4">
        <div>
          <label className="form-label">Precio compra</label>
          <input type="number" value={form.precio_compra ?? ''} onChange={(e) => setForm(f => ({ ...f, precio_compra: parseFloat(e.target.value) || undefined }))} min={0} step="0.01" className="input" />
        </div>
        <div>
          <label className="form-label">Stock inicial</label>
          <input type="number" value={form.stock_actual} onChange={(e) => setForm(f => ({ ...f, stock_actual: parseInt(e.target.value) || 0 }))} min={0} className="input" />
        </div>
        <div>
          <label className="form-label">Stock mínimo</label>
          <input type="number" value={form.stock_minimo ?? ''} onChange={(e) => setForm(f => ({ ...f, stock_minimo: parseInt(e.target.value) || undefined }))} min={0} className="input" />
        </div>
      </div>
      <button type="submit" disabled={loading || !isDirty} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {loading ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Guardar producto'}
      </button>
    </form>
  )
}

function StockModal({ producto, onClose }: { producto: Producto; onClose: () => void }) {
  const qc = useQueryClient()
  const [tipo, setTipo] = useState<'entrada' | 'salida' | 'ajuste'>('entrada')
  const [cantidad, setCantidad] = useState(1)
  const [motivo, setMotivo] = useState('')

  const mutation = useMutation({
    mutationFn: () => productosApi.updateStock(producto.id, cantidad, tipo, motivo),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['productos'] }); onClose() },
  })

  return (
    <div className="space-y-4">
      <p className="text-sm" style={{ color: '#5B6167' }}>
        Stock actual: <strong className="text-white">{producto.stock_actual} {producto.unidad_medida}</strong>
      </p>
      <div>
        <label className="form-label">Tipo de movimiento</label>
        <div className="flex gap-2">
          {(['entrada', 'salida', 'ajuste'] as const).map(t => (
            <button key={t} type="button" onClick={() => setTipo(t)}
              className={`flex-1 py-2.5 text-sm rounded-lg border font-medium capitalize transition-colors ${
                tipo === t
                  ? 'bg-corp-accent text-white border-corp-accent'
                  : 'border-white/20 text-corp-gray hover:border-white/40 hover:text-white'
              }`}>
              {t}
            </button>
          ))}
        </div>
      </div>
      <div>
        <label className="form-label">Cantidad</label>
        <input type="number" value={cantidad} onChange={(e) => setCantidad(parseInt(e.target.value) || 1)} min={1} className="input" />
      </div>
      <div>
        <label className="form-label">Motivo</label>
        <input value={motivo} onChange={(e) => setMotivo(e.target.value)} placeholder="Opcional" className="input" />
      </div>
      <button onClick={() => mutation.mutate()} disabled={mutation.isPending} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {mutation.isPending ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Registrar movimiento'}
      </button>
    </div>
  )
}

export default function Inventario() {
  const qc = useQueryClient()
  const [search, setSearch] = useState('')
  const [showModal, setShowModal] = useState(false)
  const [stockProducto, setStockProducto] = useState<Producto | null>(null)
  const [soloBajoStock, setSoloBajoStock] = useState(false)

  const { data, isLoading } = useQuery({
    queryKey: ['productos', search, soloBajoStock],
    queryFn: () => search.length >= 2
      ? productosApi.search(search)
      : soloBajoStock
        ? productosApi.bajoStock()
        : productosApi.list(),
  })

  const createMutation = useMutation({
    mutationFn: (d: ProductoCreate) => productosApi.create(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['productos'] }); setShowModal(false) },
  })

  const productos: Producto[] = data?.data.data ?? []

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
            <Package size={16} />
            <span>Control de inventario</span>
          </div>
          <h1 className="page-title">Inventario</h1>
          <p className="page-subtitle mt-0.5">{data?.data.meta.total ?? 0} productos</p>
        </div>
        <button onClick={() => setShowModal(true)} className="btn-primary flex items-center gap-2">
          <Plus size={18} /> Nuevo producto
        </button>
      </div>

      <div className="flex gap-3">
        <div className="relative flex-1 max-w-md">
          <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2" style={{ color: '#5B6167' }} />
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Buscar productos..." className="input pl-10 w-full" />
        </div>
        <button
          onClick={() => setSoloBajoStock(v => !v)}
          className={`flex items-center gap-2 px-4 py-2 rounded-lg border text-sm font-medium transition-colors ${
            soloBajoStock
              ? 'bg-corp-warning text-white border-corp-warning'
              : 'border-white/20 hover:border-corp-warning'
          }`}
          style={!soloBajoStock ? { color: '#5B6167' } : undefined}
        >
          <AlertTriangle size={16} /> Bajo stock
        </button>
      </div>

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">Descripción</th>
                <th className="text-left px-5 py-3.5 hidden md:table-cell">Categoría</th>
                <th className="text-right px-5 py-3.5">Precio</th>
                <th className="text-right px-5 py-3.5">Stock</th>
                <th className="text-right px-5 py-3.5">Movimiento</th>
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
              {!isLoading && productos.length === 0 && (
                <tr>
                  <td colSpan={5} className="text-center py-12" style={{ color: '#5B6167' }}>Sin productos</td>
                </tr>
              )}
              {productos.map((p) => (
                <tr
                  key={p.id}
                  className="hover:bg-white/5 transition-colors"
                  style={p.necesita_reabastecimiento ? { background: 'rgba(245,158,11,0.05)' } : undefined}
                >
                  <td className="px-5 py-3.5">
                    <p className="font-medium text-white">{p.descripcion}</p>
                    <p className="text-xs mt-0.5" style={{ color: '#5B6167' }}>{p.tipo_producto} · {p.unidad_medida}</p>
                  </td>
                  <td className="px-5 py-3.5 hidden md:table-cell">
                    {p.categoria && <span className="badge badge-neutral">{p.categoria}</span>}
                    {p.marca && <span className="ml-1 text-xs" style={{ color: '#5B6167' }}>{p.marca}</span>}
                  </td>
                  <td className="px-5 py-3.5 text-right font-medium text-white">${parseFloat(p.precio_venta).toLocaleString()}</td>
                  <td className="px-5 py-3.5 text-right">
                    <span className={`font-bold ${p.necesita_reabastecimiento ? 'text-corp-warning' : 'text-white'}`}>{p.stock_actual}</span>
                    {p.stock_minimo && <span className="text-xs ml-1" style={{ color: '#5B6167' }}>/ mín {p.stock_minimo}</span>}
                    {p.necesita_reabastecimiento && <AlertTriangle size={12} className="inline ml-1 text-corp-warning" />}
                  </td>
                  <td className="px-5 py-3.5 text-right">
                    <button
                      onClick={() => setStockProducto(p)}
                      title="Registrar movimiento"
                      className="p-2 rounded-lg transition-colors hover:bg-emerald-500/10"
                      style={{ color: '#5B6167' }}
                      onMouseEnter={e => (e.currentTarget.style.color = '#10b981')}
                      onMouseLeave={e => (e.currentTarget.style.color = '#5B6167')}
                    >
                      <TrendingUp size={16} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {showModal && (
        <Modal title="Nuevo producto" onClose={() => setShowModal(false)}>
          <ProductoForm onSubmit={(d) => createMutation.mutate(d)} loading={createMutation.isPending} />
        </Modal>
      )}
      {stockProducto && (
        <Modal title={`Movimiento — ${stockProducto.descripcion}`} onClose={() => setStockProducto(null)}>
          <StockModal producto={stockProducto} onClose={() => setStockProducto(null)} />
        </Modal>
      )}
    </div>
  )
}
