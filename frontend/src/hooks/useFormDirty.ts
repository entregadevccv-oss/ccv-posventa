// WHY: botón Guardar/Actualizar inactivo cuando el formulario no tiene
// cambios sin guardar (pedido explícito del usuario, "en todo el
// entorno") — comparación superficial por serialización, suficiente para
// los formularios de este proyecto (objetos planos de strings/booleans/
// números, sin funciones ni referencias circulares).
export function useFormDirty<T>(inicial: T, actual: T): boolean {
  return JSON.stringify(inicial) !== JSON.stringify(actual)
}
