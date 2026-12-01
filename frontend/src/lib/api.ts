import axios from 'axios'

const api = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
})

// Inyectar token en cada request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Redirigir al login si el token expira
api.interceptors.response.use(
  (res) => res,
  (error) => {
    // WHY: sin este guard, un 401 de /auth/me en la carga inicial (sin
    // sesión SSO ni token local) fuerza window.location.href = '/login'
    // aunque ya estemos ahí — full reload que vuelve a montar AuthProvider,
    // que vuelve a llamar /auth/me, que vuelve a dar 401: bucle infinito.
    if (error.response?.status === 401 && window.location.pathname !== '/login') {
      localStorage.removeItem('access_token')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

export default api

// WHY: el backend nunca pone errores en el envelope {data,meta,errors} —
// las excepciones (HTTPException, validación de Pydantic en 422) devuelven
// el shape default de FastAPI: {"detail": "texto"} o {"detail": [{msg,...}]}.
// Helper único para no repetir/errar este parseo en cada mutación.
export function apiErrorMessage(error: unknown, fallback: string): string {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { msg?: string }
    if (typeof first?.msg === 'string') return first.msg
  }
  return fallback
}

// WHY: las descargas de PDF piden la respuesta con responseType:'blob' (ver
// documentosApi.descargarPdf) — cuando el backend responde un error (400),
// axios entrega error.response.data como un Blob binario en vez de JSON
// parseado, así que apiErrorMessage nunca encuentra `.detail` y siempre cae
// al fallback genérico, ocultando el motivo real (ej. "esta orden todavía
// no tiene un inventario registrado"). Este helper lee el Blob como texto
// antes de intentar extraer el detail.
export async function blobErrorMessage(error: unknown, fallback: string): Promise<string> {
  const data = (error as { response?: { data?: unknown } })?.response?.data
  if (data instanceof Blob) {
    try {
      const parsed = JSON.parse(await data.text())
      if (typeof parsed?.detail === 'string') return parsed.detail
      if (Array.isArray(parsed?.detail) && typeof parsed.detail[0]?.msg === 'string') return parsed.detail[0].msg
    } catch {
      // el blob no era JSON — usar el fallback
    }
    return fallback
  }
  return apiErrorMessage(error, fallback)
}

// WHY: cliente dedicado para el portal público del cliente (sin login) —
// deliberadamente SIN los interceptores de `api` (no inyecta Bearer token
// de sesión, no redirige a /login en un 401) porque un cliente del taller
// nunca tiene una sesión en este navegador.
export const portalApi = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
})

// ── Tipos base ─────────────────────────────────────────────────────────────
export interface ApiEnvelope<T> {
  data: T
  meta: { version: string; timestamp: string }
  errors: { code: string; message: string; field?: string }[]
}

export interface PaginatedEnvelope<T> {
  data: T[]
  meta: { page: number; per_page: number; total: number; total_pages: number }
  errors: unknown[]
}

// ── Auth ───────────────────────────────────────────────────────────────────
export interface TokenResponse { access_token: string; token_type: string; expires_in: number }
export interface UserInfo { id: string; username: string; email: string; nombre_completo: string; is_active: boolean; is_admin: boolean; concesionario_id?: string | null; created_at: string }

export const authApi = {
  login: (username: string, password: string) =>
    api.post<ApiEnvelope<TokenResponse>>('/auth/login', { username, password }),
  me: () => api.get<ApiEnvelope<UserInfo>>('/auth/me'),
}

// ── Catálogos (Fase 1 CTI) ───────────────────────────────────────────────────
export interface TipoPersona { id: string; codigo: string; nombre: string }
export interface TipoIdentificacion { id: string; codigo: string; nombre: string }
// WHY (QA Yasmin #3): país obligatorio en Cliente para Facturación Electrónica.
export interface Pais { id: string; nombre: string; codigo_iso?: string | null; activo: boolean }
export interface PaisCreate { nombre: string; codigo_iso?: string }
export interface PaisUpdate { nombre?: string; codigo_iso?: string; activo?: boolean }
export interface Departamento { id: string; nombre: string; codigo_dane?: string | null; activo: boolean }
export interface DepartamentoCreate { nombre: string; codigo_dane?: string }
export interface DepartamentoUpdate { nombre?: string; codigo_dane?: string; activo?: boolean }
export interface Ciudad { id: string; nombre: string; codigo_dane?: string | null; departamento_id: string; activo: boolean }
export interface CiudadCreate { nombre: string; departamento_id: string; codigo_dane?: string }
export interface CiudadUpdate { nombre?: string; codigo_dane?: string; activo?: boolean }

// ── Catálogos (Fase 2 CTI — creación "al vuelo") ────────────────────────────
// WHY (QA Yasmin #20): importador_id nullable — la marca se sigue creando
// "al vuelo" sin importador, se asocia después desde Parametrización.
export interface Marca { id: string; nombre: string; es_propia: boolean; logo_url: string | null; importador_id: string | null }
export interface Linea { id: string; nombre: string; marca_id: string }
export interface Color { id: string; nombre: string }

// ── Importadores — administrados desde Parametrización (QA Yasmin #20) ─────
export interface Importador { id: string; nombre: string; activo: boolean }
export interface ImportadorCreate { nombre: string }
export interface ImportadorUpdate { nombre?: string; activo?: boolean }

// ── Catálogos (Fase 3 CTI — administrados, no se crean al vuelo) ────────────
export interface Aseguradora { id: string; nombre: string; nit?: string; tiene_convenio: boolean; activo: boolean }
export interface AseguradoraCreate { nombre: string; nit?: string; tiene_convenio?: boolean }
export interface AseguradoraUpdate { nombre?: string; nit?: string; tiene_convenio?: boolean; activo?: boolean }
export interface TipoRelacion { id: string; codigo: string; nombre: string }

export const catalogosApi = {
  tiposPersona: () => api.get<ApiEnvelope<TipoPersona[]>>('/catalogos/tipos-persona'),
  tiposIdentificacion: (tipo_persona_id?: string) =>
    api.get<ApiEnvelope<TipoIdentificacion[]>>('/catalogos/tipos-identificacion', { params: { tipo_persona_id } }),
  paises: (soloActivos = true) =>
    api.get<ApiEnvelope<Pais[]>>('/catalogos/paises', { params: { solo_activos: soloActivos } }),
  departamentos: (soloActivos = true) =>
    api.get<ApiEnvelope<Departamento[]>>('/catalogos/departamentos', { params: { solo_activos: soloActivos } }),
  ciudades: (departamento_id: string, soloActivos = true) =>
    api.get<ApiEnvelope<Ciudad[]>>('/catalogos/ciudades', { params: { departamento_id, solo_activos: soloActivos } }),
  importadores: (soloActivos = true) =>
    api.get<ApiEnvelope<Importador[]>>('/catalogos/importadores', { params: { solo_activos: soloActivos } }),
  marcas: () => api.get<ApiEnvelope<Marca[]>>('/catalogos/marcas'),
  // RN-VEH-006/007: crea o reutiliza si ya existe (case-insensitive)
  crearOReusarMarca: (nombre: string) => api.post<ApiEnvelope<Marca>>('/catalogos/marcas', { nombre }),
  lineas: (marca_id?: string) => api.get<ApiEnvelope<Linea[]>>('/catalogos/lineas', { params: { marca_id } }),
  crearOReusarLinea: (marca_id: string, nombre: string) =>
    api.post<ApiEnvelope<Linea>>('/catalogos/lineas', { marca_id, nombre }),
  colores: () => api.get<ApiEnvelope<Color[]>>('/catalogos/colores'),
  crearOReusarColor: (nombre: string) => api.post<ApiEnvelope<Color>>('/catalogos/colores', { nombre }),
  aseguradoras: (soloActivos = true) =>
    api.get<ApiEnvelope<Aseguradora[]>>('/catalogos/aseguradoras', { params: { solo_activos: soloActivos } }),
  tiposRelacion: () => api.get<ApiEnvelope<TipoRelacion[]>>('/catalogos/tipos-relacion'),
}

// ── Aseguradoras y Peritos — administrados desde Parametrización ───────────
export interface Perito { id: string; nombre: string; email: string; telefono: string; aseguradora_id: string; activo: boolean }
export interface PeritoCreate { nombre: string; email: string; telefono: string }
export interface PeritoUpdate { nombre?: string; email?: string; telefono?: string; activo?: boolean }

export const aseguradorasApi = {
  create: (data: AseguradoraCreate) => api.post<ApiEnvelope<Aseguradora>>('/catalogos/aseguradoras', data),
  update: (id: string, data: AseguradoraUpdate) => api.put<ApiEnvelope<Aseguradora>>(`/catalogos/aseguradoras/${id}`, data),
}

export const peritosApi = {
  list: (aseguradoraId: string, soloActivos = false) =>
    api.get<ApiEnvelope<Perito[]>>(`/catalogos/aseguradoras/${aseguradoraId}/peritos`, { params: { solo_activos: soloActivos } }),
  create: (aseguradoraId: string, data: PeritoCreate) =>
    api.post<ApiEnvelope<Perito>>(`/catalogos/aseguradoras/${aseguradoraId}/peritos`, data),
  update: (id: string, data: PeritoUpdate) => api.put<ApiEnvelope<Perito>>(`/catalogos/peritos/${id}`, data),
}

// ── Países, Departamentos y Ciudades — administrados desde Parametrización ─
export const paisesApi = {
  create: (data: PaisCreate) => api.post<ApiEnvelope<Pais>>('/catalogos/paises', data),
  update: (id: string, data: PaisUpdate) => api.put<ApiEnvelope<Pais>>(`/catalogos/paises/${id}`, data),
}

export const departamentosApi = {
  create: (data: DepartamentoCreate) => api.post<ApiEnvelope<Departamento>>('/catalogos/departamentos', data),
  update: (id: string, data: DepartamentoUpdate) => api.put<ApiEnvelope<Departamento>>(`/catalogos/departamentos/${id}`, data),
}

// ── Importadores — administrados desde Parametrización (QA Yasmin #20) ─────
export const importadoresApi = {
  create: (data: ImportadorCreate) => api.post<ApiEnvelope<Importador>>('/catalogos/importadores', data),
  update: (id: string, data: ImportadorUpdate) => api.put<ApiEnvelope<Importador>>(`/catalogos/importadores/${id}`, data),
}

