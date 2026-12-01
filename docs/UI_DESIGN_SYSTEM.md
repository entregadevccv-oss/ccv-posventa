# Sistema de Diseño UI — Pit Stop IA

> **Propósito de este documento:** portar la identidad visual (colores, componentes, tipografía)
> de Pit Stop IA a otros proyectos frontend, para que todos compartan la misma UI corporativa.
> Todo lo que aparece aquí es copiable/adaptable directamente — no depende de nada específico
> del dominio de talleres.

---

## 1. Filosofía visual

**Dark industrial / automotive professional.** Fondo casi negro, superficies grises oscuras con
bordes sutiles, un solo color de acento (azul), y estados de color (éxito/advertencia/peligro)
reservados exclusivamente para badges y mensajes — nunca para UI estructural.

Principios:
- Un único acento de color (`#3B82F6`) para toda acción primaria/interactiva. No se introducen
  colores de marca adicionales para botones o links.
- Jerarquía por opacidad/superficie, no por color: el fondo más oscuro (`#00010D`) es la base,
  las tarjetas usan un gris ligeramente más claro (`#202426`), y los elementos "flotantes" dentro
  de una tarjeta (filas de lista, inputs) usan un tercer nivel (`#2A2E32`).
- Bordes siempre sutiles: `rgba(164, 165, 166, 0.12–0.3)`, nunca sólidos de color fuerte.
- Texto: blanco puro para contenido primario, gris (`#A4A5A6`) para secundario/labels, gris más
  apagado (`#6B7280`) para terciario/placeholder.

---

## 2. Stack técnico requerido

| Paquete | Versión usada | Rol |
|---|---|---|
| `tailwindcss` + `@tailwindcss/vite` | `^4.3.0` | Utilidades + tokens vía `@theme` |
| `lucide-react` | `^1.17.0` | Única librería de íconos (line icons, stroke uniforme) |
| `react` / `react-dom` | `^19.x` | — |
| `@tanstack/react-query` | `^5.x` | Data fetching (no es parte de la UI, pero los patrones de loading/error de este doc asumen su presencia) |

**Fuente:** el sistema referencia `'Inter'` para texto y `'JetBrains Mono'` para datos monoespaciados
(números de orden, matrículas, etc.), con fallback a `system-ui`/`monospace` si no están instaladas.
Para paridad visual exacta, instalar explícitamente (ej. `@fontsource/inter` y
`@fontsource/jetbrains-mono`, o el equivalente vía `<link>` a Google Fonts) — en Pit Stop IA
actualmente **no** están instaladas y el navegador cae a la fuente del sistema, así que si el otro
proyecto sí las instala, se verá "más fiel" que el original.

---

## 3. Tokens de color (Tailwind v4 `@theme`)

Copiar tal cual al inicio del CSS principal del proyecto (después de `@import "tailwindcss";`):

```css
@theme {
  --color-corp-dark: #202426;
  --color-corp-darker: #00010D;
  --color-corp-gray: #A4A5A6;
  --color-corp-gray-dim: #6B7280;
  --color-corp-light: #F4F5F6;
  --color-corp-surface: #2A2E32;
  --color-corp-border: rgba(164, 165, 166, 0.15);
  --color-corp-border-strong: rgba(164, 165, 166, 0.3);
  --color-corp-accent: #3B82F6;
  --color-corp-accent-hover: #2563EB;
  --color-corp-accent-dim: rgba(59, 130, 246, 0.15);
  --color-corp-success: #10B981;
  --color-corp-warning: #F59E0B;
  --color-corp-danger: #EF4444;
  --color-corp-info: #6366F1;
}
```

Esto habilita clases utilitarias de Tailwind automáticamente: `bg-corp-accent`, `text-corp-gray`,
`border-corp-border`, `hover:bg-corp-accent-hover`, etc.

### Paleta de referencia rápida

| Token | Hex / valor | Uso |
|---|---|---|
| Fondo global | `#00010D` | `<body>`, overlay de modales |
| Superficie de tarjeta | `#202426` | `.card`, `.modal-box` |
| Superficie interna (fila, input) | `#2A2E32` | `.input`, filas de lista dentro de una card |
| Borde sutil | `rgba(164,165,166,0.12)` a `0.3` | Casi todos los bordes |
| Texto primario | `#FFFFFF` | Contenido principal |
| Texto secundario | `#A4A5A6` | Labels, metadatos |
| Texto terciario | `#6B7280` | Placeholders, texto de apoyo |
| Acento (única marca) | `#3B82F6` | Botón primario, focus ring, links, ícono activo |
| Acento hover | `#2563EB` | Hover de acento |
| Éxito | `#10B981` (badge: `#34D399` sobre `rgba(16,185,129,.15)`) | Estados aprobados/completados |
| Advertencia | `#F59E0B` (badge: `#FCD34D` sobre `rgba(245,158,11,.15)`) | Estados en progreso/pendientes |
| Peligro | `#EF4444` (badge: `#FCA5A5` sobre `rgba(239,68,68,.15)`) | Errores, rechazos, eliminar |
| Info | `#6366F1` (badge: `#93C5FD` sobre `rgba(59,130,246,.15)`) | Estados neutros-informativos |

