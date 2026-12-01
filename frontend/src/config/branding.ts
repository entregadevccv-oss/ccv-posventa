/**
 * branding.ts
 *
 * WHY: Centralizar la identidad visual de la compañía en un solo punto
 *      parametrizable. Permite cambiar logo, nombre de app y compañía
 *      vía variables de entorno (.env) sin tocar componentes.
 *
 * Uso:
 *   - Colocar el logo en frontend/public/ (ej. logo.png)
 *   - Configurar en frontend/.env:
 *       VITE_LOGO_URL=/logo.png
 *       VITE_APP_NAME=Pit Stop IA
 *       VITE_COMPANY_NAME=Compañía Colombiana de Vehículos
 *
 * NOTE: Si el logo no existe o falla la carga, los componentes hacen
 *       fallback al ícono de llave (Wrench) original.
 */

export const branding = {
  /** Ruta o URL del logo de la compañía. Relativa a public/ o absoluta. */
  logoUrl: (import.meta.env.VITE_LOGO_URL as string | undefined) ?? '/logo.png',

  /** Nombre de la aplicación mostrado en el login y títulos. */
  appName: (import.meta.env.VITE_APP_NAME as string | undefined) ?? 'Pit Stop IA',

  /** Nombre de la compañía mostrado en el footer. */
  companyName:
    (import.meta.env.VITE_COMPANY_NAME as string | undefined) ??
    'Compañía Colombiana de Vehículos',

  /** Eslogan bajo el nombre de la app en el login. */
  tagline:
    (import.meta.env.VITE_APP_TAGLINE as string | undefined) ??
    'Sistema de gestión inteligente del taller',
}