export const ciudadesApi = {
  create: (data: CiudadCreate) => api.post<ApiEnvelope<Ciudad>>('/catalogos/ciudades', data),
  update: (id: string, data: CiudadUpdate) => api.put<ApiEnvelope<Ciudad>>(`/catalogos/ciudades/${id}`, data),
}

// ── Clientes ───────────────────────────────────────────────────────────────
export interface Cliente {
  id: string
  tipo_persona_id: string
  tipo_identificacion_id: string | null
  numero_identificacion: string | null
  digito_verificacion?: string
  razon_social: string
  direccion: string | null
  pais_id: string
  departamento_id: string | null
  ciudad_id: string | null
  indicativo_telefono: string
  telefono: string
  email: string | null
  nombre_contacto?: string
  // WHY (QA Yasmin #2): teléfono de la persona de contacto, no un segundo
  // número del cliente.
  indicativo_contacto_telefono?: string | null
  contacto_telefono?: string | null
  whatsapp_usuario?: string | null
  es_aseguradora: boolean
  datos_completos: boolean
  created_at: string
  updated_at: string
}
export interface ClienteCreate {
  tipo_persona_id: string
  tipo_identificacion_id: string
  numero_identificacion: string
  digito_verificacion?: string
  razon_social: string
  direccion: string
  pais_id: string
  departamento_id: string
  ciudad_id: string
  indicativo_telefono: string
  telefono: string
  email: string
  nombre_contacto?: string
  indicativo_contacto_telefono?: string
  contacto_telefono?: string
  whatsapp_usuario?: string
  es_aseguradora?: boolean
}
export interface ClienteListItem { id: string; numero_identificacion: string | null; razon_social: string; telefono: string; email: string | null; datos_completos: boolean; created_at: string }

export const clientesApi = {
  list: (page = 1, per_page = 50, datos_completos?: boolean) =>
    api.get<PaginatedEnvelope<ClienteListItem>>('/clientes/', { params: { page, per_page, datos_completos } }),
  // RN-CLI-007/RN-CLI-008: buscar por identificación o razón social (CL001-003)
  buscar: (params: { identificacion?: string; razon_social?: string }) =>
    api.get<PaginatedEnvelope<ClienteListItem>>('/clientes/', { params }),
  get: (id: string) => api.get<ApiEnvelope<Cliente>>(`/clientes/${id}`),
  // WHY: consulta apenas se completa el número de identificación (antes de
  // llenar el resto del formulario) para preguntarle al usuario si quiere
  // cargar los datos de un cliente que ya existe con esa identificación.
  verificarExistente: (tipo_identificacion_id: string, numero_identificacion: string) =>
    api.get<ApiEnvelope<Cliente | null>>('/clientes/verificar-existente', {
      params: { tipo_identificacion_id, numero_identificacion },
    }),
  // CL013: si ya existe, el backend responde 200 con el existente (no 201) — ver status en la respuesta
  create: (data: ClienteCreate) => api.post<ApiEnvelope<Cliente>>('/clientes/', data),
  update: (id: string, data: Partial<ClienteCreate>) => api.put<ApiEnvelope<Cliente>>(`/clientes/${id}`, data),
  delete: (id: string) => api.delete<ApiEnvelope<unknown>>(`/clientes/${id}`),
}

// ── Vehículos (Fase 2 CTI) ───────────────────────────────────────────────────
// WHY (QA Yasmin #38, ago 2026): el propietario ya no es una FK obligatoria
// a Cliente — es un registro propio (Propietario) con enlace opcional.
export interface Vehiculo {
  id: string
  propietario_id: string
  patente: string
  vin: string | null
  motor: string | null
  marca_id: string | null
  linea_id: string | null
  color_id: string | null
  año: number | null
  clase_vehiculo_id: string | null
  tipo_carroceria_id: string | null
  combustible_id: string | null
  cilindrada?: string
  kilometraje?: number
  fecha_ultimo_servicio?: string
  proximo_servicio_km?: number
  observaciones?: string
  estado: string
  descripcion_completa: string
  necesita_servicio: boolean
  datos_completos: boolean
  created_at: string
  updated_at: string
}
export interface VehiculoWithCliente extends Vehiculo {
  propietario_nombre: string
  propietario_identificacion: string | null
  propietario_telefono: string | null
  propietario_cliente_id: string | null
}
export interface VehiculoCreate {
  propietario_nombre: string
  propietario_cliente_id?: string | null
  patente: string
  vin: string
  motor: string
  marca_id: string
  linea_id: string
  color_id: string
  año: number
  clase_vehiculo_id: string
  tipo_carroceria_id: string
  combustible_id: string
  cilindrada?: string
  kilometraje?: number
  fecha_ultimo_servicio?: string
  proximo_servicio_km?: number
  observaciones?: string
  estado?: string
}
export interface VehiculoListItem {
  id: string
  propietario_id: string
  patente: string
  color_nombre: string | null
  kilometraje?: number
  estado: string
  descripcion_completa: string
  necesita_servicio: boolean
  datos_completos: boolean
  created_at: string
}

export const vehiculosApi = {
  list: (params?: { page?: number; per_page?: number; cliente_id?: string; datos_completos?: boolean }) =>
    api.get<PaginatedEnvelope<VehiculoListItem>>('/vehiculos/', { params }),
  search: (q: string, campo = 'patente') =>
    api.get<PaginatedEnvelope<VehiculoListItem>>('/vehiculos/search', { params: { q, campo } }),
  // RN-VEH-010: la placa es también el criterio de consulta/recepción
  getByPlaca: (placa: string) => api.get<ApiEnvelope<VehiculoWithCliente>>(`/vehiculos/placa/${placa}`),
  get: (id: string) => api.get<ApiEnvelope<VehiculoWithCliente>>(`/vehiculos/${id}`),
  // VEH002: si la placa ya existe, el backend responde 200 con el existente (no 201)
  create: (data: VehiculoCreate) => api.post<ApiEnvelope<Vehiculo>>('/vehiculos/', data),
  update: (id: string, data: Partial<VehiculoCreate>) => api.put<ApiEnvelope<Vehiculo>>(`/vehiculos/${id}`, data),
  pendientesServicio: () => api.get<PaginatedEnvelope<VehiculoWithCliente>>('/vehiculos/pendientes-servicio'),
}

// ── Registro fotográfico y OCR de vehículo ──────────────────────────────────
export interface VehiculoFoto { id: string; vehiculo_id: string; categoria: string; url: string; created_at: string }
export interface TarjetaPropiedadExtraida {
  placa?: string
  vin?: string
  motor?: string
  marca?: string
  linea?: string
  color?: string
  anio?: number
  clase_vehiculo?: string
  tipo_carroceria?: string
  combustible?: string
  cilindrada?: string
  fecha_matricula?: string
  campos_no_detectados: string[]
}

