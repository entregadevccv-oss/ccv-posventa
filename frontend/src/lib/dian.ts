// WHY: espejo en TypeScript de src/core/dian.py — mismo algoritmo, para que
// el formulario pueda calcular/validar en vivo sin ida y vuelta al backend.
// El backend sigue siendo la fuente de verdad (recalcula igual antes de
// guardar); esto es solo para la UX inmediata mientras se escribe.

const PESOS_DV_NIT = [3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71]

/**
 * Algoritmo módulo-11 de la DIAN para el dígito de verificación de un NIT.
 * Verificado contra el NIT público de la propia DIAN: 800197268 -> DV 4.
 */
export function calcularDigitoVerificacionNit(numero: string): string | null {
  if (!numero || !/^\d+$/.test(numero)) return null

  const numeroRellenado = numero.padStart(15, '0')
  let total = 0
  const digitos = numeroRellenado.split('').reverse()
  for (let i = 0; i < PESOS_DV_NIT.length; i++) {
    total += parseInt(digitos[i], 10) * PESOS_DV_NIT[i]
  }
  const residuo = total % 11
  return residuo === 0 || residuo === 1 ? String(residuo) : String(11 - residuo)
}

// WHY: mismo estándar nacional de nomenclatura urbana que src/core/dian.py
// — mantener ambos sincronizados si se ajusta uno.
const TIPOS_VIA = 'CL|CALLE|CR|KR|CARRERA|AV|AVENIDA|AC|AK|TV|TRANSVERSAL|DG|DIAGONAL|CQ|CIRCUNVALAR|CI|CIRCULAR|VIA|MZ|MANZANA'
const DIRECCION_DIAN_REGEX = new RegExp(
  `^(${TIPOS_VIA})\\s+\\d+[A-Z]?\\s*(BIS)?\\s*[A-Z]?\\s*#\\s*\\d+[A-Z]?\\s*-\\s*\\d+(.*)$`
)

// WHY (QA Yasmin #6, extensión ago 2026): mismo espejo de
// _COMPLEMENTO_PALABRAS/_CARACTERES_PERMITIDOS_REGEX en src/core/dian.py.
const COMPLEMENTO_PALABRAS = new Set([
  'APTO', 'BLOQUE', 'TORRE', 'INTERIOR', 'OFICINA', 'LOCAL', 'PISO',
  'SUR', 'NORTE', 'BIS', 'KM',
])
const CARACTERES_PERMITIDOS_REGEX = /^[A-Z0-9#\-.\s]+$/

function complementoValido(complemento: string): boolean {
  const tokens = complemento.replaceAll('-', ' ').replaceAll('#', ' ').split(/\s+/).filter(Boolean)
  return tokens.every(token =>
    COMPLEMENTO_PALABRAS.has(token) || /^\d+$/.test(token) || /^[A-Z]$/.test(token)
  )
}

export function validarDireccionDian(direccion: string): boolean {
  if (!direccion) return false
  const normalizada = direccion.trim().toUpperCase()
  if (normalizada.includes('  ')) return false
  if (!CARACTERES_PERMITIDOS_REGEX.test(normalizada)) return false
  const match = normalizada.match(DIRECCION_DIAN_REGEX)
  if (!match) return false
  return complementoValido(match[match.length - 1])
}
