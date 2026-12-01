/**
 * BrandLogo.tsx
 *
 * WHY: Logo de la compañía parametrizable (config/branding.ts) reutilizable
 *      en toda la plataforma (sidebar, login, animaciones). Centraliza el
 *      fallback al ícono de llave (Wrench) cuando el logo no carga, para que
 *      ningún componente duplique esa lógica.
 *
 * NO hace: layout ni posicionamiento — eso lo decide cada consumidor.
 */

import { useState } from 'react'
import { Wrench } from 'lucide-react'
import { branding } from '../config/branding'

interface BrandLogoProps {
  /** Lado del logo en px (cuadrado). */
  size?: number
  /** Clases extra para la imagen del logo. */
  className?: string
  /** Clases para el ícono Wrench de fallback. */
  fallbackClassName?: string
}

export default function BrandLogo({
  size = 28,
  className = '',
  fallbackClassName = 'text-orange-400',
}: BrandLogoProps) {
  // WHY: Si el logo configurado no existe o falla, volver a la llave original
  const [error, setError] = useState(false)

  if (error) {
    return <Wrench size={size} className={fallbackClassName} />
  }

  return (
    <img
      src={branding.logoUrl}
      alt={branding.appName}
      onError={() => setError(true)}
      className={`object-contain ${className}`}
      style={{ width: size, height: size }}
    />
  )
}
