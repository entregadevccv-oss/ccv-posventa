import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  paquetesApi, catalogoItemsApi, vehiculoModelosApi, configuracionPreciosApi, productosApi, apiErrorMessage,
  type PaqueteServicio, type PaqueteServicioListItem, type CatalogoItem, type VehiculoModelo, type LineaCalculada, type Producto,
} from '../lib/api'
import { useAuth } from '../contexts/AuthContext'
import { ConfirmDescartar } from '../components/ConfirmDescartar'
import { Boxes, Plus, Loader2, X, Search, Trash2, Copy, CheckCircle2, Archive, Settings, ChevronRight, Link2, Link2Off } from 'lucide-react'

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

function estadoBadge(estado: string) {
  const map: Record<string, string> = { borrador: 'badge-neutral', activo: 'badge-success', archivado: 'badge-warning' }
  return map[estado] ?? 'badge-neutral'
}

function tipoLabel(tipo: string) {
  const map: Record<string, string> = { repuesto: 'Repuesto', mano_de_obra: 'Mano de obra', consumible: 'Consumible' }
  return map[tipo] ?? tipo
}

function categoriaMoLabel(categoria?: string) {
  const map: Record<string, string> = { mecanica: 'Mecánica', latoneria_y_pintura: 'Latonería y pintura', electrica: 'Eléctrica' }
  return categoria ? (map[categoria] ?? categoria) : null
}

function NuevoPaqueteForm({ onSubmit, loading }: { onSubmit: (nombre: string) => void; loading: boolean }) {
  const [nombre, setNombre] = useState('')
  return (
    <form onSubmit={(e) => { e.preventDefault(); if (nombre.trim()) onSubmit(nombre.trim()) }} className="space-y-4">
      <div>
        <label className="form-label">Nombre *</label>
        <input value={nombre} onChange={(e) => setNombre(e.target.value)} required placeholder='Ej. "Cambio de Aceite"' className="input" autoFocus />
      </div>
      <button type="submit" disabled={loading || !nombre.trim()} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {loading ? <><Loader2 size={16} className="animate-spin" /> Creando...</> : 'Crear paquete'}
      </button>
    </form>
  )
}

function ConfiguracionModal({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient()
  const { data } = useQuery({ queryKey: ['configuracion-precios'], queryFn: () => configuracionPreciosApi.get() })
  const config = data?.data.data
  const [mecanica, setMecanica] = useState('')
  const [latoneria, setLatoneria] = useState('')
  const [electrica, setElectrica] = useState('')
  const [iva, setIva] = useState('')

  const mutation = useMutation({
    mutationFn: () => configuracionPreciosApi.update({
      tarifa_hora_mecanica: mecanica ? parseFloat(mecanica) : undefined,
      tarifa_hora_latoneria_y_pintura: latoneria ? parseFloat(latoneria) : undefined,
      tarifa_hora_electrica: electrica ? parseFloat(electrica) : undefined,
      iva_pct: iva ? parseFloat(iva) / 100 : undefined,
    }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['configuracion-precios'] }); qc.invalidateQueries({ queryKey: ['paquete-totales'] }); onClose() },
  })

  if (!config) return <div className="py-8 text-center"><Loader2 className="animate-spin inline" size={20} /></div>

  return (
    <div className="space-y-4">
      <p className="text-sm" style={{ color: '#5B6167' }}>
        Cambiar estos valores recalcula en vivo el precio de todos los paquetes. La mano de obra
        tiene tarifa independiente por especialidad, ya que el costo por hora difiere entre ellas.
      </p>
      <div>
        <label className="form-label">Tarifa Mecánica (COP/hora)</label>
        <input type="number" placeholder={config.tarifa_hora_mecanica} value={mecanica} onChange={(e) => setMecanica(e.target.value)} min={0} className="input" />
      </div>
      <div>
        <label className="form-label">Tarifa Latonería y Pintura (COP/hora)</label>
        <input type="number" placeholder={config.tarifa_hora_latoneria_y_pintura} value={latoneria} onChange={(e) => setLatoneria(e.target.value)} min={0} className="input" />
      </div>
      <div>
        <label className="form-label">Tarifa Eléctrica (COP/hora)</label>
        <input type="number" placeholder={config.tarifa_hora_electrica} value={electrica} onChange={(e) => setElectrica(e.target.value)} min={0} className="input" />
      </div>
      <div>
        <label className="form-label">IVA (%)</label>
        <input type="number" placeholder={(parseFloat(config.iva_pct) * 100).toString()} value={iva} onChange={(e) => setIva(e.target.value)} min={0} max={100} step="0.1" className="input" />
      </div>
      <button onClick={() => mutation.mutate()} disabled={mutation.isPending || (!mecanica && !latoneria && !electrica && !iva)} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {mutation.isPending ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Aplicar cambios globales'}
      </button>
    </div>
  )
}