**Regla de oro:** los colores de estado (éxito/advertencia/peligro/info) **solo se usan en badges,
íconos de estado y mensajes de error/éxito** — nunca en botones estructurales ni navegación. El
único color "de marca" para acciones es el acento azul.

---

## 4. Base global

```css
* {
  box-sizing: border-box;
}

html, body, #root {
  margin: 0;
  padding: 0;
  height: 100%;
  overflow-x: hidden;
  background-color: #00010D;
  color: #ffffff;
  font-family: 'Inter', system-ui, -apple-system, sans-serif;
}

html {
  scroll-behavior: smooth;
}

* {
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

/* Scrollbar oscuro a juego con el fondo */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #00010D; }
::-webkit-scrollbar-thumb { background: rgba(164, 165, 166, 0.25); border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: rgba(164, 165, 166, 0.45); }

.mono {
  font-family: 'JetBrains Mono', 'Fira Code', 'Cascadia Code', monospace;
  font-size: 0.8rem;
}
```

---

## 5. Componentes base (`@layer components`)

Copiar dentro de un bloque `@layer components { ... }` en el CSS principal.

### 5.1 Inputs

```css
.input {
  @apply w-full px-3.5 py-2.5 rounded-lg text-sm text-white;
  background-color: #2A2E32;
  border: 1px solid rgba(164, 165, 166, 0.2);
  @apply focus:outline-none focus:ring-2 focus:ring-corp-accent focus:border-transparent;
  @apply transition-all duration-200 ease-out;
  @apply placeholder:text-corp-gray-dim;
}

.input:disabled {
  @apply opacity-50 cursor-not-allowed;
}

select.input option {
  background-color: #202426;
  color: white;
}
```

Aplica a `<input>`, `<select>`, `<textarea>` por igual — un solo estilo para todos los campos de
formulario.

### 5.2 Botones

Cuatro variantes, todas con `active:scale-[0.98]` (micro-feedback táctil) y `disabled:opacity-50`:

```css
.btn-primary {
  @apply bg-corp-accent hover:bg-corp-accent-hover text-white font-semibold py-2.5 px-4 rounded-lg;
  @apply transition-all duration-200 ease-out disabled:opacity-50 disabled:cursor-not-allowed;
  @apply active:scale-[0.98] cursor-pointer text-sm;
}

.btn-secondary {
  @apply text-white font-semibold py-2.5 px-4 rounded-lg text-sm;
  background-color: #2A2E32;
  border: 1px solid rgba(164, 165, 166, 0.2);
  @apply hover:border-corp-gray/50 transition-all duration-200 ease-out disabled:opacity-50;
  @apply active:scale-[0.98] cursor-pointer;
}

.btn-ghost {
  @apply text-corp-gray hover:text-white py-2 px-3 rounded-lg text-sm font-medium;
  @apply hover:bg-white/5 transition-all duration-200 ease-out disabled:opacity-50;
  @apply active:scale-[0.98] cursor-pointer;
}

.btn-danger {
  @apply bg-corp-danger hover:bg-red-600 text-white font-semibold py-2.5 px-4 rounded-lg text-sm;
  @apply transition-all duration-200 ease-out disabled:opacity-50 disabled:cursor-not-allowed;
  @apply active:scale-[0.98] cursor-pointer;
}
```

**Cuándo usar cada una:**
- `btn-primary`: la acción principal de la pantalla/formulario (una sola por vista, normalmente).
- `btn-secondary`: acción alternativa con el mismo peso visual que un input.
- `btn-ghost`: acciones secundarias/inline (íconos "agregar", "cerrar", filas de tabla). Es la
  variante más usada en la práctica — botones sin fondo que solo se resaltan al hover.
- `btn-danger`: destructivas explícitas fuera de contexto de tabla (confirmaciones de eliminar).

### 5.3 Cards

```css
.card {
  border-radius: 10px;
  background-color: #202426;
  border: 1px solid rgba(164, 165, 166, 0.12);
  overflow: hidden;
}

.card-header {
  @apply flex items-center justify-between px-5 py-4;
  border-bottom: 1px solid rgba(164, 165, 166, 0.1);
}

.card-title {
  @apply text-sm font-semibold text-white;
}
```

### 5.4 Badges de estado

