import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import {
  movimientosInventarioApi, bodegasApi, productosApi, apiErrorMessage,
  type SubtipoMovimientoEntrada, type SubtipoMovimientoSalida,
} from '../lib/api'
import { ArrowLeftRight, Loader2, CheckCircle2 } from 'lucide-react'

const LABEL_ENTRADA: Record<SubtipoMovimientoEntrada, string> = {
  inventario_inicial: 'Inventario inicial',
  ajuste_positivo: 'Ajuste positivo',
  traslado_recibido: 'Traslado recibido',
  devolucion: 'Devolución (repuesto ya entregado a una orden)',
  obsequio_entrada: 'Ingreso por obsequio',
  prestamo_recibido: 'Préstamo recibido',
  aprovechamiento_entrada: 'Ingreso por aprovechamiento',
}
const LABEL_SALIDA: Record<SubtipoMovimientoSalida, string> = {
  ajuste_negativo: 'Ajuste negativo',
  traslado_enviado: 'Traslado enviado',
  obsequio_salida: 'Entrega de obsequio',
  prestamo_devolucion: 'Devolución de préstamo',
  aprovechamiento_salida: 'Salida de aprovechamiento',
  obsolescencia: 'Obsolescencia (retiro definitivo)',
}

function EntradaForm() {
  const { data: bodegas } = useQuery({ queryKey: ['bodegas-select'], queryFn: () => bodegasApi.list({ per_page: 100 }) })
  const { data: productos } = useQuery({ queryKey: ['productos-select-mov'], queryFn: () => productosApi.list({ per_page: 100 }) })

  const [subtipo, setSubtipo] = useState<SubtipoMovimientoEntrada>('ajuste_positivo')
  const [productoId, setProductoId] = useState('')
  const [bodegaId, setBodegaId] = useState('')
  const [cantidad, setCantidad] = useState(1)
  const [costoUnitario, setCostoUnitario] = useState<number | ''>('')
  const [motivo, setMotivo] = useState('')
  const [referenciaMovimientoId, setReferenciaMovimientoId] = useState('')
  const [notaSalidaItemId, setNotaSalidaItemId] = useState('')

  const mutation = useMutation({
    mutationFn: () => movimientosInventarioApi.registrarEntrada({
      subtipo, producto_id: productoId, bodega_id: bodegaId, cantidad,
      costo_unitario: costoUnitario === '' ? undefined : costoUnitario,
      motivo: motivo || undefined,
      referencia_movimiento_id: subtipo === 'traslado_recibido' ? (referenciaMovimientoId || undefined) : undefined,
      nota_salida_item_id: subtipo === 'devolucion' ? (notaSalidaItemId || undefined) : undefined,
    }),
    onSuccess: () => { setProductoId(''); setCantidad(1); setCostoUnitario(''); setMotivo(''); setReferenciaMovimientoId(''); setNotaSalidaItemId('') },
  })

  const mostrarCosto = !['aprovechamiento_entrada', 'traslado_recibido', 'devolucion'].includes(subtipo)

  return (
    <form onSubmit={(e) => { e.preventDefault(); mutation.mutate() }} className="space-y-4 max-w-xl">
      <div>
        <label className="form-label">Tipo de movimiento *</label>
        <select value={subtipo} onChange={(e) => setSubtipo(e.target.value as SubtipoMovimientoEntrada)} className="input">
          {Object.entries(LABEL_ENTRADA).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Producto *</label>
          <select value={productoId} onChange={(e) => setProductoId(e.target.value)} required className="input">
            <option value="">Seleccionar...</option>
            {productos?.data.data.map(p => <option key={p.id} value={p.id}>{p.descripcion}</option>)}
          </select>
        </div>
        <div>
          <label className="form-label">Bodega *</label>
          <select value={bodegaId} onChange={(e) => setBodegaId(e.target.value)} required className="input">
            <option value="">Seleccionar...</option>
            {bodegas?.data.data.map(b => <option key={b.id} value={b.id}>{b.nombre}</option>)}
          </select>
        </div>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Cantidad *</label>
          <input type="number" min={1} value={cantidad} onChange={(e) => setCantidad(parseInt(e.target.value) || 0)} required className="input" />
        </div>
        {mostrarCosto && (
          <div>
            <label className="form-label">Costo unitario</label>
            <input type="number" min={0} step="0.01" value={costoUnitario} onChange={(e) => setCostoUnitario(e.target.value === '' ? '' : parseFloat(e.target.value))} className="input" />
          </div>
        )}
      </div>
      {subtipo === 'traslado_recibido' && (
        <div>
          <label className="form-label">ID del movimiento "traslado enviado" que se recibe *</label>
          <input value={referenciaMovimientoId} onChange={(e) => setReferenciaMovimientoId(e.target.value)} required className="input" placeholder="UUID del movimiento de salida" />
        </div>
      )}
      {subtipo === 'devolucion' && (
        <div>
          <label className="form-label">ID de la línea de entrega que se devuelve *</label>
          <input value={notaSalidaItemId} onChange={(e) => setNotaSalidaItemId(e.target.value)} required className="input" placeholder="ID del item de la nota de salida" />
        </div>
      )}
      <div>
        <label className="form-label">Motivo / observaciones{subtipo === 'ajuste_positivo' ? ' *' : ''}</label>
        <input value={motivo} onChange={(e) => setMotivo(e.target.value)} required={subtipo === 'ajuste_positivo'} className="input" />
      </div>

      {mutation.isError && <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(mutation.error, 'No se pudo registrar el movimiento')}</p>}
      {mutation.isSuccess && <p className="text-xs flex items-center gap-1.5" style={{ color: '#22C55E' }}><CheckCircle2 size={14} /> Movimiento registrado — saldo posterior: {mutation.data?.data.data.saldo_posterior}</p>}

      <button type="submit" disabled={mutation.isPending || !productoId || !bodegaId} className="btn-primary flex items-center justify-center gap-2 py-2.5 px-6">
        {mutation.isPending ? <Loader2 size={16} className="animate-spin" /> : null} Registrar entrada
      </button>
    </form>
  )
}

