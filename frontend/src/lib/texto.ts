// WHY: mayúsculas obligatorias en todo texto libre (pedido explícito del
// usuario, "en todo el entorno") — utilidad única reutilizada en cada
// formulario, en vez de repetir `.toUpperCase()` inline en cada handler.
export function aMayusculas(valor: string): string {
  return valor.toUpperCase()
}
