import { describe, expect, it } from 'vitest'
import { calcularDigitoVerificacionNit, validarDireccionDian } from './dian'

describe('calcularDigitoVerificacionNit', () => {
  it('calcula el DV del NIT público de la DIAN (800197268 -> 4)', () => {
    expect(calcularDigitoVerificacionNit('800197268')).toBe('4')
  })

  it('devuelve null para valores no numéricos', () => {
    expect(calcularDigitoVerificacionNit('ABC123')).toBeNull()
  })

  it('devuelve null para string vacío', () => {
    expect(calcularDigitoVerificacionNit('')).toBeNull()
  })
})

describe('validarDireccionDian', () => {
  it('acepta formatos válidos de nomenclatura urbana', () => {
    expect(validarDireccionDian('CL 26 # 68-35')).toBe(true)
    expect(validarDireccionDian('cr 15 # 93-07')).toBe(true)
    expect(validarDireccionDian('AV 68 # 22-15')).toBe(true)
  })

  it('rechaza formatos inválidos', () => {
    expect(validarDireccionDian('')).toBe(false)
    expect(validarDireccionDian('texto libre sin formato')).toBe(false)
    expect(validarDireccionDian('68-35')).toBe(false)
  })
})