function SalidaForm() {
  const { data: bodegas } = useQuery({ queryKey: ['bodegas-select'], queryFn: () => bodegasApi.list({ per_page: 100 }) })
  const { data: productos } = useQuery({ queryKey: ['productos-select-mov'], queryFn: () => productosApi.list({ per_page: 100 }) })

  const [subtipo, setSubtipo] = useState<SubtipoMovimientoSalida>('ajuste_negativo')
  const [productoId, setProductoId] = useState('')
  const [bodegaId, setBodegaId] = useState('')
  const [cantidad, setCantidad] = useState(1)
  const [motivo, setMotivo] = useState('')
  const [bodegaDestinoId, setBodegaDestinoId] = useState('')
  const [referenciaMovimientoId, setReferenciaMovimientoId] = useState('')

  const mutation = useMutation({
    mutationFn: () => movimientosInventarioApi.registrarSalida({
      subtipo, producto_id: productoId, bodega_id: bodegaId, cantidad,
      motivo: motivo || undefined,
      bodega_destino_id: subtipo === 'traslado_enviado' ? (bodegaDestinoId || undefined) : undefined,
      referencia_movimiento_id: subtipo === 'prestamo_devolucion' ? (referenciaMovimientoId || undefined) : undefined,
    }),
    onSuccess: () => { setProductoId(''); setCantidad(1); setMotivo(''); setBodegaDestinoId(''); setReferenciaMovimientoId('') },
  })

  const motivoObligatorio = subtipo === 'ajuste_negativo' || subtipo === 'obsolescencia'

  return (
    <form onSubmit={(e) => { e.preventDefault(); mutation.mutate() }} className="space-y-4 max-w-xl">
      <div>
        <label className="form-label">Tipo de movimiento *</label>
        <select value={subtipo} onChange={(e) => setSubtipo(e.target.value as SubtipoMovimientoSalida)} className="input">
          {Object.entries(LABEL_SALIDA).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Producto *</label>
          <select value={productoId} onChange={(e) => setProductoId(e.target.value)} required className="input">
            <option value="">Seleccionar...</option>
            {productos?.data.data.map(p => <option key={p.id} value={p.id}>{p.descripcion}</option>)}
          </select>
        </div>
        <div>
          <label className="form-label">Bodega {subtipo === 'traslado_enviado' ? 'origen' : ''} *</label>
          <select value={bodegaId} onChange={(e) => setBodegaId(e.target.value)} required className="input">
            <option value="">Seleccionar...</option>
            {bodegas?.data.data.map(b => <option key={b.id} value={b.id}>{b.nombre}</option>)}
          </select>
        </div>
      </div>
      <div>
        <label className="form-label">Cantidad *</label>
        <input type="number" min={1} value={cantidad} onChange={(e) => setCantidad(parseInt(e.target.value) || 0)} required className="input" />
      </div>
      {subtipo === 'traslado_enviado' && (
        <div>
          <label className="form-label">Bodega destino *</label>
          <select value={bodegaDestinoId} onChange={(e) => setBodegaDestinoId(e.target.value)} required className="input">
            <option value="">Seleccionar...</option>
            {bodegas?.data.data.filter(b => b.id !== bodegaId).map(b => <option key={b.id} value={b.id}>{b.nombre}</option>)}
          </select>
        </div>
      )}
      {subtipo === 'prestamo_devolucion' && (
        <div>
          <label className="form-label">ID del movimiento "préstamo recibido" que se devuelve *</label>
          <input value={referenciaMovimientoId} onChange={(e) => setReferenciaMovimientoId(e.target.value)} required className="input" placeholder="UUID del movimiento de entrada" />
        </div>
      )}
      <div>
        <label className="form-label">Motivo / observaciones{motivoObligatorio ? ' *' : ''}</label>
        <input value={motivo} onChange={(e) => setMotivo(e.target.value)} required={motivoObligatorio} className="input" />
      </div>

      {mutation.isError && <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(mutation.error, 'No se pudo registrar el movimiento')}</p>}
      {mutation.isSuccess && <p className="text-xs flex items-center gap-1.5" style={{ color: '#22C55E' }}><CheckCircle2 size={14} /> Movimiento registrado — saldo posterior: {mutation.data?.data.data.saldo_posterior}</p>}

      <button type="submit" disabled={mutation.isPending || !productoId || !bodegaId} className="btn-primary flex items-center justify-center gap-2 py-2.5 px-6">
        {mutation.isPending ? <Loader2 size={16} className="animate-spin" /> : null} Registrar salida
      </button>
    </form>
  )
}

export default function Movimientos() {
  const [tab, setTab] = useState<'entrada' | 'salida'>('entrada')

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
          <ArrowLeftRight size={16} />
          <span>Inventario — otros movimientos</span>
        </div>
        <h1 className="page-title">Movimientos</h1>
        <p className="page-subtitle mt-0.5">Ajustes, traslados, obsequios, préstamos y otros casos que no son una compra ni una entrega a orden</p>
      </div>

      <div className="flex gap-2">
        <button onClick={() => setTab('entrada')} className={tab === 'entrada' ? 'btn-primary text-sm' : 'btn-ghost text-sm'}>Entrada</button>
        <button onClick={() => setTab('salida')} className={tab === 'salida' ? 'btn-primary text-sm' : 'btn-ghost text-sm'}>Salida</button>
      </div>

      <div className="card p-5">
        {tab === 'entrada' ? <EntradaForm /> : <SalidaForm />}
      </div>
    </div>
  )
}
