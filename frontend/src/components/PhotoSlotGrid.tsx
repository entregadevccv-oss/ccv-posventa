import type { LucideIcon } from 'lucide-react'
import { Loader2, CheckCircle2, Trash2, ImageUp } from 'lucide-react'

export interface PhotoSlotDef {
  categoria: string
  label: string
  icon: LucideIcon
}

interface FotoConCategoria {
  id: string
  categoria: string
  url: string
}

interface PhotoSlotGridProps {
  slots: PhotoSlotDef[]
  fotos: FotoConCategoria[]
  onUpload: (categoria: string, archivo: File) => void
  onDelete: (fotoId: string) => void
  uploadingCategoria?: string | null
  accept?: string
}

// WHY: grilla de slots fijos estilo MercadoLibre (pedido explícito del
// usuario) — reemplaza VehiculoFotosStep/GridFotos (fotos generales), que
// eran listas planas sin categoría. Cada slot tiene DOS <input type=file>
// ocultos: el principal (cubre todo el tile) usa capture="environment" —
// en campo (recepción/diagnóstico) el uso predominante es celular tomando
// la foto ahí mismo, así que la acción por defecto es abrir la cámara
// trasera directamente. Un botón secundario chico en la esquina permite
// elegir desde galería/archivos en vez de la cámara (en desktop `capture`
// se ignora, así que ahí ambos botones se comportan igual). Vacío muestra
// ícono+label guía, lleno muestra la miniatura — click principal reemplaza
// (upload = upsert por categoría, ver services/vehiculo_fotos.py y
// services/recepcion.py).
export function PhotoSlotGrid({
  slots, fotos, onUpload, onDelete, uploadingCategoria = null,
  accept = 'image/jpeg,image/png,image/webp',
}: PhotoSlotGridProps) {
  const handleFile = (categoria: string) => (e: React.ChangeEvent<HTMLInputElement>) => {
    const archivo = e.target.files?.[0]
    e.target.value = ''
    if (archivo) onUpload(categoria, archivo)
  }

  return (
    <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(72px, 92px))' }}>
      {slots.map(slot => {
        const foto = fotos.find(f => f.categoria === slot.categoria)
        const uploading = uploadingCategoria === slot.categoria
        const Icon = slot.icon
        return (
          <div
            key={slot.categoria}
            className="relative group rounded-lg overflow-hidden"
            style={{
              aspectRatio: '1',
              background: foto ? '#E4E7EB' : 'transparent',
              border: foto ? 'none' : '1px dashed rgba(120,125,130,0.35)',
              color: '#6B7280',
            }}
          >
            <label
              className="absolute inset-0 cursor-pointer flex flex-col items-center justify-center gap-0.5 transition-colors"
              title={foto ? `${slot.label} — clic para tomar otra foto` : `Tomar foto — ${slot.label}`}
            >
              {foto ? (
                <img src={foto.url} alt={slot.label} className="w-full h-full object-cover" />
              ) : uploading ? (
                <Loader2 size={16} className="animate-spin" />
              ) : (
                <>
                  <Icon size={16} />
                  <span className="text-[9px] text-center px-1 leading-tight">{slot.label}</span>
                </>
              )}
              <input
                type="file"
                accept={accept}
                capture="environment"
                className="hidden"
                onChange={handleFile(slot.categoria)}
                disabled={uploading}
              />
            </label>

            {foto && (
              <>
                <CheckCircle2 size={12} className="absolute top-1 left-1 pointer-events-none" style={{ color: '#22C55E' }} />
                <span
                  className="absolute bottom-0 inset-x-0 text-[9px] text-center py-0.5 truncate px-0.5 pointer-events-none"
                  style={{ background: 'rgba(0,0,0,0.6)', color: '#fff' }}
                >
                  {slot.label}
                </span>
              </>
            )}

            {/* WHY: ambos botones secundarios viven en la esquina superior
                derecha (en vez de repartirse por las 4 esquinas) para no
                pisar la barra de etiqueta inferior ni el check superior
                izquierdo — el tile es de apenas 72-92px. */}
            <div className="absolute top-1 right-1 flex items-center gap-1 z-10">
              {!uploading && (
                <label
                  className="p-0.5 rounded-full cursor-pointer opacity-0 group-hover:opacity-100 transition-opacity"
                  style={{ background: 'rgba(0,0,0,0.6)', color: '#fff' }}
                  title={`Elegir desde galería — ${slot.label}`}
                >
                  <ImageUp size={10} />
                  <input
                    type="file"
                    accept={accept}
                    className="hidden"
                    onChange={handleFile(slot.categoria)}
                    disabled={uploading}
                  />
                </label>
              )}
              {foto && (
                <button
                  type="button"
                  onClick={() => onDelete(foto.id)}
                  className="p-0.5 rounded-full opacity-0 group-hover:opacity-100 transition-opacity"
                  style={{ background: 'rgba(0,0,0,0.6)', color: '#EF4444' }}
                  title="Eliminar foto"
                >
                  <Trash2 size={10} />
                </button>
              )}
            </div>
          </div>
        )
      })}
    </div>
  )
}
