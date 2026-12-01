import { INDICATIVOS_PAIS } from '../lib/indicativosPais'

interface TelefonoConIndicativoProps {
  indicativo: string
  telefono: string
  onIndicativoChange: (indicativo: string) => void
  onTelefonoChange: (telefono: string) => void
  required?: boolean
  label: string
}

// WHY (QA Yasmin #7/#13b): selector de indicativo (bandera + código) +
// input de teléfono — reutilizado para telefono y contacto_telefono con la
// misma dinámica. Rango de 7 a 15 dígitos (no exactamente 10): #13b pide
// aceptar longitudes distintas a las del celular colombiano (fijos,
// extranjeros), mismo rango que TELEFONO_REGEX en src/schemas/clientes.py.
// El input filtra cualquier carácter no numérico EN CADA TECLA (nunca se
// puede escribir una letra, no es solo un error post-hoc) y muestra un
// mensaje de error en vivo si el campo no está vacío pero tiene menos de
// 7 dígitos.
export function TelefonoConIndicativo({
  indicativo, telefono, onIndicativoChange, onTelefonoChange, required = false, label,
}: TelefonoConIndicativoProps) {
  const incompleto = telefono.length > 0 && telefono.length < 7

  return (
    <div>
      <label className="form-label">{label} {required ? '*' : ''}</label>
      <div className="flex gap-2">
        <select
          value={indicativo}
          onChange={(e) => onIndicativoChange(e.target.value)}
          className="input w-36 shrink-0"
        >
          {INDICATIVOS_PAIS.map(p => (
            <option key={p.codigo} value={p.codigo}>{p.bandera} {p.codigo}</option>
          ))}
        </select>
        <input
          value={telefono}
          onChange={(e) => onTelefonoChange(e.target.value.replace(/\D/g, '').slice(0, 15))}
          required={required}
          type="tel"
          inputMode="numeric"
          maxLength={15}
          placeholder="3001234567"
          className="input flex-1"
        />
      </div>
      {incompleto && (
        <p className="text-xs mt-1" style={{ color: '#EF4444' }}>
          El teléfono debe tener entre 7 y 15 dígitos ({telefono.length}).
        </p>
      )}
    </div>
  )
}
