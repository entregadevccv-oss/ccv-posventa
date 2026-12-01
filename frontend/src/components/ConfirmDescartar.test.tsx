import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ConfirmDescartar } from './ConfirmDescartar'

describe('ConfirmDescartar', () => {
  it('muestra el mensaje de confirmación', () => {
    render(<ConfirmDescartar onConfirm={vi.fn()} onSeguir={vi.fn()} />)
    expect(screen.getByText('¿Descartar los cambios sin guardar?')).toBeInTheDocument()
  })

  it('llama a onConfirm al hacer clic en "Descartar"', async () => {
    const onConfirm = vi.fn()
    const user = userEvent.setup()
    render(<ConfirmDescartar onConfirm={onConfirm} onSeguir={vi.fn()} />)

    await user.click(screen.getByRole('button', { name: 'Descartar' }))
    expect(onConfirm).toHaveBeenCalledOnce()
  })

  it('llama a onSeguir al hacer clic en "Seguir editando"', async () => {
    const onSeguir = vi.fn()
    const user = userEvent.setup()
    render(<ConfirmDescartar onConfirm={vi.fn()} onSeguir={onSeguir} />)

    await user.click(screen.getByRole('button', { name: 'Seguir editando' }))
    expect(onSeguir).toHaveBeenCalledOnce()
  })
})
