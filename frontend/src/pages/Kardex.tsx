import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { kardexApi, bodegasApi, productosApi, apiErrorMessage, type KardexProductoGrupo } from '../lib/api'
import { BookOpen, Loader2, ChevronDown, ChevronRight as ChevronRightIcon } from 'lucide-react'

const MESES = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']

function GrupoProducto({ grupo }: { grupo: KardexProductoGrupo }) {
  const [abierto, setAbierto] = useState(false)

  return (
    <div className="rounded-lg overflow-hidden" style={{ border: '1px solid rgba(120,125,130,0.12)' }}>
      <button
        onClick={() => setAbierto(v => !v)}
        className="w-full flex items-center justify-between px-4 py-3 text-left hover:bg-white/5 transition-colors"
      >
        <div className="flex items-center gap-2">
          {abierto ? <ChevronDown size={16} /> : <ChevronRightIcon size={16} />}
          <span className="font-medium text-white">{grupo.producto_descripcion}</span>
        </div>
        <div className="flex items-center gap-4 text-xs" style={{ color: '#5B6167' }}>
          <span>Entradas: <strong className="text-white">{grupo.total_entradas}</strong></span>
          <span>Salidas: <strong className="text-white">{grupo.total_salidas}</strong></span>
          <span>Saldo: <strong className="text-white">{grupo.saldo_final}</strong></span>
          <span>Valor: <strong className="text-white">${parseFloat(grupo.valor_total).toLocaleString()}</strong></span>
        </div>
      </button>

      {abierto && (
        <div className="px-4 pb-4 space-y-3">
          {grupo.subtotales_mensuales.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {grupo.subtotales_mensuales.map(s => (
                <span key={`${s.anio}-${s.mes}`} className="badge badge-neutral text-xs">
                  {MESES[s.mes - 1]} {s.anio}: +{s.total_entradas} / -{s.total_salidas} (saldo {s.saldo_final_mes})
                </span>
              ))}
            </div>
          )}
          <div className="overflow-x-auto">
            <table className="table-dark w-full text-xs">
              <thead>
                <tr>
                  <th className="text-left px-3 py-2">Fecha</th>
                  <th className="text-left px-3 py-2">Movimiento</th>
                  <th className="text-right px-3 py-2">Cantidad</th>
                  <th className="text-right px-3 py-2">Costo unit.</th>
                  <th className="text-right px-3 py-2">Saldo</th>
                </tr>
              </thead>
              <tbody>
                {grupo.movimientos.map(m => (
                  <tr key={m.id}>
                    <td className="px-3 py-1.5" style={{ color: '#5B6167' }}>{new Date(m.fecha).toLocaleDateString('es-CO')}</td>
                    <td className="px-3 py-1.5">
                      <span className={`badge ${m.tipo === 'entrada' ? 'badge-success' : 'badge-danger'} text-xs`}>{m.subtipo.replace(/_/g, ' ')}</span>
                    </td>
                    <td className="px-3 py-1.5 text-right text-white">{m.tipo === 'entrada' ? '+' : '-'}{m.cantidad}</td>
                    <td className="px-3 py-1.5 text-right" style={{ color: '#5B6167' }}>{m.costo_unitario ? `$${parseFloat(m.costo_unitario).toLocaleString()}` : '—'}</td>
                    <td className="px-3 py-1.5 text-right text-white">{m.saldo_posterior}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

export default function Kardex() {
  const [bodegaId, setBodegaId] = useState('')
  const [productoId, setProductoId] = useState('')
  const [desde, setDesde] = useState('')
  const [hasta, setHasta] = useState('')

  const { data: bodegas } = useQuery({ queryKey: ['bodegas-select'], queryFn: () => bodegasApi.list({ per_page: 100 }) })
  const { data: productos } = useQuery({ queryKey: ['productos-select-kardex'], queryFn: () => productosApi.list({ per_page: 100 }) })

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['kardex', bodegaId, productoId, desde, hasta],
    queryFn: () => kardexApi.reporte({
      bodega_id: bodegaId,
      producto_id: productoId || undefined,
      desde: desde || undefined,
      hasta: hasta || undefined,
    }),
    enabled: !!bodegaId,
  })

  const reporte = data?.data.data

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
          <BookOpen size={16} />
          <span>Inventario — Kardex</span>
        </div>
        <h1 className="page-title">Kardex</h1>
        <p className="page-subtitle mt-0.5">Historial de movimientos de stock por bodega</p>
      </div>

      <div className="card p-4 grid grid-cols-1 sm:grid-cols-4 gap-3">
        <div>
          <label className="form-label">Bodega *</label>
          <select value={bodegaId} onChange={(e) => setBodegaId(e.target.value)} className="input">
            <option value="">Seleccionar...</option>
            {bodegas?.data.data.map(b => <option key={b.id} value={b.id}>{b.nombre}</option>)}
          </select>
        </div>
        <div>
          <label className="form-label">Producto</label>
          <select value={productoId} onChange={(e) => setProductoId(e.target.value)} className="input">
            <option value="">Todos</option>
            {productos?.data.data.map(p => <option key={p.id} value={p.id}>{p.descripcion}</option>)}
          </select>
        </div>
        <div>
          <label className="form-label">Desde</label>
          <input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} className="input" />
        </div>
        <div>
          <label className="form-label">Hasta</label>
          <input type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} className="input" />
        </div>
      </div>

      {!bodegaId && (
        <div className="empty-state py-12">
          <div className="empty-state-icon"><BookOpen size={32} /></div>
          <p className="empty-state-text">Selecciona una bodega para ver su Kardex</p>
        </div>
      )}

      {isLoading && bodegaId && (
        <div className="text-center py-12" style={{ color: '#5B6167' }}>
          <Loader2 className="animate-spin inline mr-2" size={18} />Cargando...
        </div>
      )}

      {isError && (
        <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(error, 'No se pudo cargar el Kardex')}</p>
      )}

      {reporte && reporte.productos.length === 0 && (
        <div className="empty-state py-12">
          <div className="empty-state-icon"><BookOpen size={32} /></div>
          <p className="empty-state-text">Sin movimientos para los filtros seleccionados</p>
        </div>
      )}

      {reporte && reporte.productos.length > 0 && (
        <div className="space-y-2">
          {reporte.productos.map(g => <GrupoProducto key={g.producto_id} grupo={g} />)}
        </div>
      )}
    </div>
  )
}
