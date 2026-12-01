import { describe, expect, it } from 'vitest'
import { apiErrorMessage, blobErrorMessage } from './api'

describe('apiErrorMessage', () => {
  it('extrae detail cuando es un string', () => {
    const error = { response: { data: { detail: 'Stock insuficiente' } } }
    expect(apiErrorMessage(error, 'fallback')).toBe('Stock insuficiente')
  })

  it('extrae el primer msg cuando detail es un array de errores de validación (422)', () => {
    const error = { response: { data: { detail: [{ msg: 'campo obligatorio' }, { msg: 'otro error' }] } } }
    expect(apiErrorMessage(error, 'fallback')).toBe('campo obligatorio')
  })

  it('usa el fallback cuando detail es un array vacío', () => {
    const error = { response: { data: { detail: [] } } }
    expect(apiErrorMessage(error, 'fallback')).toBe('fallback')
  })

  it('usa el fallback cuando no hay response (error de red)', () => {
    expect(apiErrorMessage(new Error('Network Error'), 'fallback')).toBe('fallback')
  })

  it('usa el fallback cuando detail no es string ni array', () => {
    const error = { response: { data: { detail: { codigo: 500 } } } }
    expect(apiErrorMessage(error, 'fallback')).toBe('fallback')
  })
})

describe('blobErrorMessage', () => {
  it('lee un Blob JSON y extrae detail string', async () => {
    const blob = new Blob([JSON.stringify({ detail: 'Orden sin inventario registrado' })], { type: 'application/json' })
    const error = { response: { data: blob } }
    await expect(blobErrorMessage(error, 'fallback')).resolves.toBe('Orden sin inventario registrado')
  })

  it('lee un Blob JSON y extrae el primer msg de un array de detail', async () => {
    const blob = new Blob([JSON.stringify({ detail: [{ msg: 'kilometraje inválido' }] })])
    const error = { response: { data: blob } }
    await expect(blobErrorMessage(error, 'fallback')).resolves.toBe('kilometraje inválido')
  })

  it('usa el fallback cuando el Blob no es JSON válido', async () => {
    const blob = new Blob(['not json'])
    const error = { response: { data: blob } }
    await expect(blobErrorMessage(error, 'fallback')).resolves.toBe('fallback')
  })

  it('delega en apiErrorMessage cuando data no es un Blob', async () => {
    const error = { response: { data: { detail: 'error normal' } } }
    await expect(blobErrorMessage(error, 'fallback')).resolves.toBe('error normal')
  })
})