// WHY: catalogo_items (este módulo) y productos (inventario real con stock,
//      M3) son catálogos independientes — sin este vínculo, "aplicar
//      paquete a orden" no puede chequear ni reservar stock del repuesto.
function VincularProductoCell({ linea, onVinculado }: { linea: LineaCalculada; onVinculado: () => void }) {
  const [buscando, setBuscando] = useState(false)
  const [q, setQ] = useState('')
  const { data } = useQuery({
    queryKey: ['productos-buscar', q],
    queryFn: () => productosApi.search(q),
    enabled: q.length >= 2,
  })
  const vincularMutation = useMutation({
    mutationFn: (productoId: string | null) => catalogoItemsApi.vincularProducto(linea.catalogo_item_id, productoId),
    onSuccess: () => { onVinculado(); setBuscando(false); setQ('') },
  })

  if (linea.tipo === 'mano_de_obra') {
    return <span className="text-xs" style={{ color: '#6B7280' }}>—</span>
  }

  if (linea.producto_id) {
    return (
      <button
        onClick={() => vincularMutation.mutate(null)}
        disabled={vincularMutation.isPending}
        title="Desvincular del inventario"
        className="text-xs px-2 py-0.5 rounded-full border border-emerald-500 text-emerald-400 flex items-center gap-1"
      >
        <Link2 size={11} /> Vinculado
      </button>
    )
  }

  if (!buscando) {
    return (
      <button
        onClick={() => setBuscando(true)}
        title="Vincular a un producto de inventario para poder chequear/reservar stock"
        className="text-xs px-2 py-0.5 rounded-full border border-amber-500 text-amber-400 flex items-center gap-1"
      >
        <Link2Off size={11} /> Vincular
      </button>
    )
  }

  const resultados: Producto[] = data?.data.data ?? []
  return (
    <div className="relative">
      <input
        autoFocus
        value={q}
        onChange={(e) => setQ(e.target.value)}
        onBlur={() => setTimeout(() => setBuscando(false), 150)}
        placeholder="Buscar producto..."
        className="input py-1 px-2 text-xs w-40"
      />
      {q.length >= 2 && (
        <div className="absolute z-10 mt-1 w-56 max-h-40 overflow-y-auto rounded-lg" style={{ background: '#FFFFFF', border: '1px solid rgba(120,125,130,0.2)' }}>
          {resultados.length === 0 && <p className="text-xs p-2" style={{ color: '#6B7280' }}>Sin resultados</p>}
          {resultados.map(p => (
            <button
              key={p.id}
              onMouseDown={() => vincularMutation.mutate(p.id)}
              className="w-full text-left text-xs px-2 py-1.5 hover:bg-white/5 text-white truncate"
            >
              {p.descripcion} <span style={{ color: '#6B7280' }}>({p.stock_disponible} disp.)</span>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

function PaqueteBuilder({ paquete, onDeleted }: { paquete: PaqueteServicio; onDeleted: () => void }) {
  const qc = useQueryClient()
  const { isAdmin } = useAuth()
  const [busqueda, setBusqueda] = useState('')
  const [filtroTipo, setFiltroTipo] = useState('')
  const [modeloSeleccionado, setModeloSeleccionado] = useState('')
  const [pendingDelete, setPendingDelete] = useState(false)

  const { data: totalesData, isLoading: loadingTotales } = useQuery({
    queryKey: ['paquete-totales', paquete.id],
    queryFn: () => paquetesApi.totales(paquete.id),
  })
  const { data: catalogoData } = useQuery({
    queryKey: ['catalogo-items', busqueda, filtroTipo],
    queryFn: () => catalogoItemsApi.search({ q: busqueda || undefined, tipo: filtroTipo || undefined }),
    enabled: busqueda.length >= 2,
  })
  const { data: modelosData } = useQuery({ queryKey: ['vehiculo-modelos'], queryFn: () => vehiculoModelosApi.list() })

  const invalidar = () => {
    qc.invalidateQueries({ queryKey: ['paquete-totales', paquete.id] })
    qc.invalidateQueries({ queryKey: ['paquetes'] })
  }

  const agregarMutation = useMutation({
    mutationFn: (item: CatalogoItem) => paquetesApi.agregarComponente(paquete.id, { catalogo_item_id: item.id, cantidad: 1 }),
    onSuccess: () => { invalidar(); setBusqueda('') },
  })
  const cantidadMutation = useMutation({
    mutationFn: ({ componenteId, cantidad }: { componenteId: string; cantidad: number }) =>
      paquetesApi.actualizarComponente(componenteId, { cantidad }),
    onSuccess: invalidar,
  })
  const ivaOverrideMutation = useMutation({
    mutationFn: ({ componenteId, valor }: { componenteId: string; valor: boolean | null }) =>
      paquetesApi.actualizarComponente(componenteId, { afecta_iva_override: valor }),
    onSuccess: invalidar,
  })
  const quitarMutation = useMutation({
    mutationFn: (componenteId: string) => paquetesApi.quitarComponente(componenteId),
    onSuccess: invalidar,
  })
  const ajustarModeloMutation = useMutation({
    mutationFn: (modeloId: string) => paquetesApi.ajustarModelo(paquete.id, modeloId),
    onSuccess: () => { invalidar(); qc.invalidateQueries({ queryKey: ['paquete', paquete.id] }) },
  })
  const clonarMutation = useMutation({ mutationFn: () => paquetesApi.clonar(paquete.id), onSuccess: invalidar })
  const activarMutation = useMutation({
    mutationFn: () => paquetesApi.activar(paquete.id),
    onSuccess: invalidar,
    onError: (e: unknown) => setError(apiErrorMessage(e, 'No se pudo activar')),
  })
  const archivarMutation = useMutation({ mutationFn: () => paquetesApi.archivar(paquete.id), onSuccess: invalidar })
  const deleteMutation = useMutation({
    mutationFn: () => paquetesApi.delete(paquete.id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['paquetes'] }); onDeleted() },
  })
  const [error, setError] = useState('')

  const totales = totalesData?.data.data
  const modelos: VehiculoModelo[] = modelosData?.data.data ?? []
  const resultadosCatalogo: CatalogoItem[] = catalogoData?.data.data ?? []

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2 flex-wrap">
        {paquete.estado === 'borrador' && (
          <button onClick={() => activarMutation.mutate()} disabled={activarMutation.isPending} className="btn-primary text-xs py-1.5 px-3 flex items-center gap-1">
            <CheckCircle2 size={14} /> Activar
          </button>
        )}
        {paquete.estado !== 'archivado' && (
          <button onClick={() => archivarMutation.mutate()} disabled={archivarMutation.isPending} className="btn-ghost text-xs py-1.5 px-3 flex items-center gap-1">
            <Archive size={14} /> Archivar
          </button>
        )}
        <button onClick={() => clonarMutation.mutate()} disabled={clonarMutation.isPending} className="btn-ghost text-xs py-1.5 px-3 flex items-center gap-1">
          <Copy size={14} /> Clonar
        </button>
        {isAdmin && (
          <button onClick={() => setPendingDelete(true)} disabled={deleteMutation.isPending} className="btn-ghost text-xs py-1.5 px-3 flex items-center gap-1" style={{ color: '#EF4444' }}>
            <Trash2 size={14} /> Eliminar
          </button>
        )}
      </div>
      {error && <p className="text-xs" style={{ color: '#EF4444' }}>{error}</p>}
      {pendingDelete && (
        <ConfirmDescartar
          onSeguir={() => setPendingDelete(false)}
          onConfirm={() => { setPendingDelete(false); deleteMutation.mutate() }}
        />
      )}

      {/* Aplicabilidad por modelo */}
      <div>
        <p className="text-xs mb-1.5" style={{ color: '#5B6167' }}>Aplicabilidad por modelo</p>
        {paquete.modelos_aplicables.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mb-2">
            {paquete.modelos_aplicables.map(m => (
              <span key={m.id} className="badge badge-info">{m.nombre}{m.litros_aceite_default ? ` — ${m.litros_aceite_default}L` : ''}</span>
            ))}
          </div>
        )}
        <div className="flex gap-2">
          <select value={modeloSeleccionado} onChange={(e) => setModeloSeleccionado(e.target.value)} className="input flex-1 text-sm">
            <option value="">Fijar aplicabilidad a un modelo...</option>
            {modelos.map(m => <option key={m.id} value={m.id}>{m.nombre}{m.litros_aceite_default ? ` (${m.litros_aceite_default}L)` : ''}</option>)}
          </select>
          <button
            onClick={() => modeloSeleccionado && ajustarModeloMutation.mutate(modeloSeleccionado)}
            disabled={!modeloSeleccionado || ajustarModeloMutation.isPending}
            className="btn-ghost text-xs px-3"
          >
            {ajustarModeloMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : 'Ajustar'}
          </button>
        </div>
      </div>

      {/* Explorador de catálogo */}
      <div>
        <p className="text-xs mb-1.5" style={{ color: '#5B6167' }}>Agregar del catálogo</p>
        <div className="flex gap-2 mb-2">
          <div className="relative flex-1">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: '#5B6167' }} />
            <input value={busqueda} onChange={(e) => setBusqueda(e.target.value)} placeholder="Buscar por descripción o código (mín. 2 letras)..." className="input pl-9 text-sm w-full" />
          </div>
          <select value={filtroTipo} onChange={(e) => setFiltroTipo(e.target.value)} className="input text-sm w-40">
            <option value="">Todos los tipos</option>
            <option value="repuesto">Repuesto</option>
            <option value="mano_de_obra">Mano de obra</option>
            <option value="consumible">Consumible</option>
          </select>
        </div>
        {busqueda.length >= 2 && (
          <div className="max-h-48 overflow-y-auto space-y-1 rounded-lg" style={{ border: '1px solid rgba(120,125,130,0.15)' }}>
            {resultadosCatalogo.length === 0 && (
              <p className="text-xs p-3" style={{ color: '#6B7280' }}>Sin resultados</p>
            )}
            {resultadosCatalogo.map(item => (
              <div key={item.id} className="flex items-center justify-between px-3 py-2 text-sm hover:bg-white/5">
                <div className="min-w-0">
                  <p className="text-white truncate">{item.descripcion}</p>
                  <p className="text-xs" style={{ color: '#6B7280' }}>
                    {tipoLabel(item.tipo)}{categoriaMoLabel(item.categoria_mo) ? ` (${categoriaMoLabel(item.categoria_mo)})` : ''} · {item.codigo_proveedor ?? 's/c'} · ${parseFloat(item.precio_unitario).toLocaleString()}
                    {item.precio_invalido && <span style={{ color: '#EF4444' }}> · precio inválido</span>}
                  </p>
                </div>
                <button
                  onClick={() => agregarMutation.mutate(item)}
                  disabled={item.precio_invalido || agregarMutation.isPending}
                  title={item.precio_invalido ? 'Precio inválido — corríjalo en el catálogo antes de usarlo' : 'Agregar'}
                  className="btn-ghost text-xs px-2 py-1 shrink-0 ml-2 disabled:opacity-30"
                >
                  <Plus size={14} />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Canvas de líneas */}
      <div>
        <p className="text-xs mb-1.5" style={{ color: '#5B6167' }}>Líneas del paquete</p>
        {loadingTotales && <Loader2 className="animate-spin" size={16} style={{ color: '#5B6167' }} />}
        {totales && totales.lineas.length === 0 && (
          <p className="text-sm" style={{ color: '#6B7280' }}>Sin líneas — agregue del catálogo arriba</p>
        )}
        {totales && totales.lineas.length > 0 && (
          <div className="overflow-x-auto rounded-lg" style={{ border: '1px solid rgba(120,125,130,0.15)' }}>
            <table className="table-dark w-full text-sm">
              <thead>
                <tr>
                  <th className="text-left px-3 py-2">Descripción</th>
                  <th className="text-left px-3 py-2 hidden md:table-cell">Código</th>
                  <th className="text-right px-3 py-2">Cant</th>
                  <th className="text-left px-3 py-2 hidden sm:table-cell">Unidad</th>
                  <th className="text-right px-3 py-2">P.Unit</th>
                  <th className="text-center px-3 py-2">IVA</th>
                  <th className="text-right px-3 py-2">Total</th>
                  <th className="text-center px-3 py-2">Inventario</th>
                  <th className="px-2 py-2"></th>
                </tr>
              </thead>
              <tbody>
                {totales.lineas.map(linea => (
                  <tr key={linea.componente_id} className="hover:bg-white/5">
                    <td className="px-3 py-2 text-white">{linea.descripcion}</td>
                    <td className="px-3 py-2 hidden md:table-cell" style={{ color: '#5B6167' }}>{linea.codigo_proveedor ?? '—'}</td>
                    <td className="px-3 py-2 text-right">
                      <input
                        type="number" min={0.01} step="0.01" defaultValue={linea.cantidad}
                        onBlur={(e) => {
                          const val = parseFloat(e.target.value)
                          if (val > 0 && val !== parseFloat(linea.cantidad)) {
                            cantidadMutation.mutate({ componenteId: linea.componente_id, cantidad: val })
                          }
                        }}
                        className="input py-1 px-2 w-20 text-right text-sm"
                      />
                    </td>
                    <td className="px-3 py-2 hidden sm:table-cell" style={{ color: '#5B6167' }}>{linea.unidad}</td>
                    <td className="px-3 py-2 text-right text-white">${parseFloat(linea.precio_unit).toLocaleString()}</td>
                    <td className="px-3 py-2 text-center">
                      <button
                        onClick={() => ivaOverrideMutation.mutate({ componenteId: linea.componente_id, valor: !linea.aplica_iva })}
                        title="Forzar IVA sí/no en esta línea"
                        className={`text-xs px-2 py-0.5 rounded-full border ${linea.aplica_iva ? 'border-emerald-500 text-emerald-400' : 'border-white/20'}`}
                        style={!linea.aplica_iva ? { color: '#5B6167' } : undefined}
                      >
                        {linea.aplica_iva ? 'Sí' : 'No'}
                      </button>
                    </td>
                    <td className="px-3 py-2 text-right font-medium text-white">${parseFloat(linea.total_linea).toLocaleString()}</td>
                    <td className="px-3 py-2 text-center">
                      <VincularProductoCell linea={linea} onVinculado={invalidar} />
                    </td>
                    <td className="px-2 py-2">
                      <button onClick={() => quitarMutation.mutate(linea.componente_id)} className="p-1 rounded hover:bg-red-500/10" style={{ color: '#5B6167' }}>
                        <Trash2 size={14} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Panel de totales en vivo */}
      {totales && (
        <div className="pt-3 space-y-1.5 text-sm" style={{ borderTop: '1px solid rgba(120,125,130,0.15)' }}>
          <div className="flex justify-between" style={{ color: '#5B6167' }}><span>Subtotal</span><span>${parseFloat(totales.subtotal).toLocaleString()}</span></div>
          {parseFloat(totales.descuento) > 0 && (
            <div className="flex justify-between" style={{ color: '#5B6167' }}><span>Descuento</span><span>-${parseFloat(totales.descuento).toLocaleString()}</span></div>
          )}
          <div className="flex justify-between" style={{ color: '#5B6167' }}><span>IVA</span><span>${parseFloat(totales.iva_total).toLocaleString()}</span></div>
          <div className="flex justify-between font-bold text-white text-base pt-2" style={{ borderTop: '1px solid rgba(120,125,130,0.3)' }}><span>Total</span><span>${parseFloat(totales.total).toLocaleString()}</span></div>
        </div>
      )}
    </div>
  )
}

export default function Paquetes() {
  const { isAdmin } = useAuth()
  const [showModal, setShowModal] = useState(false)
  const [showConfig, setShowConfig] = useState(false)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [filtroEstado, setFiltroEstado] = useState('')
  const qc = useQueryClient()

  const { data, isLoading } = useQuery({
    queryKey: ['paquetes', filtroEstado],
    queryFn: () => paquetesApi.list({ estado: filtroEstado || undefined }),
  })
  const { data: paqueteDetalle } = useQuery({
    queryKey: ['paquete', selectedId],
    queryFn: () => paquetesApi.get(selectedId!),
    enabled: !!selectedId,
  })

  const createMutation = useMutation({
    mutationFn: (nombre: string) => paquetesApi.create({ nombre }),
    onSuccess: (res) => { qc.invalidateQueries({ queryKey: ['paquetes'] }); setShowModal(false); setSelectedId(res.data.data!.id) },
  })

  const paquetes: PaqueteServicioListItem[] = data?.data.data ?? []

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
            <Boxes size={16} />
            <span>Constructor de servicios</span>
          </div>
          <h1 className="page-title">Paquetes de Servicio</h1>
          <p className="page-subtitle mt-0.5">{data?.data.meta.total ?? 0} paquetes</p>
        </div>
        <div className="flex gap-2">
          {isAdmin && (
            <button onClick={() => setShowConfig(true)} className="btn-ghost flex items-center gap-2" title="Configuración global">
              <Settings size={18} />
            </button>
          )}
          <button onClick={() => setShowModal(true)} className="btn-primary flex items-center gap-2">
            <Plus size={18} /> Nuevo paquete
          </button>
        </div>
      </div>

      <div className="flex gap-2 flex-wrap">
        {['', 'borrador', 'activo', 'archivado'].map(e => (
          <button
            key={e}
            onClick={() => setFiltroEstado(e)}
            className="text-xs px-4 py-2 rounded-full font-medium border transition-colors"
            style={filtroEstado === e
              ? { background: '#3B82F6', color: '#ffffff', borderColor: '#3B82F6' }
              : { color: '#5B6167', borderColor: 'rgba(120,125,130,0.3)', background: 'transparent' }}
          >
            {e === '' ? 'Todos' : e}
          </button>
        ))}
      </div>

      <div className="space-y-3">
        {isLoading && (
          <div className="text-center py-12" style={{ color: '#5B6167' }}>
            <Loader2 className="animate-spin inline mr-2" size={18} />Cargando...
          </div>
        )}
        {!isLoading && paquetes.length === 0 && (
          <div className="empty-state py-12">
            <Boxes className="empty-state-icon" size={40} />
            <p className="empty-state-text">No hay paquetes de servicio</p>
          </div>
        )}
        {paquetes.map((p) => (
          <div key={p.id} className="card overflow-hidden">
            <button
              className="w-full px-5 py-4 text-left transition-colors flex items-center gap-4"
              style={{ background: 'transparent' }}
              onMouseEnter={e => (e.currentTarget.style.background = 'rgba(255,255,255,0.03)')}
              onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
              onClick={() => setSelectedId(selectedId === p.id ? null : p.id)}
            >
              <ChevronRight size={16} className="shrink-0 transition-transform" style={{ color: '#5B6167', transform: selectedId === p.id ? 'rotate(90deg)' : 'none' }} />
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-3">
                  <span className="mono text-sm font-bold" style={{ color: '#3B82F6' }}>{p.codigo}</span>
                  <span className={`badge ${estadoBadge(p.estado)}`}>{p.estado}</span>
                  <span className="text-xs" style={{ color: '#6B7280' }}>v{p.version}</span>
                </div>
                <p className="text-sm mt-0.5 truncate text-white">{p.nombre}</p>
              </div>
              <p className="text-xs shrink-0" style={{ color: '#6B7280' }}>{new Date(p.created_at).toLocaleDateString('es-CO')}</p>
            </button>
            {selectedId === p.id && (
              <div className="px-5 py-4" style={{ borderTop: '1px solid rgba(120,125,130,0.12)', background: 'rgba(255,255,255,0.02)' }}>
                {paqueteDetalle?.data.data ? <PaqueteBuilder paquete={paqueteDetalle.data.data} onDeleted={() => setSelectedId(null)} /> : <Loader2 className="animate-spin" size={18} style={{ color: '#5B6167' }} />}
              </div>
            )}
          </div>
        ))}
      </div>

      {showModal && (
        <Modal title="Nuevo paquete de servicio" onClose={() => setShowModal(false)}>
          <NuevoPaqueteForm onSubmit={(nombre) => createMutation.mutate(nombre)} loading={createMutation.isPending} />
        </Modal>
      )}
      {showConfig && (
        <Modal title="Configuración global de precios" onClose={() => setShowConfig(false)}>
          <ConfiguracionModal onClose={() => setShowConfig(false)} />
        </Modal>
      )}
    </div>
  )
}
