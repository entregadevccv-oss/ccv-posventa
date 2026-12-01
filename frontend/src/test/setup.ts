import { afterEach } from 'vitest'
import { cleanup } from '@testing-library/react'
import '@testing-library/jest-dom/vitest'

// WHY: sin `test.globals: true` en vite.config.ts (a propósito, para no
// mezclar globals implícitos con el resto del proyecto que siempre importa
// explícito), @testing-library/react no limpia el DOM solo entre tests —
// sin esto, cada render() se acumula y las queries por rol/texto empiezan
// a encontrar elementos duplicados de tests anteriores.
afterEach(() => {
  cleanup()
})
