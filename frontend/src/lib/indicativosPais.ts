export interface IndicativoPais {
  codigo: string
  nombre: string
  bandera: string
}

// WHY: lista estática de indicativos telefónicos + bandera — Colombia
// primero porque es el default de Cliente.indicativo_telefono. No es
// necesario cubrir los ~195 países del mundo; esta lista prioriza
// Latinoamérica (clientela más probable de un taller colombiano) más los
// destinos internacionales más comunes. Fácil de extender agregando filas.
export const INDICATIVOS_PAIS: IndicativoPais[] = [
  { codigo: '+57', nombre: 'Colombia', bandera: '🇨🇴' },
  { codigo: '+1', nombre: 'Estados Unidos / Canadá', bandera: '🇺🇸' },
  { codigo: '+52', nombre: 'México', bandera: '🇲🇽' },
  { codigo: '+51', nombre: 'Perú', bandera: '🇵🇪' },
  { codigo: '+593', nombre: 'Ecuador', bandera: '🇪🇨' },
  { codigo: '+58', nombre: 'Venezuela', bandera: '🇻🇪' },
  { codigo: '+507', nombre: 'Panamá', bandera: '🇵🇦' },
  { codigo: '+506', nombre: 'Costa Rica', bandera: '🇨🇷' },
  { codigo: '+502', nombre: 'Guatemala', bandera: '🇬🇹' },
  { codigo: '+503', nombre: 'El Salvador', bandera: '🇸🇻' },
  { codigo: '+504', nombre: 'Honduras', bandera: '🇭🇳' },
  { codigo: '+505', nombre: 'Nicaragua', bandera: '🇳🇮' },
  { codigo: '+54', nombre: 'Argentina', bandera: '🇦🇷' },
  { codigo: '+56', nombre: 'Chile', bandera: '🇨🇱' },
  { codigo: '+55', nombre: 'Brasil', bandera: '🇧🇷' },
  { codigo: '+591', nombre: 'Bolivia', bandera: '🇧🇴' },
  { codigo: '+595', nombre: 'Paraguay', bandera: '🇵🇾' },
  { codigo: '+598', nombre: 'Uruguay', bandera: '🇺🇾' },
  { codigo: '+53', nombre: 'Cuba', bandera: '🇨🇺' },
  { codigo: '+1809', nombre: 'República Dominicana', bandera: '🇩🇴' },
  { codigo: '+34', nombre: 'España', bandera: '🇪🇸' },
  { codigo: '+33', nombre: 'Francia', bandera: '🇫🇷' },
  { codigo: '+49', nombre: 'Alemania', bandera: '🇩🇪' },
  { codigo: '+39', nombre: 'Italia', bandera: '🇮🇹' },
  { codigo: '+44', nombre: 'Reino Unido', bandera: '🇬🇧' },
  { codigo: '+351', nombre: 'Portugal', bandera: '🇵🇹' },
  { codigo: '+31', nombre: 'Países Bajos', bandera: '🇳🇱' },
  { codigo: '+41', nombre: 'Suiza', bandera: '🇨🇭' },
  { codigo: '+86', nombre: 'China', bandera: '🇨🇳' },
  { codigo: '+81', nombre: 'Japón', bandera: '🇯🇵' },
  { codigo: '+82', nombre: 'Corea del Sur', bandera: '🇰🇷' },
  { codigo: '+91', nombre: 'India', bandera: '🇮🇳' },
  { codigo: '+61', nombre: 'Australia', bandera: '🇦🇺' },
  { codigo: '+64', nombre: 'Nueva Zelanda', bandera: '🇳🇿' },
  { codigo: '+27', nombre: 'Sudáfrica', bandera: '🇿🇦' },
  { codigo: '+971', nombre: 'Emiratos Árabes Unidos', bandera: '🇦🇪' },
]