Base + 5 variantes de color. Nota: Tailwind v4 no permite `@apply` de una clase custom dentro de
otra, así que cada variante repite las propiedades estructurales (no es un error de copy-paste):

```css
.badge {
  font-size: 0.75rem; padding: 0.125rem 0.5rem; border-radius: 4px; font-weight: 500;
  display: inline-flex; align-items: center; white-space: nowrap;
}

.badge-success {
  font-size: 0.75rem; padding: 0.125rem 0.5rem; border-radius: 4px; font-weight: 500;
  display: inline-flex; align-items: center; white-space: nowrap;
  background-color: rgba(16, 185, 129, 0.15); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.25);
}

.badge-warning {
  font-size: 0.75rem; padding: 0.125rem 0.5rem; border-radius: 4px; font-weight: 500;
  display: inline-flex; align-items: center; white-space: nowrap;
  background-color: rgba(245, 158, 11, 0.15); color: #FCD34D; border: 1px solid rgba(245, 158, 11, 0.25);
}

.badge-danger {
  font-size: 0.75rem; padding: 0.125rem 0.5rem; border-radius: 4px; font-weight: 500;
  display: inline-flex; align-items: center; white-space: nowrap;
  background-color: rgba(239, 68, 68, 0.15); color: #FCA5A5; border: 1px solid rgba(239, 68, 68, 0.25);
}

.badge-info {
  font-size: 0.75rem; padding: 0.125rem 0.5rem; border-radius: 4px; font-weight: 500;
  display: inline-flex; align-items: center; white-space: nowrap;
  background-color: rgba(59, 130, 246, 0.15); color: #93C5FD; border: 1px solid rgba(59, 130, 246, 0.25);
}

.badge-neutral {
  font-size: 0.75rem; padding: 0.125rem 0.5rem; border-radius: 4px; font-weight: 500;
  display: inline-flex; align-items: center; white-space: nowrap;
  background-color: rgba(164, 165, 166, 0.12); color: #A4A5A6; border: 1px solid rgba(164, 165, 166, 0.2);
}
```

### 5.5 Tabla oscura

```css
.table-dark { @apply w-full text-sm border-collapse; }
.table-dark thead tr { background-color: rgba(164, 165, 166, 0.06); border-bottom: 1px solid rgba(164, 165, 166, 0.15); }
.table-dark thead th { @apply px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide; color: #A4A5A6; }
.table-dark tbody tr { border-bottom: 1px solid rgba(164, 165, 166, 0.07); @apply transition-colors duration-150; }
.table-dark tbody tr:hover { background-color: rgba(255, 255, 255, 0.03); }
.table-dark tbody tr:last-child { border-bottom: none; }
.table-dark tbody td { @apply px-4 py-3 text-white; }
.table-dark tbody td.muted { @apply text-corp-gray text-xs; }
```

### 5.6 Encabezados de página y formularios

```css
.page-header  { @apply flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-6; }
.page-title   { @apply text-xl font-bold text-white; }
.page-subtitle{ @apply text-sm mt-0.5; color: #A4A5A6; }
.form-label   { @apply block text-xs font-medium mb-1.5 uppercase tracking-wide; color: #A4A5A6; }
```

### 5.7 Modales

```css
.modal-overlay {
  @apply fixed inset-0 z-50 flex items-center justify-center p-4;
  background-color: rgba(0, 1, 13, 0.75);
  backdrop-filter: blur(4px);
}
.modal-box {
  @apply w-full max-w-lg max-h-[90vh] overflow-y-auto;
  background-color: #202426;
  border: 1px solid rgba(164, 165, 166, 0.2);
  border-radius: 12px;
}
.modal-header {
  @apply flex items-center justify-between px-6 py-4 sticky top-0;
  background-color: #202426;
  border-bottom: 1px solid rgba(164, 165, 166, 0.12);
  border-radius: 12px 12px 0 0;
}
.modal-title { @apply text-base font-semibold text-white; }
.modal-body  { @apply px-6 py-5; }
```

### 5.8 Estado vacío ("empty state")

```css
.empty-state      { @apply flex flex-col items-center justify-center py-16 text-center; }
.empty-state-icon { @apply w-14 h-14 rounded-2xl flex items-center justify-center mx-auto mb-4; background-color: rgba(164, 165, 166, 0.08); }
.empty-state-text { @apply text-sm; color: #A4A5A6; }
```

Patrón de uso típico (icono de Lucide de 40px dentro de `.empty-state-icon`):

```tsx
<div className="empty-state">
  <ClipboardList className="empty-state-icon" size={40} />
  <p className="empty-state-text">No hay órdenes</p>
</div>
```

### 5.9 Animaciones utilitarias