export const vehiculoFotosApi = {
  list: (vehiculoId: string) => api.get<ApiEnvelope<VehiculoFoto[]>>(`/vehiculos/${vehiculoId}/fotos`),
  upload: (vehiculoId: string, categoria: string, archivo: File) => {
    const formData = new FormData()
    formData.append('archivo', archivo)
    return api.post<ApiEnvelope<VehiculoFoto>>(`/vehiculos/${vehiculoId}/fotos/${categoria}`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  delete: (fotoId: string) => api.delete<ApiEnvelope<{ message: string }>>(`/vehiculos/fotos/${fotoId}`),
}

export const vehiculoOcrApi = {
  extraerTarjetaPropiedad: (archivo: File) => {
    const formData = new FormData()
    formData.append('archivo', archivo)
    return api.post<ApiEnvelope<TarjetaPropiedadExtraida>>('/vehiculos/extraer-tarjeta-propiedad', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
}

export const RUNT_CONSULTA_URL = 'https://portalpublico.runt.gov.co/#/consulta-vehiculo/consulta/consulta-ciudadana'

// ── Productos ──────────────────────────────────────────────────────────────
// WHY: linea_producto/tipo_producto/unidad_medida/categoria/marca son el
// NOMBRE del maestro (para mostrar), *_id es la referencia real — los
// maestros se administran desde Parametrización (catalogosInventarioApi).
// Los *_id solo vienen en el detalle (ProductoResponse), no en el listado
// (ProductoListItem) — quedan opcionales por eso.
export interface Producto { id: string; tipo_producto: string; tipo_producto_id?: string; descripcion: string; unidad_medida: string; unidad_medida_id?: string; precio_venta: string; stock_actual: number; stock_reservado: number; stock_disponible: number; necesita_reabastecimiento: boolean; categoria?: string; categoria_id?: string; marca?: string; marca_id?: string; linea_producto: string; linea_producto_id?: string; afecto_impuesto: boolean; control_stock: boolean; stock_minimo?: number }
export interface ProductoCreate { linea_producto_id: string; tipo_producto_id: string; descripcion: string; unidad_medida_id: string; precio_venta: number; precio_compra?: number; stock_actual?: number; stock_minimo?: number; categoria_id?: string; marca_id?: string }

export const productosApi = {
  list: (params?: { page?: number; per_page?: number; categoria?: string; solo_con_stock?: boolean }) =>
    api.get<PaginatedEnvelope<Producto>>('/productos/', { params }),
  search: (q: string) => api.get<PaginatedEnvelope<Producto>>('/productos/search', { params: { q } }),
  bajoStock: () => api.get<PaginatedEnvelope<Producto>>('/productos/bajo-stock'),
  get: (id: string) => api.get<ApiEnvelope<Producto>>(`/productos/${id}`),
  create: (data: ProductoCreate) => api.post<ApiEnvelope<Producto>>('/productos/', data),
  update: (id: string, data: Partial<ProductoCreate>) => api.put<ApiEnvelope<Producto>>(`/productos/${id}`, data),
  updateStock: (id: string, cantidad: number, tipo: 'entrada' | 'salida' | 'ajuste', motivo?: string) =>
    api.put<ApiEnvelope<Producto>>(`/productos/${id}/stock`, { cantidad, tipo_movimiento: tipo, motivo }),
}

// ── Parametrización — maestros de inventario y de vehículo ──────────────────
// WHY: mismo shape (nombre+activo) y mismo CRUD para los 5 maestros de
// Producto y los 4 catálogos de clasificación de Vehículo — un solo factory
// parametrizado por base path, en vez de repetirlo por dominio.
export interface CatalogoInventarioItem { id: string; nombre: string; activo: boolean; created_at: string }
export interface FilaOmitidaCsv { fila: number; nombre: string | null; motivo: string }
export interface ImportarCsvResultado { creados: number; omitidos: FilaOmitidaCsv[] }

function crearCatalogoApi(basePath: string, recurso: string) {
  return {
    list: (soloActivos = true) =>
      api.get<ApiEnvelope<CatalogoInventarioItem[]>>(`${basePath}/${recurso}`, { params: { solo_activos: soloActivos } }),
    create: (nombre: string) =>
      api.post<ApiEnvelope<CatalogoInventarioItem>>(`${basePath}/${recurso}`, { nombre }),
    update: (id: string, data: { nombre?: string; activo?: boolean }) =>
      api.put<ApiEnvelope<CatalogoInventarioItem>>(`${basePath}/${recurso}/${id}`, data),
    // WHY: responseType 'blob' — igual que documentosApi.descargarPdf, la
    // descarga necesita el header Authorization (Bearer en localStorage),
    // así que no puede ser un <a href> directo al endpoint.
    exportarCsv: () => api.get<Blob>(`${basePath}/${recurso}/exportar-csv`, { responseType: 'blob' }),
    importarCsv: (archivo: File) => {
      const formData = new FormData()
      formData.append('archivo', archivo)
      return api.post<ApiEnvelope<ImportarCsvResultado>>(`${basePath}/${recurso}/importar-csv`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
    },
  }
}
const crearCatalogoInventarioApi = (recurso: string) => crearCatalogoApi('/catalogos-inventario', recurso)
const crearCatalogoVehiculoApi = (recurso: string) => crearCatalogoApi('/catalogos-vehiculo', recurso)

export const catalogosInventarioApi = {
  marcas: crearCatalogoInventarioApi('marcas'),
  lineas: crearCatalogoInventarioApi('lineas'),
  tipos: crearCatalogoInventarioApi('tipos'),
  categorias: crearCatalogoInventarioApi('categorias'),
  unidadesMedida: crearCatalogoInventarioApi('unidades-medida'),
}

export const vehiculoCatalogosApi = {
  clasesVehiculo: crearCatalogoVehiculoApi('clases'),
  tiposCarroceria: crearCatalogoVehiculoApi('tipos-carroceria'),
  combustibles: crearCatalogoVehiculoApi('combustibles'),
  transmisiones: crearCatalogoVehiculoApi('transmisiones'),
}

// ── Parametrización — usuarios del sistema (admin-only) ─────────────────────
export interface Usuario { id: string; username: string; email: string; nombre_completo: string; is_active: boolean; is_admin: boolean; concesionario_id?: string | null; created_at: string }
export interface UsuarioCreate { username: string; email: string; password: string; nombre_completo: string; is_admin?: boolean; concesionario_id?: string | null }
export interface UsuarioUpdate { email?: string; nombre_completo?: string; is_active?: boolean; is_admin?: boolean; concesionario_id?: string | null }

export const usuariosApi = {
  list: (params?: { page?: number; per_page?: number }) =>
    api.get<PaginatedEnvelope<Usuario>>('/usuarios', { params }),
  create: (data: UsuarioCreate) => api.post<ApiEnvelope<Usuario>>('/usuarios', data),
  update: (id: string, data: UsuarioUpdate) => api.put<ApiEnvelope<Usuario>>(`/usuarios/${id}`, data),
  deactivate: (id: string) => api.delete<ApiEnvelope<{ message: string }>>(`/usuarios/${id}`),
  reactivate: (id: string) => api.post<ApiEnvelope<{ message: string }>>(`/usuarios/${id}/reactivar`),
}

// ── Parametrización — Concesionarios (multi-tenancy, Fase A) ────────────────
export interface Concesionario { id: string; codigo_concesionario: string; nombre: string; direccion?: string | null; created_at: string }
export interface ConcesionarioCreate { codigo_concesionario: string; nombre: string; direccion?: string }

export const concesionariosApi = {
  list: (params?: { page?: number; per_page?: number }) =>
    api.get<PaginatedEnvelope<Concesionario>>('/concesionarios/', { params }),
  get: (id: string) => api.get<ApiEnvelope<Concesionario>>(`/concesionarios/${id}`),
  create: (data: ConcesionarioCreate) => api.post<ApiEnvelope<Concesionario>>('/concesionarios/', data),
  update: (id: string, data: Partial<ConcesionarioCreate>) => api.put<ApiEnvelope<Concesionario>>(`/concesionarios/${id}`, data),
  delete: (id: string) => api.delete<ApiEnvelope<{ message: string }>>(`/concesionarios/${id}`),
  reactivate: (id: string) => api.post<ApiEnvelope<{ message: string }>>(`/concesionarios/${id}/reactivate`),
}

// ── Parametrización — encabezado/pie de página/logo/datos de la empresa en los PDF ──
export interface ConfiguracionDocumentos {
  id: string
  nombre_empresa: string
  nit: string | null
  direccion: string | null
  telefono: string | null
  pie_pagina: string | null
  logo_url: string | null
  updated_at: string
}
export interface ConfiguracionDocumentosUpdate {
  nombre_empresa?: string
  nit?: string
  direccion?: string
  telefono?: string
  pie_pagina?: string
}

export const configuracionDocumentosApi = {
  get: () => api.get<ApiEnvelope<ConfiguracionDocumentos>>('/configuracion-documentos'),
  update: (data: ConfiguracionDocumentosUpdate) =>
    api.put<ApiEnvelope<ConfiguracionDocumentos>>('/configuracion-documentos', data),
  subirLogo: (archivo: Blob) => {
    const formData = new FormData()
    formData.append('archivo', archivo, 'logo.png')
    return api.post<ApiEnvelope<ConfiguracionDocumentos>>('/configuracion-documentos/logo', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  quitarLogo: () => api.delete<ApiEnvelope<ConfiguracionDocumentos>>('/configuracion-documentos/logo'),
}

// WHY (multimarcas): marcar una marca de vehículo como "propia" habilita su
// logo en los 7 formatos PDF, junto al logo de la empresa (ver
// DocumentoService._contexto_base). Distinto de catalogosApi.marcas (solo
// lectura/creación al vuelo) — estos endpoints son admin-only.
export const marcasVehiculoApi = {
  actualizar: (id: string, data: { es_propia?: boolean; importador_id?: string | null }) =>
    api.put<ApiEnvelope<Marca>>(`/catalogos/marcas/${id}`, data),
  subirLogo: (id: string, archivo: Blob) => {
    const formData = new FormData()
    formData.append('archivo', archivo, 'logo.png')
    return api.post<ApiEnvelope<Marca>>(`/catalogos/marcas/${id}/logo`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  quitarLogo: (id: string) => api.delete<ApiEnvelope<Marca>>(`/catalogos/marcas/${id}/logo`),
  // WHY: hard-delete (Marca de vehículo no tiene campo activo) — el backend
  // rechaza (409) si hay vehículos registrados con esta marca.
  eliminar: (id: string) => api.delete<ApiEnvelope<{ message: string }>>(`/catalogos/marcas/${id}`),
}

// ── Servicios (catálogo) ───────────────────────────────────────────────────
export interface Servicio { id: string; codigo_servicio: string; nombre: string; descripcion: string; categoria: string; precio_mano_obra: string; tiempo_estimado_horas: string; activo: boolean; nivel_complejidad: string; es_mantenimiento_preventivo: boolean }
export interface ServicioCreate { nombre: string; descripcion: string; categoria: string; precio_mano_obra: number; tiempo_estimado_horas: number; nivel_complejidad?: string }

export const serviciosApi = {
  list: (params?: { page?: number; categoria?: string; activo?: boolean }) =>
    api.get<PaginatedEnvelope<Servicio>>('/servicios/', { params }),
  search: (q: string) => api.get<PaginatedEnvelope<Servicio>>('/servicios/search', { params: { q } }),
  get: (id: string) => api.get<ApiEnvelope<Servicio>>(`/servicios/${id}`),
  create: (data: ServicioCreate) => api.post<ApiEnvelope<Servicio>>('/servicios/', data),
  update: (id: string, data: Partial<ServicioCreate>) => api.put<ApiEnvelope<Servicio>>(`/servicios/${id}`, data),
  delete: (id: string) => api.delete<ApiEnvelope<unknown>>(`/servicios/${id}`),
}

// ── Empleados ──────────────────────────────────────────────────────────────
export type TipoTecnico = 'interno' | 'externo'
export interface Empleado { id: string; codigo_empleado: string; nombre_completo: string; cargo: string; especialidades?: string; tipo_tecnico: TipoTecnico; activo: boolean; puede_recibir_ordenes: boolean; seniority_id?: string | null; seniority_nombre?: string | null; seniority_porcentaje_comision?: string | null }
export interface EmpleadoCreate { codigo_empleado: string; cedula: string; nombre_completo: string; cargo: string; especialidades?: string; tipo_tecnico?: TipoTecnico; fecha_ingreso: string; seniority_id?: string | null; activo?: boolean }

export const empleadosApi = {
  list: (params?: { page?: number; activo?: boolean; cargo?: string }) =>
    api.get<PaginatedEnvelope<Empleado>>('/empleados/', { params }),
  disponibles: () => api.get<PaginatedEnvelope<Empleado>>('/empleados/disponibles'),
  get: (id: string) => api.get<ApiEnvelope<Empleado>>(`/empleados/${id}`),
  create: (data: EmpleadoCreate) => api.post<ApiEnvelope<Empleado>>('/empleados/', data),
  update: (id: string, data: Partial<EmpleadoCreate>) => api.put<ApiEnvelope<Empleado>>(`/empleados/${id}`, data),
  delete: (id: string) => api.delete<ApiEnvelope<unknown>>(`/empleados/${id}`),
}

// ── Parametrización — Seniority (niveles + % de comisión) ───────────────────
export interface Seniority { id: string; nombre: string; porcentaje_comision: string; activo: boolean }
export interface SeniorityUpdate { nombre?: string; porcentaje_comision?: number; activo?: boolean }

export const seniorityApi = {
  list: (soloActivos = false) =>
    api.get<ApiEnvelope<Seniority[]>>('/seniority', { params: { solo_activos: soloActivos } }),
  create: (nombre: string, porcentaje_comision: number) =>
    api.post<ApiEnvelope<Seniority>>('/seniority', { nombre, porcentaje_comision }),
  update: (id: string, data: SeniorityUpdate) =>
    api.put<ApiEnvelope<Seniority>>(`/seniority/${id}`, data),
}

// ── Proveedores ────────────────────────────────────────────────────────────
export interface Proveedor { id: string; codigo_proveedor: string; razon_social: string; tipo_proveedor: string; telefono?: string; email?: string; calificacion?: number; contacto?: string; direccion?: string; sitio_web?: string; created_at: string }
export interface ProveedorCreate { codigo_proveedor: string; razon_social: string; tipo_proveedor: string; identificacion_tributaria?: string; documento_identidad?: string; telefono?: string; fax?: string; email?: string; direccion?: string; ubicacion?: string; contacto?: string; sitio_web?: string; condiciones_pago?: string; calificacion?: number; notas?: string }

export const proveedoresApi = {
  list: (params?: { page?: number; per_page?: number; tipo_proveedor?: string }) =>
    api.get<PaginatedEnvelope<Proveedor>>('/proveedores/', { params }),
  search: (q: string) => api.get<PaginatedEnvelope<Proveedor>>('/proveedores/search', { params: { q } }),
  get: (id: string) => api.get<ApiEnvelope<Proveedor>>(`/proveedores/${id}`),
  create: (data: ProveedorCreate) => api.post<ApiEnvelope<Proveedor>>('/proveedores/', data),
  update: (id: string, data: Partial<ProveedorCreate>) => api.put<ApiEnvelope<Proveedor>>(`/proveedores/${id}`, data),
  delete: (id: string) => api.delete<ApiEnvelope<unknown>>(`/proveedores/${id}`),
}

// ── Bodegas — Fase 10 CTI v2 (RN-BOD) ───────────────────────────────────────
export interface Bodega { id: string; codigo_bodega: string; nombre: string; direccion?: string; responsable?: string; created_at: string }
export interface BodegaCreate { codigo_bodega: string; nombre: string; direccion?: string; responsable?: string }
export interface ProductoBodegaStockItem { producto_id: string; producto_descripcion: string; stock_actual: number; costo_promedio: string | null }

export const bodegasApi = {
  list: (params?: { page?: number; per_page?: number }) =>
    api.get<PaginatedEnvelope<Bodega>>('/bodegas/', { params }),
  get: (id: string) => api.get<ApiEnvelope<Bodega>>(`/bodegas/${id}`),
  stock: (id: string) => api.get<ApiEnvelope<ProductoBodegaStockItem[]>>(`/bodegas/${id}/stock`),
  create: (data: BodegaCreate) => api.post<ApiEnvelope<Bodega>>('/bodegas/', data),
  update: (id: string, data: Partial<BodegaCreate>) => api.put<ApiEnvelope<Bodega>>(`/bodegas/${id}`, data),
  delete: (id: string) => api.delete<ApiEnvelope<unknown>>(`/bodegas/${id}`),
}

// ── Nota de Entrada por Compra — Fase 10.3 CTI v2 (RN-ENT) ──────────────────
export interface NotaEntradaItemCreate { producto_id: string; cantidad: number; costo_unitario: number }
export interface NotaEntradaCreate {
  tipo_compra: 'nacional' | 'importacion'; proveedor_id: string; bodega_id: string
  orden_id?: string; numero_factura?: string; observaciones?: string; items: NotaEntradaItemCreate[]
}
export interface NotaEntradaItemResponse { id: string; producto_id: string; producto_descripcion: string; cantidad: number; costo_unitario: string }
export interface NotaEntradaResponse {
  id: string; numero_nota: string; tipo_compra: string
  proveedor_id: string; proveedor_nombre: string; bodega_id: string; bodega_nombre: string
  orden_id?: string | null; numero_factura?: string | null; observaciones?: string | null
  items: NotaEntradaItemResponse[]; created_at: string
}
export interface NotaEntradaListItem {
  id: string; numero_nota: string; tipo_compra: string
  proveedor_nombre: string; bodega_nombre: string; total_items: number; valor_total: string; created_at: string
}

export const notasEntradaApi = {
  list: (params?: { page?: number; per_page?: number }) =>
    api.get<PaginatedEnvelope<NotaEntradaListItem>>('/inventario/notas-entrada/', { params }),
  get: (id: string) => api.get<ApiEnvelope<NotaEntradaResponse>>(`/inventario/notas-entrada/${id}`),
  create: (data: NotaEntradaCreate) => api.post<ApiEnvelope<NotaEntradaResponse>>('/inventario/notas-entrada/', data),
}

// ── Nota de Salida — Fase 10.5 CTI v2 (RN-SAL) ──────────────────────────────
export interface NotaSalidaItemResponse { id: string; producto_id: string; producto_descripcion: string; cantidad_solicitada: number; cantidad_entregada: number }
export interface NotaSalidaResponse { id: string; orden_id: string; numero_nota: string; estado: string; items: NotaSalidaItemResponse[]; created_at: string }

export const notasSalidaApi = {
  get: (ordenId: string) => api.get<ApiEnvelope<NotaSalidaResponse>>(`/ordenes/${ordenId}/notas-salida`),
  generar: (ordenId: string) => api.post<ApiEnvelope<NotaSalidaResponse>>(`/ordenes/${ordenId}/notas-salida`),
  entregar: (ordenId: string, itemId: string, bodegaId: string, cantidad: number) =>
    api.post<ApiEnvelope<NotaSalidaItemResponse>>(
      `/ordenes/${ordenId}/notas-salida/items/${itemId}/entregar`, { bodega_id: bodegaId, cantidad }
    ),
}

// ── Otros Movimientos de Entrada/Salida — Fase 10.4/10.6 CTI v2 (RN-MEN/RN-OMS)
export type SubtipoMovimientoEntrada =
  | 'inventario_inicial' | 'ajuste_positivo' | 'traslado_recibido' | 'devolucion'
  | 'obsequio_entrada' | 'prestamo_recibido' | 'aprovechamiento_entrada'
export type SubtipoMovimientoSalida =
  | 'ajuste_negativo' | 'traslado_enviado' | 'obsequio_salida'
  | 'prestamo_devolucion' | 'aprovechamiento_salida' | 'obsolescencia'

export interface MovimientoEntradaCreate {
  subtipo: SubtipoMovimientoEntrada; producto_id: string; bodega_id: string; cantidad: number
  costo_unitario?: number; motivo?: string; referencia_movimiento_id?: string; nota_salida_item_id?: string
}
export interface MovimientoSalidaCreate {
  subtipo: SubtipoMovimientoSalida; producto_id: string; bodega_id: string; cantidad: number
  motivo?: string; bodega_destino_id?: string; referencia_movimiento_id?: string
}
export interface MovimientoInventarioResponse {
  id: string; tipo: string; subtipo: string; producto_id: string; bodega_id: string; bodega_destino_id?: string | null
  cantidad: number; costo_unitario: string | null; saldo_posterior: number
  referencia_tipo?: string | null; referencia_id?: string | null; observaciones?: string | null; created_at: string
}

export const movimientosInventarioApi = {
  registrarEntrada: (data: MovimientoEntradaCreate) =>
    api.post<ApiEnvelope<MovimientoInventarioResponse>>('/inventario/movimientos-entrada', data),
  registrarSalida: (data: MovimientoSalidaCreate) =>
    api.post<ApiEnvelope<MovimientoInventarioResponse>>('/inventario/movimientos-salida', data),
}

// ── Kardex — Fase 10.7 CTI v2 (RN-KDX) ──────────────────────────────────────
export interface KardexMovimientoItem {
  id: string; fecha: string; tipo: string; subtipo: string; cantidad: number
  costo_unitario: string | null; saldo_posterior: number; referencia_tipo?: string | null; observaciones?: string | null
}
export interface KardexSubtotalMensual { anio: number; mes: number; total_entradas: number; total_salidas: number; saldo_final_mes: number }
export interface KardexProductoGrupo {
  producto_id: string; producto_descripcion: string; movimientos: KardexMovimientoItem[]
  subtotales_mensuales: KardexSubtotalMensual[]; total_entradas: number; total_salidas: number
  saldo_final: number; costo_promedio_actual: string | null; valor_total: string
}
export interface KardexReporte { bodega_id: string; bodega_nombre: string; desde?: string | null; hasta?: string | null; productos: KardexProductoGrupo[] }

export const kardexApi = {
  reporte: (params: { bodega_id: string; producto_id?: string; desde?: string; hasta?: string }) =>
    api.get<ApiEnvelope<KardexReporte>>('/inventario/kardex', { params }),
}

// ── Citas ──────────────────────────────────────────────────────────────────
export interface Cita {
  id: string
  cliente_id: string
  vehiculo_id: string
  servicio_id: string
  tecnico_id?: string
  fecha_hora: string
  duracion_estimada_horas: number
  estado: string
  motivo_consulta?: string
  notas_especiales?: string
  motivo_cancelacion?: string
  puede_cancelar: boolean
  confirmada_cliente: boolean
  cliente_nombre: string
  vehiculo_descripcion: string
  servicio_nombre: string
  tecnico_nombre?: string
}
export interface CitaCreate { cliente_id: string; vehiculo_id: string; servicio_id: string; fecha_hora: string; duracion_estimada_horas: number; motivo_consulta?: string; tecnico_id?: string }
export interface DisponibilidadSlot { hora_inicio: string; hora_fin: string; disponible: boolean }

export const citasApi = {
  list: (params?: { page?: number; per_page?: number; estado?: string; fecha_desde?: string; fecha_hasta?: string; cliente_id?: string }) =>
    api.get<PaginatedEnvelope<Cita>>('/citas/', { params }),
  hoy: () => api.get<PaginatedEnvelope<Cita>>('/citas/hoy'),
  disponibilidad: (fecha: string, tecnico_id?: string) =>
    api.get<ApiEnvelope<DisponibilidadSlot[]>>('/citas/disponibilidad', { params: { fecha, tecnico_id } }),
  get: (id: string) => api.get<ApiEnvelope<Cita>>(`/citas/${id}`),
  create: (data: CitaCreate) => api.post<ApiEnvelope<Cita>>('/citas/', data),
  update: (id: string, data: Partial<CitaCreate>) => api.put<ApiEnvelope<Cita>>(`/citas/${id}`, data),
  confirmar: (id: string) => api.post<ApiEnvelope<Cita>>(`/citas/${id}/confirmar`),
  cancelar: (id: string, motivo: string) => api.post<ApiEnvelope<Cita>>(`/citas/${id}/cancelar`, { motivo_cancelacion: motivo }),
  completar: (id: string) => api.post<ApiEnvelope<Cita>>(`/citas/${id}/completar`),
  reprogramar: (id: string, data: { nueva_fecha_hora: string; nuevo_tecnico_id?: string; motivo?: string }) =>
    api.post<ApiEnvelope<Cita>>(`/citas/${id}/reprogramar`, data),
}

// ── Órdenes de trabajo (Fase 3 CTI — Recepción) ─────────────────────────────
export interface Orden {
  id: string
  numero_orden: string
  cliente_id: string
  vehiculo_id: string
  asesor_posventa_id: string
  estado: string
  motivo_ingreso: string
  operaciones_sugeridas?: string | null
  motivo_excepcion_km?: string
  fecha_vencimiento_soat: string
  fecha_vencimiento_tecnomecanica: string
  fecha_matricula?: string
  tipo_ingreso: string
  subtipo_mantenimiento?: string
  aseguradora_id?: string
  perito_id?: string
  identificador_siniestro?: string
  numero_poliza?: string
  requiere_inventario_ingreso: boolean
  total_general: string
  total_mano_obra: string
  total_repuestos: string
  tecnico_id?: string
  jefe_taller_id?: string
  requiere_prueba_ruta: boolean
  fecha_inspeccion?: string | null
  created_at: string
  servicios?: OrdenServicioItem[]
  productos?: OrdenProductoItem[]
}
export interface OrdenListItem {
  id: string
  numero_orden: string
  cliente_id: string
  vehiculo_id: string
  estado: string
  total_general: string
  created_at: string
  vehiculo_placa: string
  cliente_nombre: string
}
export interface OrdenServicioItem { id: string; servicio_id: string; nombre: string; cantidad: string; precio_unitario: string; estado: string }
export interface OrdenProductoItem { id: string; producto_id: string; descripcion: string; cantidad: string; precio_unitario: string }
export interface SintomaOperacionItem { descripcion: string; categoria?: string }
export interface TerceroAsociacion { nombre: string; documento_identidad?: string; telefono?: string; tipo_relacion_id: string }
export interface OrdenCreate {
  cliente_id: string
  vehiculo_id: string
  asesor_posventa_id: string
  motivo_ingreso: string
  operaciones_sugeridas?: string
  kilometraje_ingreso?: number
  motivo_excepcion_km?: string
  fecha_vencimiento_soat: string
  fecha_vencimiento_tecnomecanica: string
  fecha_matricula?: string
  tipo_ingreso?: string
  subtipo_mantenimiento?: string
  aseguradora_id?: string
  perito_id?: string
  identificador_siniestro?: string
  numero_poliza?: string
  requiere_inventario_ingreso?: boolean
  terceros?: TerceroAsociacion[]
  sintomas?: SintomaOperacionItem[]
  operaciones_solicitadas?: SintomaOperacionItem[]
  tecnico_id?: string
  cita_id?: string
}

export const ordenesApi = {
  list: (params?: { page?: number; estado?: string; cliente_id?: string; tecnico_id?: string; vehiculo_id?: string; q?: string }) =>
    api.get<PaginatedEnvelope<OrdenListItem>>('/ordenes/', { params }),
  activas: () => api.get<ApiEnvelope<OrdenListItem[]>>('/ordenes/activas'),
  porNumero: (numero: string) => api.get<ApiEnvelope<Orden>>(`/ordenes/numero/${numero}`),
  get: (id: string) => api.get<ApiEnvelope<Orden>>(`/ordenes/${id}`),
  create: (data: OrdenCreate) => api.post<ApiEnvelope<Orden>>('/ordenes/', data),
  update: (id: string, data: Partial<OrdenCreate>) => api.put<ApiEnvelope<Orden>>(`/ordenes/${id}`, data),
  cambiarEstado: (id: string, nuevo_estado: string, observaciones?: string) =>
    api.post<ApiEnvelope<Orden>>(`/ordenes/${id}/estado`, { nuevo_estado, observaciones }),
  agregarServicio: (id: string, servicio_id: string, cantidad = 1) =>
    api.post<ApiEnvelope<Orden>>(`/ordenes/${id}/servicios`, { servicio_id, cantidad }),
  agregarProducto: (id: string, producto_id: string, cantidad: number) =>
    api.post<ApiEnvelope<Orden>>(`/ordenes/${id}/productos`, { producto_id, cantidad }),
  quitarProducto: (id: string, ordenProductoId: string) =>
    api.delete<ApiEnvelope<Orden>>(`/ordenes/${id}/productos/${ordenProductoId}`),
  autorizar: (id: string) => api.post<ApiEnvelope<Orden>>(`/ordenes/${id}/autorizar`),
  // Fase 5.1/5.3 CTI — Inspección y Asignación de Técnico (separadas, auditoría v2)
  inspeccionar: (id: string, data: { jefe_taller_id?: string; requiere_prueba_ruta: boolean; observaciones_inspeccion?: string }) =>
    api.post<ApiEnvelope<Orden>>(`/ordenes/${id}/inspeccionar`, data),
  asignarTecnico: (id: string, data: { tecnico_id: string }) =>
    api.put<ApiEnvelope<Orden>>(`/ordenes/${id}/asignar`, data),
}

export interface SintomaSolicitud {
  id: string
  orden_id: string
  descripcion_problema: string
  categoria?: string
  tipo_registro: string
  origen: string
  estado: string
  notas_tecnico?: string
  created_at: string
}

// WHY: mismo orden y nombres que CAMPOS_ACCESORIO/LABEL_ACCESORIO en
// src/schemas/recepcion.py — un solo lugar para no desincronizar labels.
export const ACCESORIOS_INVENTARIO: { campo: keyof InventarioRecepcionInput; label: string }[] = [
  { campo: 'encendedor', label: 'Encendedor' }, { campo: 'cenicero', label: 'Cenicero' },
  { campo: 'radio', label: 'Radio' }, { campo: 'parlantes', label: 'Parlantes' },
  { campo: 'documentos', label: 'Documentos' }, { campo: 'copas', label: 'Copas' },
  { campo: 'espejos', label: 'Espejos' }, { campo: 'gato', label: 'Gato' },
  { campo: 'herramientas', label: 'Herramientas' }, { campo: 'tapetes', label: 'Tapetes' },
  { campo: 'extintor', label: 'Extintor' }, { campo: 'llanta_repuesto', label: 'Llanta de repuesto' },
  { campo: 'manuales', label: 'Manuales' }, { campo: 'llavero_llaves', label: 'Llavero / llaves' },
  { campo: 'tapacombustible', label: 'Tapa combustible' }, { campo: 'exploradoras', label: 'Exploradoras' },
  { campo: 'reloj', label: 'Reloj' }, { campo: 'botiquin', label: 'Botiquín' },
  { campo: 'llave_pernos', label: 'Llave de pernos' }, { campo: 'plumillas', label: 'Plumillas' },
  { campo: 'triangulos', label: 'Triángulos' }, { campo: 'antena', label: 'Antena' },
]
export const ZONAS_VEHICULO = ['izquierda', 'superior', 'derecha', 'trasera', 'frontal'] as const
export const CODIGOS_DANO = ['R', 'S', 'C', 'M', 'D', 'P'] as const
export interface InventarioDano { id: string; zona: string; codigo: string; descripcion: string | null }
export interface InventarioDanoInput { zona: string; codigo: string; descripcion?: string }
export interface InventarioZonaFoto { id: string; url: string; created_at: string }
export interface InventarioZona { id: string; zona: string; fotos: InventarioZonaFoto[] }
export const CATEGORIAS_FOTO_GENERAL = ['interior', 'asientos', 'motor', 'detalles', 'kilometraje'] as const
export interface InventarioFotoGeneral { id: string; categoria: string; url: string; created_at: string }
export interface InventarioRecepcion {
  id: string
  orden_id: string
  nivel_combustible: number | null
  porcentaje_desgaste_llantas: number | null
  observaciones_generales: string | null
  recibido_por: string | null
  danos: InventarioDano[]
  encendedor: boolean | null; cenicero: boolean | null; radio: boolean | null; parlantes: boolean | null
  documentos: boolean | null; copas: boolean | null; espejos: boolean | null; gato: boolean | null
  herramientas: boolean | null; tapetes: boolean | null; extintor: boolean | null; llanta_repuesto: boolean | null
  manuales: boolean | null; llavero_llaves: boolean | null; tapacombustible: boolean | null
  exploradoras: boolean | null; reloj: boolean | null; botiquin: boolean | null; llave_pernos: boolean | null
  plumillas: boolean | null; triangulos: boolean | null; antena: boolean | null
  zonas: InventarioZona[]
  fotos_generales: InventarioFotoGeneral[]
  video_url: string | null
  finalizado: boolean
  fecha_finalizacion: string | null
  created_at: string
}
export type InventarioRecepcionInput = Partial<Omit<InventarioRecepcion, 'id' | 'orden_id' | 'danos' | 'zonas' | 'fotos_generales' | 'video_url' | 'finalizado' | 'fecha_finalizacion' | 'created_at'>> & {
  danos?: InventarioDanoInput[]
}

export const recepcionApi = {
  listarSintomas: (ordenId: string) => api.get<ApiEnvelope<SintomaSolicitud[]>>(`/ordenes/${ordenId}/sintomas`),
  agregarSintoma: (ordenId: string, data: { descripcion_problema: string; categoria?: string; tipo_registro?: string; origen?: string }) =>
    api.post<ApiEnvelope<SintomaSolicitud>>(`/ordenes/${ordenId}/sintomas`, data),
  getInventario: (ordenId: string) => api.get<ApiEnvelope<InventarioRecepcion>>(`/ordenes/${ordenId}/inventario-recepcion`),
  registrarInventario: (ordenId: string, data: InventarioRecepcionInput) =>
    api.post<ApiEnvelope<InventarioRecepcion>>(`/ordenes/${ordenId}/inventario-recepcion`, data),
  finalizarInventario: (ordenId: string) =>
    api.post<ApiEnvelope<InventarioRecepcion>>(`/ordenes/${ordenId}/inventario-recepcion/finalizar`),
  subirFotoZona: (ordenId: string, zona: string, archivo: Blob) => {
    const formData = new FormData()
    formData.append('archivo', archivo, 'foto.jpg')
    return api.post<ApiEnvelope<InventarioZonaFoto>>(`/ordenes/${ordenId}/inventario-recepcion/zonas/${zona}/fotos`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  eliminarFotoZona: (ordenId: string, fotoId: string) =>
    api.delete<ApiEnvelope<{ message: string }>>(`/ordenes/${ordenId}/inventario-recepcion/fotos/${fotoId}`),
  subirFotoGeneral: (ordenId: string, categoria: string, archivo: Blob) => {
    const formData = new FormData()
    formData.append('archivo', archivo, 'foto.jpg')
    return api.post<ApiEnvelope<InventarioFotoGeneral>>(`/ordenes/${ordenId}/inventario-recepcion/fotos-generales/${categoria}`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  eliminarFotoGeneral: (ordenId: string, fotoId: string) =>
    api.delete<ApiEnvelope<{ message: string }>>(`/ordenes/${ordenId}/inventario-recepcion/fotos-generales/${fotoId}`),
  subirVideo: (ordenId: string, archivo: Blob, nombre: string) => {
    const formData = new FormData()
    formData.append('archivo', archivo, nombre)
    return api.post<ApiEnvelope<InventarioRecepcion>>(`/ordenes/${ordenId}/inventario-recepcion/video`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  eliminarVideo: (ordenId: string) =>
    api.delete<ApiEnvelope<{ message: string }>>(`/ordenes/${ordenId}/inventario-recepcion/video`),
}

// ── Cotización — aprobación del cliente por línea vía link mágico ──────────
export interface CotizacionLineaManoObra { id: string; descripcion: string; valor_final_aplicado: string; aprobado_cliente: boolean | null; version: number; ejecutor_id: string | null }
export interface CotizacionLineaProducto { id: string; descripcion: string; cantidad: string; precio_unitario: string; subtotal: string; aprobado_cliente: boolean | null; version: number }
export interface CotizacionLineaServicio { id: string; descripcion: string; cantidad: string; precio_unitario: string; subtotal: string; aprobado_cliente: boolean | null; version: number; ejecutor_id: string | null }
export interface CotizacionResumen {
  numero_orden: string
  estado_orden: string
  version_cotizacion: number
  mano_obra: CotizacionLineaManoObra[]
  servicios: CotizacionLineaServicio[]
  productos: CotizacionLineaProducto[]
  total_mano_obra: string
  total_repuestos: string
  token_activo: string | null
  url_activa: string | null
  fecha_expiracion_activa: string | null
}
export interface CompartirCotizacionResponse { token: string; url: string; fecha_expiracion: string }

// WHY: endpoints autenticados del asesor — viven bajo /ordenes/{id}/cotizacion,
// separados de portalClienteApi (sin auth) que ve el cliente final.
export const cotizacionApi = {
  resumen: (ordenId: string) => api.get<ApiEnvelope<CotizacionResumen>>(`/ordenes/${ordenId}/cotizacion`),
  compartir: (ordenId: string) => api.post<ApiEnvelope<CompartirCotizacionResponse>>(`/ordenes/${ordenId}/cotizacion/compartir`),
  nuevaVersion: (ordenId: string) => api.post<ApiEnvelope<CotizacionResumen>>(`/ordenes/${ordenId}/cotizacion/nueva-version`),
}

// WHY: Fase 9 CTI v2 (RN-PLA) — asignación de ejecutor por línea de mano de
// obra/servicio ya aprobada. Alcance incremental: no hay entidad "Orden de
// Trabajo" separada, solo el gate RN-PLA-014 en ordenesApi.cambiarEstado
// ('aprobada' -> 'en_reparacion').
export const planificacionApi = {
  asignarEjecutorManoObra: (ordenId: string, manoObraId: string, ejecutorId: string) =>
    api.post<ApiEnvelope<{ id: string; ejecutor_id: string | null }>>(
      `/ordenes/${ordenId}/planificacion/mano-obra/${manoObraId}/ejecutor`, { ejecutor_id: ejecutorId }
    ),
  asignarEjecutorServicio: (ordenId: string, servicioId: string, ejecutorId: string) =>
    api.post<ApiEnvelope<{ id: string; ejecutor_id: string | null }>>(
      `/ordenes/${ordenId}/planificacion/servicios/${servicioId}/ejecutor`, { ejecutor_id: ejecutorId }
    ),
}

export interface CotizacionPublica {
  numero_orden: string
  cliente_nombre: string
  vehiculo_descripcion: string
  motivo_ingreso: string
  mano_obra: CotizacionLineaManoObra[]
  servicios: CotizacionLineaServicio[]
  productos: CotizacionLineaProducto[]
  total_mano_obra: string
  total_repuestos: string
  ya_confirmada: boolean
  fecha_expiracion: string
}
export interface LineaAprobacion { tipo: 'mano_obra' | 'servicio' | 'producto'; id: string; aprobado: boolean }
export interface ConfirmarCotizacionResponse { numero_orden: string; estado_orden: string; lineas_aprobadas: number; lineas_rechazadas: number }

// WHY: usa `portalApi` (sin interceptores de sesión) — el cliente final
// accede vía link mágico, nunca está logueado en la app del taller.
export const portalClienteApi = {
  verCotizacion: (token: string) => portalApi.get<ApiEnvelope<CotizacionPublica>>(`/portal-cliente/cotizacion/${token}`),
  confirmarCotizacion: (token: string, aprobaciones: LineaAprobacion[]) =>
    portalApi.post<ApiEnvelope<ConfirmarCotizacionResponse>>(`/portal-cliente/cotizacion/${token}/confirmar`, { aprobaciones }),
}

// ── Paquetes de Servicio ─────────────────────────────────────────────────────
export interface CatalogoItem {
  id: string
  tipo: 'repuesto' | 'mano_de_obra' | 'consumible'
  codigo_proveedor?: string
  descripcion: string
  unidad: string
  horas?: string
  categoria_mo?: 'mecanica' | 'latoneria_y_pintura' | 'electrica'
  precio_unitario: string
  afecta_iva: boolean
  precio_invalido: boolean
  producto_id: string | null
}
export interface AplicarPaqueteResultado {
  paquete_aplicado_id: string
  mano_obra_agregada: number
  productos_agregados: number
  alertas: string[]
}
export interface PaqueteAplicadoItem {
  id: string
  codigo: string | null
  descripcion: string
  tipo_formato: 'referencia' | 'operacion'
  completado: boolean
}
export interface PaqueteAplicado {
  id: string
  orden_id: string
  paquete_id: string | null
  paquete_nombre: string
  paquete_codigo: string
  items: PaqueteAplicadoItem[]
  created_at: string
}
export interface VehiculoModelo {
  id: string
  nombre: string
  motor?: string
  combustible?: string
  litros_aceite_default?: string
}
export interface ConfiguracionPrecios {
  id: string
  tarifa_hora_mecanica: string
  tarifa_hora_latoneria_y_pintura: string
  tarifa_hora_electrica: string
  iva_pct: string
  updated_at: string
}
export interface PaqueteComponente {
  id: string
  catalogo_item_id: string
  cantidad: string
  precio_override?: string
  afecta_iva_override?: boolean
  obligatorio: boolean
}
export interface PaqueteServicio {
  id: string
  nombre: string
  codigo: string
  descripcion?: string
  version: number
  estado: 'borrador' | 'activo' | 'archivado'
  margen_pct: string
  descuento_pct: string
  componentes: PaqueteComponente[]
  modelos_aplicables: VehiculoModelo[]
  created_at: string
  updated_at: string
}
export interface PaqueteServicioListItem {
  id: string
  nombre: string
  codigo: string
  estado: 'borrador' | 'activo' | 'archivado'
  version: number
  created_at: string
}
export interface LineaCalculada {
  componente_id: string
  catalogo_item_id: string
  tipo: 'repuesto' | 'mano_de_obra' | 'consumible'
  descripcion: string
  codigo_proveedor?: string
  cantidad: string
  unidad: string
  precio_unit: string
  aplica_iva: boolean
  iva_linea: string
  total_linea: string
  obligatorio: boolean
  producto_id: string | null
}
export interface PaqueteCalculado {
  subtotal: string
  descuento: string
  iva_total: string
  total: string
  lineas: LineaCalculada[]
}

export const catalogoItemsApi = {
  search: (params?: { q?: string; tipo?: string; solo_validos?: boolean }) =>
    api.get<ApiEnvelope<CatalogoItem[]>>('/catalogo-items', { params }),
  vincularProducto: (itemId: string, productoId: string | null) =>
    api.put<ApiEnvelope<CatalogoItem>>(`/catalogo-items/${itemId}/vincular-producto`, { producto_id: productoId }),
}

export const vehiculoModelosApi = {
  list: () => api.get<ApiEnvelope<VehiculoModelo[]>>('/vehiculo-modelos'),
  create: (data: { nombre: string; motor?: string; combustible?: string; litros_aceite_default?: number }) =>
    api.post<ApiEnvelope<VehiculoModelo>>('/vehiculo-modelos', data),
}

export const configuracionPreciosApi = {
  get: () => api.get<ApiEnvelope<ConfiguracionPrecios>>('/configuracion-precios'),
  update: (data: { tarifa_hora_mecanica?: number; tarifa_hora_latoneria_y_pintura?: number; tarifa_hora_electrica?: number; iva_pct?: number }) =>
    api.put<ApiEnvelope<ConfiguracionPrecios>>('/configuracion-precios', data),
}

export const paquetesApi = {
  list: (params?: { page?: number; per_page?: number; estado?: string }) =>
    api.get<PaginatedEnvelope<PaqueteServicioListItem>>('/paquetes', { params }),
  create: (data: { nombre: string; descripcion?: string; margen_pct?: number; descuento_pct?: number }) =>
    api.post<ApiEnvelope<PaqueteServicio>>('/paquetes', data),
  get: (id: string) => api.get<ApiEnvelope<PaqueteServicio>>(`/paquetes/${id}`),
  update: (id: string, data: { nombre?: string; descripcion?: string; margen_pct?: number; descuento_pct?: number }) =>
    api.put<ApiEnvelope<PaqueteServicio>>(`/paquetes/${id}`, data),
  totales: (id: string, incluirOpcionales = true) =>
    api.get<ApiEnvelope<PaqueteCalculado>>(`/paquetes/${id}/totales`, { params: { incluir_opcionales: incluirOpcionales } }),
  agregarComponente: (id: string, data: { catalogo_item_id: string; cantidad: number; precio_override?: number; afecta_iva_override?: boolean; obligatorio?: boolean }) =>
    api.post<ApiEnvelope<PaqueteComponente>>(`/paquetes/${id}/componentes`, data),
  actualizarComponente: (componenteId: string, data: { cantidad?: number; precio_override?: number | null; afecta_iva_override?: boolean | null; obligatorio?: boolean }) =>
    api.put<ApiEnvelope<PaqueteComponente>>(`/paquetes/componentes/${componenteId}`, data),
  quitarComponente: (componenteId: string) =>
    api.delete<ApiEnvelope<{ message: string }>>(`/paquetes/componentes/${componenteId}`),
  setModelosAplicables: (id: string, modeloIds: string[]) =>
    api.put<ApiEnvelope<PaqueteServicio>>(`/paquetes/${id}/modelos-aplicables`, { modelo_ids: modeloIds }),
  ajustarModelo: (id: string, modeloId: string) =>
    api.post<ApiEnvelope<PaqueteServicio>>(`/paquetes/${id}/ajustar-modelo/${modeloId}`),
  clonar: (id: string, nuevoNombre?: string) =>
    api.post<ApiEnvelope<PaqueteServicio>>(`/paquetes/${id}/clonar`, { nuevo_nombre: nuevoNombre }),
  activar: (id: string) => api.post<ApiEnvelope<PaqueteServicio>>(`/paquetes/${id}/activar`),
  archivar: (id: string) => api.post<ApiEnvelope<PaqueteServicio>>(`/paquetes/${id}/archivar`),
  delete: (id: string) => api.delete<ApiEnvelope<{ message: string }>>(`/paquetes/${id}`),
  // WHY: vive bajo /ordenes en el backend (muta una orden) — ver api/paquetes.py::aplicar_router
  aplicarAOrden: (ordenId: string, paqueteId: string) =>
    api.post<ApiEnvelope<AplicarPaqueteResultado>>(`/ordenes/${ordenId}/paquetes/${paqueteId}/aplicar`),
}

// WHY: checklist de ejecución del Documento 7 (Paquete de Reparación) — un
// paquete puede aplicarse varias veces a la misma orden, cada aplicación
// tiene su propio checklist e imprime su propio PDF.
export const paquetesAplicadosApi = {
  listarPorOrden: (ordenId: string) =>
    api.get<ApiEnvelope<PaqueteAplicado[]>>(`/ordenes/${ordenId}/paquetes-aplicados`),
  marcarItem: (ordenId: string, paqueteAplicadoId: string, itemId: string, completado: boolean) =>
    api.patch<ApiEnvelope<PaqueteAplicado>>(
      `/ordenes/${ordenId}/paquetes-aplicados/${paqueteAplicadoId}/items/${itemId}`,
      { completado },
    ),
}

// ── Dashboard / métricas ───────────────────────────────────────────────────
export const dashboardApi = {
  health: () => api.get<{ status: string; environment: string }>('/health'),
}

// ── Expedición de formatos CCV (piloto: síntomas, cotización) ──────────────
export type TipoDocumento = 'sintomas_solicitud' | 'cotizacion' | 'inventario' | 'prueba_ruta' | 'control_calidad' | 'constancia_reparacion' | 'paquete_reparacion'
export type RolFirmante = 'asesor' | 'cliente' | 'jefe_taller'
export interface DocumentoFirma {
  id: string
  orden_id: string
  tipo_documento: TipoDocumento
  rol_firmante: RolFirmante
  nombre_firmante: string | null
  numero_identificacion: string | null
  url: string
  created_at: string
}

export const documentosApi = {
  // WHY: referenciaId solo aplica a tipoDocumento='paquete_reparacion' (un
  // paquete puede aplicarse varias veces a la misma orden — es el id de
  // PaqueteAplicado); undefined para los demás tipos, que solo tienen una
  // instancia por orden.
  listarFirmas: (ordenId: string, tipoDocumento: TipoDocumento, referenciaId?: string) =>
    api.get<ApiEnvelope<DocumentoFirma[]>>(`/ordenes/${ordenId}/documentos/${tipoDocumento}/firmas`, {
      params: referenciaId ? { referencia_id: referenciaId } : undefined,
    }),
  capturarFirma: (
    ordenId: string, tipoDocumento: TipoDocumento, rolFirmante: RolFirmante, archivo: Blob,
    nombreFirmante?: string, numeroIdentificacion?: string, referenciaId?: string,
  ) => {
    const formData = new FormData()
    formData.append('archivo', archivo, 'firma.png')
    formData.append('rol_firmante', rolFirmante)
    if (nombreFirmante) formData.append('nombre_firmante', nombreFirmante)
    if (numeroIdentificacion) formData.append('numero_identificacion', numeroIdentificacion)
    if (referenciaId) formData.append('referencia_id', referenciaId)
    return api.post<ApiEnvelope<DocumentoFirma>>(`/ordenes/${ordenId}/documentos/${tipoDocumento}/firmas`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  // WHY: el PDF requiere el header Authorization del interceptor de axios —
  // no puede ser un <a href> directo. Se pide como blob y se abre/descarga
  // desde un object URL. paqueteAplicadoId es obligatorio (backend) cuando
  // tipoDocumento='paquete_reparacion'.
  descargarPdf: (ordenId: string, tipoDocumento: TipoDocumento, paqueteAplicadoId?: string) =>
    api.get(`/ordenes/${ordenId}/documentos/${tipoDocumento}/pdf`, {
      responseType: 'blob',
      params: paqueteAplicadoId ? { paquete_aplicado_id: paqueteAplicadoId } : undefined,
    }),
  enviarEmail: (ordenId: string, tipoDocumento: TipoDocumento, email: string, paqueteAplicadoId?: string) =>
    api.post<ApiEnvelope<{ message: string }>>(`/ordenes/${ordenId}/documentos/${tipoDocumento}/enviar-email`, {
      email, paquete_aplicado_id: paqueteAplicadoId,
    }),
  enviarWhatsApp: (ordenId: string, tipoDocumento: TipoDocumento, telefono: string, paqueteAplicadoId?: string) =>
    api.post<ApiEnvelope<{ message: string }>>(`/ordenes/${ordenId}/documentos/${tipoDocumento}/enviar-whatsapp`, {
      telefono, paquete_aplicado_id: paqueteAplicadoId,
    }),
}

// ── Prueba de Ruta Inicial (Documento 5, Módulo 2 — Diagnóstico) ────────────
// WHY: iniciar/finalizar en 2 pasos + inmutable tras finalizar (auditoría
// CTI v2, RN-PRI-009) — antes un solo POST con todos los campos a la vez.
export interface PruebaRuta {
  id: string
  orden_id: string
  tipo: string
  finalizada: boolean
  fecha_hora_inicial: string | null
  fecha_hora_final: string | null
  km_inicial: number | null
  km_final: number | null
  combustible_inicial: number | null
  combustible_final: number | null
  realizado_por: string | null
  terreno: string | null
  en_presencia_cliente: boolean | null
  nombre_acompanante: string | null
  observaciones: string | null
  created_at: string
}
export interface PruebaRutaIniciarInput {
  km_inicial: number
  combustible_inicial: number
  realizado_por?: string
}
export interface PruebaRutaFinalizarInput {
  km_final: number
  combustible_final: number
  terreno?: string
  en_presencia_cliente: boolean
  nombre_acompanante?: string
  observaciones?: string
}

export const diagnosticoApi = {
  listarPruebasRuta: (ordenId: string) => api.get<ApiEnvelope<PruebaRuta[]>>(`/ordenes/${ordenId}/pruebas-ruta`),
  iniciarPruebaRuta: (ordenId: string, data: PruebaRutaIniciarInput) =>
    api.post<ApiEnvelope<PruebaRuta>>(`/ordenes/${ordenId}/pruebas-ruta/iniciar`, data),
  finalizarPruebaRuta: (ordenId: string, pruebaId: string, data: PruebaRutaFinalizarInput) =>
    api.patch<ApiEnvelope<PruebaRuta>>(`/ordenes/${ordenId}/pruebas-ruta/${pruebaId}/finalizar`, data),
}

// ── Prueba de Ruta Final — Fase 11 CTI v2 (RN-PRF) ──────────────────────────
export interface PruebaRutaFinal {
  id: string
  orden_id: string
  finalizada: boolean
  resultado: 'aprobada' | 'no_aprobada' | null
  fecha_hora_inicial: string | null
  fecha_hora_final: string | null
  km_inicial: number | null
  km_final: number | null
  combustible_inicial: number | null
  combustible_final: number | null
  realizado_por: string | null
  terreno: string | null
  en_presencia_cliente: boolean | null
  nombre_acompanante: string | null
  observaciones: string | null
  created_at: string
}
export interface PruebaRutaFinalIniciarInput {
  km_inicial: number
  combustible_inicial: number
  realizado_por?: string
}
export interface PruebaRutaFinalFinalizarInput {
  km_final: number
  combustible_final: number
  terreno?: string
  en_presencia_cliente: boolean
  nombre_acompanante?: string
  resultado: 'aprobada' | 'no_aprobada'
  observaciones?: string
}

export const pruebaRutaFinalApi = {
  listar: (ordenId: string) => api.get<ApiEnvelope<PruebaRutaFinal[]>>(`/ordenes/${ordenId}/prueba-ruta-final`),
  iniciar: (ordenId: string, data: PruebaRutaFinalIniciarInput) =>
    api.post<ApiEnvelope<PruebaRutaFinal>>(`/ordenes/${ordenId}/prueba-ruta-final/iniciar`, data),
  finalizar: (ordenId: string, pruebaId: string, data: PruebaRutaFinalFinalizarInput) =>
    api.patch<ApiEnvelope<PruebaRutaFinal>>(`/ordenes/${ordenId}/prueba-ruta-final/${pruebaId}/finalizar`, data),
}

// ── Control del Diagnóstico — SLA — Fase 5.4 CTI v2 (RN-CDG) ────────────────
export interface Prorroga { id: string; numero: number; duracion_minutos: number; autorizada_por_id: string; created_at: string }
export interface ControlDiagnostico {
  id: string
  orden_id: string
  fecha_inicio: string
  fecha_limite: string
  prorrogas_autorizadas: number
  prorrogas_disponibles: number
  vencido: boolean
  minutos_restantes: number | null
  confirmado: boolean
  fecha_confirmacion: string | null
  confirmado_por_id: string | null
  prorrogas: Prorroga[]
}
export interface ReasignacionTecnico {
  id: string
  orden_id: string
  tecnico_anterior_id: string | null
  tecnico_nuevo_id: string
  motivo: string | null
  created_at: string
}

export const controlDiagnosticoApi = {
  get: (ordenId: string) => api.get<ApiEnvelope<ControlDiagnostico>>(`/ordenes/${ordenId}/control-diagnostico`),
  autorizarProrroga: (ordenId: string, jefeTallerId: string) =>
    api.post<ApiEnvelope<ControlDiagnostico>>(`/ordenes/${ordenId}/control-diagnostico/prorroga`, { jefe_taller_id: jefeTallerId }),
  confirmar: (ordenId: string, jefeTallerId: string) =>
    api.post<ApiEnvelope<ControlDiagnostico>>(`/ordenes/${ordenId}/control-diagnostico/confirmar`, { jefe_taller_id: jefeTallerId }),
  reasignarTecnico: (ordenId: string, tecnicoId: string, motivo?: string) =>
    api.put<ApiEnvelope<ReasignacionTecnico>>(`/ordenes/${ordenId}/control-diagnostico/reasignar-tecnico`, { tecnico_id: tecnicoId, motivo }),
  listarReasignaciones: (ordenId: string) =>
    api.get<ApiEnvelope<ReasignacionTecnico[]>>(`/ordenes/${ordenId}/control-diagnostico/reasignaciones`),
}

// ── Control de Calidad en Reparación (Documento 6) ──────────────────────────
// WHY: mismo orden/claves que ITEMS_CONTROL_CALIDAD/LABEL_ITEM_CONTROL_CALIDAD
// en src/models/documentos.py y src/schemas/control_calidad.py — un solo
// lugar para no desincronizar entre backend/frontend/PDF.
export const GRUPOS_CONTROL_CALIDAD = ['instrumentos', 'luces', 'puertas', 'prueba_ruta'] as const
export type GrupoControlCalidad = typeof GRUPOS_CONTROL_CALIDAD[number]

export const LABEL_GRUPO_CONTROL_CALIDAD: Record<GrupoControlCalidad, string> = {
  instrumentos: 'Instrumentos', luces: 'Luces', puertas: 'Puertas', prueba_ruta: 'Prueba de ruta',
}

export const ITEMS_CONTROL_CALIDAD: Record<GrupoControlCalidad, { item: string; label: string }[]> = {
  instrumentos: [
    { item: 'facilidad_encendido', label: 'Facilidad encendido vehículo' },
    { item: 'velocimetro', label: 'Velocímetro' },
    { item: 'tacometro', label: 'Tacómetro' },
    { item: 'testigo_motor', label: 'Testigo motor' },
    { item: 'nivel_combustible', label: 'Nivel combustible' },
    { item: 'otros_testigos', label: 'Otros testigos' },
    { item: 'reloj', label: 'Reloj' },
    { item: 'ventilacion_calefaccion', label: 'Ventilación / calefacción' },
    { item: 'aire_acondicionado', label: 'Aire acondicionado' },
    { item: 'pito', label: 'Pito' },
    { item: 'plumillas_delanteras', label: 'Plumillas delanteras' },
    { item: 'plumillas_traseras', label: 'Plumillas traseras' },
    { item: 'espejos_retrovisores', label: 'Espejos retrovisores' },
    { item: 'alarma', label: 'Alarma' },
  ],
  luces: [
    { item: 'internas', label: 'Internas' },
    { item: 'luces_altas', label: 'Luces altas' },
    { item: 'luces_medias', label: 'Luces medias' },
    { item: 'freno', label: 'Freno' },
    { item: 'reversa', label: 'Reversa' },
    { item: 'cocuyos', label: 'Cocuyos' },
    { item: 'direccionales', label: 'Direccionales' },
    { item: 'placa', label: 'Placa' },
    { item: 'antiniebla', label: 'Antiniebla' },
    { item: 'guantera_luz_techo_baul', label: 'Guantera, luz techo, baúl' },
  ],
  puertas: [
    { item: 'puertas_capot_baul', label: 'Puertas, capot, baúl' },
    { item: 'cerraduras', label: 'Cerraduras' },
    { item: 'llaves', label: 'Llaves' },
    { item: 'debajo_capot', label: 'Debajo de capot' },
    { item: 'nivel_aceite_motor', label: 'Nivel de aceite motor' },
    { item: 'nivel_frenos', label: 'Nivel de frenos' },
    { item: 'nivel_refrigerante', label: 'Nivel refrigerante' },
    { item: 'nivel_hidraulico', label: 'Nivel hidráulico' },
    { item: 'bateria', label: 'Batería' },
    { item: 'tanque_limpiabrisas', label: 'Tanque limpiabrisas' },
    { item: 'correas_tension', label: 'Correas (tensión)' },
    { item: 'caja_mecanica', label: 'Caja mecánica' },
    { item: 'bajo_carroceria', label: 'Bajo carrocería' },
    { item: 'guardapolvos_direccion', label: 'Guardapolvos dirección' },
    { item: 'guardapolvos_rotulas', label: 'Guardapolvos rótulas' },
    { item: 'guardapolvos_ejes', label: 'Guardapolvos ejes' },
    { item: 'pastillas_freno', label: 'Pastillas freno' },
    { item: 'sistema_escape', label: 'Sistema escape' },
    { item: 'amortiguadores', label: 'Amortiguadores' },
    { item: 'presion_llantas', label: 'Presión de llantas' },
    { item: 'presion_llanta_repuesto', label: 'Presión (inc. repuesto)' },
    { item: 'desgaste_ruedas', label: 'Desgaste ruedas' },
    { item: 'presentacion_general', label: 'Presentación general' },
    { item: 'limpieza_interior', label: 'Limpieza interior' },
    { item: 'limpieza_exterior', label: 'Limpieza exterior' },
  ],
  prueba_ruta: [
    { item: 'cambios_marcha_vehiculo_parado', label: 'Cambios marcha adelante/atrás (parado)' },
    { item: 'cambios_marcha_vehiculo_movimiento', label: 'Cambios marcha adelante/atrás (en movimiento)' },
    { item: 'rendimiento_poder_aceleracion', label: 'Rendimiento / poder de aceleración' },
    { item: 'temperatura_motor', label: 'Temperatura motor' },
    { item: 'funcionamiento_en_caliente', label: 'Funcionamiento en caliente' },
    { item: 'funcionamiento_velocidad_estable', label: 'Funcionamiento a velocidad estable' },
    { item: 'estabilidad_linea_recta', label: 'Estabilidad en línea recta' },
    { item: 'estabilidad_aceleracion', label: 'Estabilidad en aceleración' },
    { item: 'estabilidad_desaceleracion', label: 'Estabilidad en desaceleración' },
    { item: 'estabilidad_retroceso', label: 'Estabilidad en retroceso' },
    { item: 'comportamiento_pedal_freno', label: 'Comportamiento pedal de freno' },
    { item: 'comportamiento_freno_parqueo', label: 'Comportamiento freno de parqueo' },
    { item: 'especificacion_ruidos', label: 'Especificación de ruidos' },
  ],
}

export interface ControlCalidadItem { id: string; grupo: GrupoControlCalidad; item: string; resultado: 'ok' | 'mal' | null }
export interface ControlCalidad {
  id: string
  orden_id: string
  numero_incidentes_reportados: number | null
  numero_incidentes_resueltos: number | null
  requiere_retrabajo: boolean | null
  trabajos_pendientes_inmediato: string | null
  trabajos_pendientes_de_ser_posible: string | null
  trabajos_pendientes_a_prever: string | null
  items: ControlCalidadItem[]
  created_at: string
}
export interface ControlCalidadItemInput { grupo: GrupoControlCalidad; item: string; resultado: 'ok' | 'mal' | null }
export type ControlCalidadInput = Partial<Omit<ControlCalidad, 'id' | 'orden_id' | 'items' | 'created_at'>> & {
  items?: ControlCalidadItemInput[]
}

export const controlCalidadApi = {
  get: (ordenId: string) => api.get<ApiEnvelope<ControlCalidad>>(`/ordenes/${ordenId}/control-calidad`),
  registrar: (ordenId: string, data: ControlCalidadInput) =>
    api.post<ApiEnvelope<ControlCalidad>>(`/ordenes/${ordenId}/control-calidad`, data),
}

// ── Constancia de Reparación (Documento 4) ──────────────────────────────────
// WHY: las operaciones/repuestos autorizados o no ya existen (aprobado_cliente
// vía Cotización) — este formato solo agrega autorización a tercero e
// inspecciones periódicas, ver src/models/constancia.py.
export interface ConstanciaReparacion {
  id: string
  orden_id: string
  persona_autorizada_retiro: string | null
  direccion_autorizada_retiro: string | null
  telefono_autorizada_retiro: string | null
  inspeccion_5000: boolean | null
  inspeccion_10000: boolean | null
  inspeccion_15000: boolean | null
  entrega_repuestos: boolean | null
  created_at: string
}
export type ConstanciaReparacionInput = Partial<Omit<ConstanciaReparacion, 'id' | 'orden_id' | 'created_at'>>

export const constanciaApi = {
  get: (ordenId: string) => api.get<ApiEnvelope<ConstanciaReparacion>>(`/ordenes/${ordenId}/constancia-reparacion`),
  registrar: (ordenId: string, data: ConstanciaReparacionInput) =>
    api.post<ApiEnvelope<ConstanciaReparacion>>(`/ordenes/${ordenId}/constancia-reparacion`, data),
}
