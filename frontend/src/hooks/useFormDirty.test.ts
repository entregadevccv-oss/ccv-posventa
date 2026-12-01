import { describe, expect, it } from 'vitest'
import { useFormDirty } from './useFormDirty'

describe('useFormDirty', () => {
  it('es false cuando el estado actual es igual al inicial', () => {
    const inicial = { nombre: 'Juan', edad: 30 }
    const actual = { nombre: 'Juan', edad: 30 }
    expect(useFormDirty(inicial, actual)).toBe(false)
  })

  it('es true cuando algún campo cambió', () => {
    const inicial = { nombre: 'Juan', edad: 30 }
    const actual = { nombre: 'Juana', edad: 30 }
    expect(useFormDirty(inicial, actual)).toBe(true)
  })

  it('detecta cambios en campos anidados', () => {
    const inicial = { nombre: 'Juan', direccion: { ciudad: 'Bogotá' } }
    const actual = { nombre: 'Juan', direccion: { ciudad: 'Medellín' } }
    expect(useFormDirty(inicial, actual)).toBe(true)
  })
})