```css
@keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }
.animate-fadeIn { animation: fadeIn 0.2s ease-out; }

@keyframes slideInLeft { from { transform: translateX(-100%); } to { transform: translateX(0); } }
.animate-slideInLeft { animation: slideInLeft 0.25s ease-out; }
```

---

## 6. Convenciones de uso (no son CSS, son reglas de aplicación)

- **Iconografía:** exclusivamente `lucide-react`. Tamaños usados consistentemente: `12` (dentro de
  badges/botones ghost pequeños), `13–14` (botones normales, labels con ícono), `16` (encabezados de
  sección `<h4>`), `18` (loaders/spinners de botones grandes), `40` (empty states). Nunca mezclar con
  otra librería de íconos.
- **Loading inline:** ícono `Loader2` de lucide con `className="animate-spin"`, nunca un spinner
  custom.
- **Estilos inline vs. clases:** los colores de texto secundario/terciario (`#A4A5A6`, `#6B7280`) y
  los `border` con `rgba` se aplican casi siempre como `style={{ color: '#A4A5A6' }}` en vez de
  clases Tailwind — es una decisión deliberada de este proyecto para tener control fino sobre
  transparencias específicas. Un proyecto nuevo puede preferir convertir esto a clases Tailwind
  puras (`text-corp-gray`) si quiere más idiomático-Tailwind; el resultado visual es idéntico.
- **Mensajes de error inline:** banner con fondo `rgba(239,68,68,0.1)`, texto `#EF4444`, ícono
  `AlertTriangle` a la izquierda, `padding` `px-3 py-2`, `rounded-lg`. Patrón:
  ```tsx
  <p className="text-sm px-3 py-2 rounded-lg flex items-center gap-2" style={{ background: 'rgba(239,68,68,0.1)', color: '#EF4444' }}>
    <AlertTriangle size={14} className="shrink-0" /> {mensaje}
  </p>
  ```
- **Botones con estado de carga:** el texto del botón cambia por completo (no se superpone un
  spinner), ej. `{loading ? <><Loader2 className="animate-spin" size={16}/> Creando...</> : 'Crear orden'}`.
- **Badges por estado de negocio:** mapear cada estado del dominio a una de las 5 variantes de
  color vía una función simple `estadoBadge(estado): string` que retorna el nombre de clase — no
  hardcodear el color en cada punto de uso.

---

## 7. Identidad de marca parametrizable (opcional pero recomendado)

Patrón usado para que logo/nombre de app/compañía sean configurables por variables de entorno sin
tocar componentes — útil si el otro proyecto sirve a múltiples marcas/clientes:

```ts
// src/config/branding.ts
export const branding = {
  logoUrl: (import.meta.env.VITE_LOGO_URL as string | undefined) ?? '/logo.png',
  appName: (import.meta.env.VITE_APP_NAME as string | undefined) ?? 'Nombre App',
  companyName: (import.meta.env.VITE_COMPANY_NAME as string | undefined) ?? 'Nombre Compañía',
  tagline: (import.meta.env.VITE_APP_TAGLINE as string | undefined) ?? 'Eslogan aquí',
}
```

Con fallback a un ícono genérico (ej. de lucide-react) si `logoUrl` no carga.

---

## 8. Opcional / distintivo de este proyecto — NO portar por defecto

Pit Stop IA tiene una navegación estilo **taskbar + menú inicio de Windows XP** (clases
`.xp-taskbar`, `.xp-start-btn`, `.xp-start-menu`, etc. en `frontend/src/index.css` líneas 315-396)
como un guiño estético deliberado del cliente, **no parte del sistema de diseño corporativo base**.
Si el otro proyecto no pidió explícitamente ese look retro, usar una navegación estándar (sidebar o
top-nav) con los mismos tokens de color de la sección 3 — se ve igual de "on-brand" sin el
skeuomorfismo de XP. Si sí se quiere portar, copiar el bloque completo tal cual desde el archivo
fuente (son ~80 líneas de CSS, con gradientes y box-shadows específicos del efecto bevel).

---

## 9. Checklist de adopción en un proyecto nuevo

1. Instalar `tailwindcss@^4`, `@tailwindcss/vite`, `lucide-react`.
2. Copiar el bloque `@theme` (sección 3) al inicio del CSS principal.
3. Copiar la base global (sección 4).
4. Copiar los componentes de la sección 5 dentro de `@layer components { }`.
5. (Opcional) instalar fuente `Inter` + `JetBrains Mono` para paridad tipográfica exacta.
6. (Opcional) copiar `branding.ts` (sección 7) si el proyecto necesita marca blanca configurable.
7. Adoptar las convenciones de la sección 6 en componentes nuevos — especialmente la función
   `estadoBadge()` y el patrón de banner de error.
8. Decidir sobre la sección 8 (navegación XP) — por defecto, omitir.
