import { useRef, useState } from 'react'
import { Eraser, Check } from 'lucide-react'

// WHY: pad de firma reusable — dibuja en un <canvas> con mouse o touch y
// exporta el trazo como PNG (canvas.toBlob). Usado para capturar firmas
// digitales de la expedición de formatos CCV (docs/FORMATOS_CCV_Yas_16072026).
export default function FirmaCanvas({ onGuardar, guardando }: { onGuardar: (archivo: Blob) => void; guardando?: boolean }) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const dibujando = useRef(false)
  const ultimoPunto = useRef<{ x: number; y: number } | null>(null)
  const [tieneTrazo, setTieneTrazo] = useState(false)

  const posicion = (e: React.MouseEvent | React.TouchEvent): { x: number; y: number } | null => {
    const canvas = canvasRef.current
    if (!canvas) return null
    const rect = canvas.getBoundingClientRect()
    const punto = 'touches' in e ? e.touches[0] : e
    if (!punto) return null
    return { x: punto.clientX - rect.left, y: punto.clientY - rect.top }
  }

  const iniciar = (e: React.MouseEvent | React.TouchEvent) => {
    e.preventDefault()
    dibujando.current = true
    ultimoPunto.current = posicion(e)
  }

  const dibujar = (e: React.MouseEvent | React.TouchEvent) => {
    if (!dibujando.current) return
    e.preventDefault()
    const canvas = canvasRef.current
    const ctx = canvas?.getContext('2d')
    const actual = posicion(e)
    if (!ctx || !actual || !ultimoPunto.current) return

    ctx.strokeStyle = '#FFFFFF'
    ctx.lineWidth = 2
    ctx.lineCap = 'round'
    ctx.beginPath()
    ctx.moveTo(ultimoPunto.current.x, ultimoPunto.current.y)
    ctx.lineTo(actual.x, actual.y)
    ctx.stroke()

    ultimoPunto.current = actual
    setTieneTrazo(true)
  }

  const terminar = () => {
    dibujando.current = false
    ultimoPunto.current = null
  }

  const limpiar = () => {
    const canvas = canvasRef.current
    const ctx = canvas?.getContext('2d')
    if (canvas && ctx) ctx.clearRect(0, 0, canvas.width, canvas.height)
    setTieneTrazo(false)
  }

  const guardar = () => {
    const canvas = canvasRef.current
    if (!canvas) return
    canvas.toBlob((blob) => {
      if (blob) onGuardar(blob)
    }, 'image/png')
  }

  return (
    <div>
      <canvas
        ref={canvasRef}
        width={360}
        height={160}
        className="w-full rounded-lg cursor-crosshair touch-none"
        style={{ background: '#E4E7EB', border: '1px solid rgba(120,125,130,0.3)' }}
        onMouseDown={iniciar}
        onMouseMove={dibujar}
        onMouseUp={terminar}
        onMouseLeave={terminar}
        onTouchStart={iniciar}
        onTouchMove={dibujar}
        onTouchEnd={terminar}
      />
      <div className="flex gap-2 mt-2">
        <button type="button" onClick={limpiar} className="btn-ghost text-xs flex items-center gap-1">
          <Eraser size={12} /> Limpiar
        </button>
        <button
          type="button"
          onClick={guardar}
          disabled={!tieneTrazo || guardando}
          className="btn-primary text-xs px-3 flex items-center gap-1"
        >
          <Check size={12} /> {guardando ? 'Guardando...' : 'Guardar firma'}
        </button>
      </div>
    </div>
  )
}
