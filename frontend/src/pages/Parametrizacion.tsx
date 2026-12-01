import { Fragment, useRef, useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  catalogosInventarioApi, vehiculoCatalogosApi, usuariosApi, configuracionDocumentosApi, seniorityApi, catalogosApi,
  aseguradorasApi, peritosApi, marcasVehiculoApi, importadoresApi, paisesApi, departamentosApi, ciudadesApi, concesionariosApi, apiErrorMessage, blobErrorMessage,
  type CatalogoInventarioItem, type Usuario, type UsuarioCreate, type UsuarioUpdate,
  type ConfiguracionDocumentosUpdate, type Seniority, type Aseguradora, type AseguradoraUpdate,
  type Perito, type PeritoUpdate, type Marca, type Importador, type ImportadorUpdate, type Pais, type Departamento, type Ciudad,
  type Concesionario, type ConcesionarioCreate,
} from '../lib/api'
import { Plus, Loader2, X, Check, ChevronRight, Settings, Tags, Layers, Layers3, Boxes, FolderTree, Ruler, Users, Pencil, Trash2, RotateCcw, Building2, Image, Upload, Award, Shield, Car, Fuel, Cog, BadgeCheck, MapPin, Download, FileUp } from 'lucide-react'
import { useAuth } from '../contexts/AuthContext'
import { aMayusculas } from '../lib/texto'
import { useFormDirty } from '../hooks/useFormDirty'

function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  return (
    <div className="modal-overlay">
      <div className="modal-box w-full max-w-md">
        <div className="modal-header">
          <h2 className="modal-title">{title}</h2>
          <button onClick={onClose} className="p-1.5 hover:bg-white/10 rounded-lg transition-colors text-corp-gray hover:text-white"><X size={18} /></button>
        </div>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  )
}

// WHY: las 5 tablas de maestros de inventario y los 4 catálogos de
// clasificación de vehículo comparten forma y CRUD idénticos — una sola
// pestaña genérica parametrizada por la api específica, en vez de 9
// componentes casi iguales.
function CatalogoTab({ api, queryKey, titulo }: { api: typeof catalogosInventarioApi['marcas']; queryKey: string; titulo: string }) {
  const qc = useQueryClient()
  const [nombreNuevo, setNombreNuevo] = useState('')
  const [editando, setEditando] = useState<{ id: string; nombre: string } | null>(null)
  const [exportError, setExportError] = useState('')
  const inputArchivoRef = useRef<HTMLInputElement>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['catalogo-inventario', queryKey, 'todos'],
    queryFn: () => api.list(false),
  })

  const crearMutation = useMutation({
    mutationFn: (nombre: string) => api.create(nombre),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['catalogo-inventario', queryKey] }); setNombreNuevo('') },
  })

  const toggleMutation = useMutation({
    mutationFn: ({ id, activo }: { id: string; activo: boolean }) => api.update(id, { activo }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['catalogo-inventario', queryKey] }),
  })

  const renombrarMutation = useMutation({
    mutationFn: ({ id, nombre }: { id: string; nombre: string }) => api.update(id, { nombre }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['catalogo-inventario', queryKey] }); setEditando(null) },
  })

  // WHY: carga masiva por CSV (pedido explícito del usuario, ago 2026) — un
  // CSV por catálogo, mismo shape (nombre;activo) para los 9 maestros
  // uniformes. Exportar sirve también de plantilla para editar en Excel.
  const exportarMutation = useMutation({
    mutationFn: async () => {
      const res = await api.exportarCsv()
      const disposicion = res.headers['content-disposition'] as string | undefined
      const nombreArchivo = disposicion?.match(/filename="?([^"]+)"?/)?.[1] ?? `${queryKey}.csv`
      const url = window.URL.createObjectURL(res.data)
      const enlace = document.createElement('a')
      enlace.href = url
      enlace.download = nombreArchivo
      enlace.click()
      window.URL.revokeObjectURL(url)
    },
    onError: async (err) => setExportError(await blobErrorMessage(err, 'No se pudo exportar el CSV')),
  })

  const importarMutation = useMutation({
    mutationFn: (archivo: File) => api.importarCsv(archivo),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['catalogo-inventario', queryKey] }),
  })

  const items: CatalogoInventarioItem[] = data?.data.data ?? []
  const resultadoImportacion = importarMutation.data?.data.data

  const guardarEdicion = () => {
    if (!editando) return
    const item = items.find(i => i.id === editando.id)
    const valor = editando.nombre.trim()
    if (valor && item && valor !== item.nombre) {
      renombrarMutation.mutate({ id: editando.id, nombre: valor })
    } else {
      setEditando(null)
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <form
          onSubmit={(e) => { e.preventDefault(); if (nombreNuevo.trim()) crearMutation.mutate(nombreNuevo.trim()) }}
          className="flex gap-2"
        >
          <input
            value={nombreNuevo} onChange={(e) => setNombreNuevo(aMayusculas(e.target.value))}
            placeholder={`Nuevo/a ${titulo.toLowerCase()}...`} className="input max-w-xs"
          />
          <button type="submit" disabled={!nombreNuevo.trim() || crearMutation.isPending} className="btn-primary px-4 flex items-center gap-2">
            {crearMutation.isPending ? <Loader2 size={16} className="animate-spin" /> : <Plus size={16} />} Agregar
          </button>
        </form>
        <div className="flex gap-2 sm:ml-auto">
          <button
            type="button" onClick={() => { setExportError(''); exportarMutation.mutate() }}
            disabled={exportarMutation.isPending} title="Descargar CSV con todos los registros (incluye inactivos)"
            className="btn-ghost text-xs px-3 py-2 flex items-center gap-1.5"
          >
            {exportarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <Download size={14} />} Exportar CSV
          </button>
          <button
            type="button" onClick={() => inputArchivoRef.current?.click()}
            disabled={importarMutation.isPending} title="Subir un CSV con columnas nombre;activo"
            className="btn-ghost text-xs px-3 py-2 flex items-center gap-1.5"
          >
            {importarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <FileUp size={14} />} Importar CSV
          </button>
          <input
            ref={inputArchivoRef} type="file" accept=".csv,text/csv" className="hidden"
            onChange={(e) => {
              const archivo = e.target.files?.[0]
              e.target.value = ''
              if (archivo) importarMutation.mutate(archivo)
            }}
          />
        </div>
      </div>
      {(crearMutation.isError || renombrarMutation.isError) && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(crearMutation.error ?? renombrarMutation.error, 'No se pudo guardar')}
        </p>
      )}
      {exportError && <p className="text-xs" style={{ color: '#EF4444' }}>{exportError}</p>}
      {importarMutation.isError && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(importarMutation.error, 'No se pudo importar el CSV')}
        </p>
      )}
      {resultadoImportacion && (
        <div className="p-3 rounded-lg text-xs space-y-1" style={{ background: 'rgba(16,185,129,0.08)', border: '1px solid rgba(16,185,129,0.25)' }}>
          <p style={{ color: '#10B981' }}>
            {resultadoImportacion.creados} {resultadoImportacion.creados === 1 ? 'registro creado' : 'registros creados'}
            {resultadoImportacion.omitidos.length > 0 && `, ${resultadoImportacion.omitidos.length} omitido(s)`}
          </p>
          {resultadoImportacion.omitidos.length > 0 && (
            <ul className="space-y-0.5" style={{ color: '#6B7280' }}>
              {resultadoImportacion.omitidos.map((o, i) => (
                <li key={i}>Fila {o.fila}{o.nombre ? ` (${o.nombre})` : ''}: {o.motivo}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">Nombre</th>
                <th className="text-right px-5 py-3.5">Estado</th>
                <th className="text-right px-5 py-3.5">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr><td colSpan={3} className="text-center py-8" style={{ color: '#5B6167' }}><Loader2 className="animate-spin inline mr-2" size={16} />Cargando...</td></tr>
              )}
              {!isLoading && items.length === 0 && (
                <tr><td colSpan={3} className="text-center py-8" style={{ color: '#5B6167' }}>Sin registros — agrega el primero arriba</td></tr>
              )}
              {items.map(item => {
                const enEdicion = editando?.id === item.id
                return (
                  <tr key={item.id} className="hover:bg-white/5 transition-colors">
                    <td className="px-5 py-3">
                      {enEdicion ? (
                        <input
                          autoFocus
                          value={editando!.nombre}
                          onChange={(e) => setEditando({ id: item.id, nombre: aMayusculas(e.target.value) })}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') guardarEdicion()
                            if (e.key === 'Escape') setEditando(null)
                          }}
                          className="input max-w-xs"
                        />
                      ) : (
                        <span className={item.activo ? 'text-white' : 'line-through'} style={item.activo ? undefined : { color: '#6B7280' }}>
                          {item.nombre}
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <span className={`badge ${item.activo ? 'badge-success' : 'badge-neutral'}`}>
                        {item.activo ? 'Activo' : 'Inactivo'}
                      </span>
                    </td>
                    <td className="px-5 py-3">
                      <div className="flex items-center justify-end gap-1">
                        {enEdicion ? (
                          <>
                            <button
                              onClick={guardarEdicion}
                              disabled={renombrarMutation.isPending}
                              title="Guardar"
                              className="p-2 rounded-lg transition-colors btn-ghost hover:text-emerald-400"
                            >
                              <Check size={16} />
                            </button>
                            <button onClick={() => setEditando(null)} title="Cancelar" className="p-2 rounded-lg transition-colors btn-ghost">
                              <X size={16} />
                            </button>
                          </>
                        ) : (
                          <>
                            <button
                              onClick={() => setEditando({ id: item.id, nombre: item.nombre })}
                              title="Editar"
                              className="p-2 rounded-lg transition-colors btn-ghost"
                            >
                              <Pencil size={16} />
                            </button>
                            {item.activo ? (
                              <button
                                onClick={() => toggleMutation.mutate({ id: item.id, activo: false })}
                                disabled={toggleMutation.isPending}
                                title="Eliminar"
                                className="p-2 rounded-lg transition-colors btn-ghost hover:text-red-400"
                              >
                                <Trash2 size={16} />
                              </button>
                            ) : (
                              <button
                                onClick={() => toggleMutation.mutate({ id: item.id, activo: true })}
                                disabled={toggleMutation.isPending}
                                title="Reactivar"
                                className="p-2 rounded-lg transition-colors btn-ghost hover:text-emerald-400"
                              >
                                <RotateCcw size={16} />
                              </button>
                            )}
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

// WHY (multi-concesionario, Fase A): selector obligatorio si el usuario no
// es administrador — un admin (concesionario_id=null) ve todos los
// concesionarios, cualquier otro usuario debe pertenecer a exactamente uno.
function ConcesionarioSelect({
  value, onChange, disabled, concesionarios,
}: { value: string | null | undefined; onChange: (id: string | null) => void; disabled: boolean; concesionarios: Concesionario[] }) {
  return (
    <div>
      <label className="form-label">Concesionario {disabled ? '' : '*'}</label>
      <select
        value={value ?? ''}
        onChange={(e) => onChange(e.target.value || null)}
        required={!disabled}
        disabled={disabled}
        className="input"
      >
        <option value="" disabled={!disabled}>Selecciona un concesionario...</option>
        {concesionarios.map(c => <option key={c.id} value={c.id}>{c.nombre}</option>)}
      </select>
      {disabled && <p className="text-xs mt-1" style={{ color: '#6B7280' }}>Un administrador ve todos los concesionarios.</p>}
    </div>
  )
}

const FORM_VACIO_USUARIO: UsuarioCreate = { username: '', email: '', password: '', nombre_completo: '', is_admin: false, concesionario_id: null }

function UsuarioForm({
  onSubmit, loading, concesionarios,
}: { onSubmit: (d: UsuarioCreate) => void; loading: boolean; concesionarios: Concesionario[] }) {
  const [form, setForm] = useState<UsuarioCreate>(FORM_VACIO_USUARIO)
  const isDirty = useFormDirty(FORM_VACIO_USUARIO, form)

  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(form) }} className="space-y-4">
      <div>
        <label className="form-label">Nombre completo *</label>
        <input value={form.nombre_completo} onChange={(e) => setForm(f => ({ ...f, nombre_completo: aMayusculas(e.target.value) }))} required className="input" />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Usuario *</label>
          <input value={form.username} onChange={(e) => setForm(f => ({ ...f, username: e.target.value }))} required minLength={3} className="input" />
        </div>
        <div>
          <label className="form-label">Email *</label>
          <input type="email" value={form.email} onChange={(e) => setForm(f => ({ ...f, email: e.target.value }))} required className="input" />
        </div>
      </div>
      <div>
        <label className="form-label">Password *</label>
        <input type="password" value={form.password} onChange={(e) => setForm(f => ({ ...f, password: e.target.value }))} required minLength={6} className="input" />
      </div>
      <label className="flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}>
        <input
          type="checkbox" checked={form.is_admin}
          onChange={(e) => setForm(f => ({ ...f, is_admin: e.target.checked, concesionario_id: e.target.checked ? null : f.concesionario_id }))}
        />
        Administrador
      </label>
      <ConcesionarioSelect
        value={form.concesionario_id}
        onChange={(id) => setForm(f => ({ ...f, concesionario_id: id }))}
        disabled={!!form.is_admin}
        concesionarios={concesionarios}
      />
      <button type="submit" disabled={loading || !isDirty} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {loading ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Crear usuario'}
      </button>
    </form>
  )
}

function EditarUsuarioForm({
  usuario, onSubmit, loading, concesionarios,
}: { usuario: Usuario; onSubmit: (d: UsuarioUpdate) => void; loading: boolean; concesionarios: Concesionario[] }) {
  const [formInicial] = useState<UsuarioUpdate>({
    nombre_completo: usuario.nombre_completo, email: usuario.email, is_admin: usuario.is_admin,
    concesionario_id: usuario.concesionario_id ?? null,
  })
  const [form, setForm] = useState<UsuarioUpdate>(formInicial)
  const isDirty = useFormDirty(formInicial, form)

  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(form) }} className="space-y-4">
      <div>
        <label className="form-label">Nombre completo *</label>
        <input value={form.nombre_completo ?? ''} onChange={(e) => setForm(f => ({ ...f, nombre_completo: aMayusculas(e.target.value) }))} required className="input" />
      </div>
      <div>
        <label className="form-label">Email *</label>
        <input type="email" value={form.email ?? ''} onChange={(e) => setForm(f => ({ ...f, email: e.target.value }))} required className="input" />
      </div>
      <label className="flex items-center gap-2 text-sm" style={{ color: '#5B6167' }}>
        <input
          type="checkbox" checked={form.is_admin ?? false}
          onChange={(e) => setForm(f => ({ ...f, is_admin: e.target.checked, concesionario_id: e.target.checked ? null : f.concesionario_id }))}
        />
        Administrador
      </label>
      <ConcesionarioSelect
        value={form.concesionario_id}
        onChange={(id) => setForm(f => ({ ...f, concesionario_id: id }))}
        disabled={!!form.is_admin}
        concesionarios={concesionarios}
      />
      <button type="submit" disabled={loading || !isDirty} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {loading ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Guardar cambios'}
      </button>
    </form>
  )
}

function UsuariosTab() {
  const qc = useQueryClient()
  const { user: usuarioActual } = useAuth()
  const [showModal, setShowModal] = useState(false)
  const [editando, setEditando] = useState<Usuario | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['usuarios'],
    queryFn: () => usuariosApi.list({ per_page: 100 }),
  })

  const { data: concesionariosData } = useQuery({
    queryKey: ['concesionarios', 'para-selector'],
    queryFn: () => concesionariosApi.list({ per_page: 100 }),
  })
  const concesionarios: Concesionario[] = concesionariosData?.data.data ?? []

  const crearMutation = useMutation({
    mutationFn: (d: UsuarioCreate) => usuariosApi.create(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['usuarios'] }); setShowModal(false) },
  })

  const editarMutation = useMutation({
    mutationFn: (d: UsuarioUpdate) => usuariosApi.update(editando!.id, d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['usuarios'] }); setEditando(null) },
  })

  const toggleMutation = useMutation({
    mutationFn: ({ id, activar }: { id: string; activar: boolean }) =>
      activar ? usuariosApi.reactivate(id) : usuariosApi.deactivate(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['usuarios'] }),
  })

  const usuarios: Usuario[] = data?.data.data ?? []

  return (
    <div className="space-y-4">
      <div className="flex justify-end">
        <button onClick={() => setShowModal(true)} className="btn-primary flex items-center gap-2">
          <Plus size={16} /> Nuevo usuario
        </button>
      </div>

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">Nombre</th>
                <th className="text-left px-5 py-3.5 hidden md:table-cell">Usuario</th>
                <th className="text-left px-5 py-3.5 hidden md:table-cell">Email</th>
                <th className="text-center px-5 py-3.5">Rol</th>
                <th className="text-center px-5 py-3.5">Estado</th>
                <th className="text-right px-5 py-3.5">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr><td colSpan={6} className="text-center py-8" style={{ color: '#5B6167' }}><Loader2 className="animate-spin inline mr-2" size={16} />Cargando...</td></tr>
              )}
              {!isLoading && usuarios.length === 0 && (
                <tr><td colSpan={6} className="text-center py-8" style={{ color: '#5B6167' }}>Sin usuarios</td></tr>
              )}
              {usuarios.map(u => {
                const esUsuarioActual = u.id === usuarioActual?.id
                return (
                  <tr key={u.id} className="hover:bg-white/5 transition-colors">
                    <td className="px-5 py-3 text-white font-medium">{u.nombre_completo}</td>
                    <td className="px-5 py-3 hidden md:table-cell" style={{ color: '#5B6167' }}>{u.username}</td>
                    <td className="px-5 py-3 hidden md:table-cell" style={{ color: '#5B6167' }}>{u.email}</td>
                    <td className="px-5 py-3 text-center">
                      <span className={`badge ${u.is_admin ? 'badge-warning' : 'badge-neutral'}`}>{u.is_admin ? 'Admin' : 'Usuario'}</span>
                    </td>
                    <td className="px-5 py-3 text-center">
                      <span className={`badge ${u.is_active ? 'badge-success' : 'badge-neutral'}`}>{u.is_active ? 'Activo' : 'Inactivo'}</span>
                    </td>
                    <td className="px-5 py-3">
                      <div className="flex items-center justify-end gap-1">
                        <button
                          onClick={() => setEditando(u)}
                          className="p-2 rounded-lg transition-colors btn-ghost"
                          title="Editar usuario"
                        >
                          <Pencil size={16} />
                        </button>
                        {u.is_active ? (
                          <button
                            onClick={() => toggleMutation.mutate({ id: u.id, activar: false })}
                            disabled={toggleMutation.isPending || esUsuarioActual}
                            title={esUsuarioActual ? 'No puedes eliminar tu propia cuenta' : 'Eliminar usuario'}
                            className="p-2 rounded-lg transition-colors btn-ghost hover:text-red-400"
                          >
                            <Trash2 size={16} />
                          </button>
                        ) : (
                          <button
                            onClick={() => toggleMutation.mutate({ id: u.id, activar: true })}
                            disabled={toggleMutation.isPending}
                            title="Reactivar usuario"
                            className="p-2 rounded-lg transition-colors btn-ghost hover:text-emerald-400"
                          >
                            <RotateCcw size={16} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>

      {showModal && (
        <Modal title="Nuevo usuario" onClose={() => setShowModal(false)}>
          <UsuarioForm onSubmit={(d) => crearMutation.mutate(d)} loading={crearMutation.isPending} concesionarios={concesionarios} />
          {crearMutation.isError && (
            <p className="text-xs mt-2" style={{ color: '#EF4444' }}>{apiErrorMessage(crearMutation.error, 'No se pudo crear el usuario')}</p>
          )}
        </Modal>
      )}
      {editando && (
        <Modal title={`Editar — ${editando.nombre_completo}`} onClose={() => setEditando(null)}>
          <EditarUsuarioForm usuario={editando} onSubmit={(d) => editarMutation.mutate(d)} loading={editarMutation.isPending} concesionarios={concesionarios} />
          {editarMutation.isError && (
            <p className="text-xs mt-2" style={{ color: '#EF4444' }}>{apiErrorMessage(editarMutation.error, 'No se pudo actualizar el usuario')}</p>
          )}
        </Modal>
      )}
    </div>
  )
}

// WHY (multi-concesionario, Fase A): catálogo de concesionarios — mismo
// patrón CRUD que Bodegas.tsx (código+nombre únicos, soft-delete,
// reactivar). Vive dentro de Parametrización (no es una ruta propia) para
// mantenerlo junto al resto de la administración admin-only.
const FORM_VACIO_CONCESIONARIO: ConcesionarioCreate = { codigo_concesionario: '', nombre: '', direccion: '' }

function ConcesionarioForm({ onSubmit, loading }: { onSubmit: (d: ConcesionarioCreate) => void; loading: boolean }) {
  const [form, setForm] = useState<ConcesionarioCreate>(FORM_VACIO_CONCESIONARIO)
  const isDirty = useFormDirty(FORM_VACIO_CONCESIONARIO, form)
  const set = (k: keyof ConcesionarioCreate) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm(f => ({ ...f, [k]: aMayusculas(e.target.value) }))

  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(form) }} className="space-y-4">
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="form-label">Código *</label>
          <input value={form.codigo_concesionario} onChange={set('codigo_concesionario')} required placeholder="Ej. CON-002" className="input" />
        </div>
        <div>
          <label className="form-label">Nombre *</label>
          <input value={form.nombre} onChange={set('nombre')} required placeholder="Ej. Concesionario Norte" className="input" />
        </div>
      </div>
      <div>
        <label className="form-label">Dirección</label>
        <input value={form.direccion ?? ''} onChange={set('direccion')} className="input" />
      </div>
      <button type="submit" disabled={loading || !isDirty} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {loading ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Crear concesionario'}
      </button>
    </form>
  )
}

function EditarConcesionarioForm({
  concesionario, onSubmit, loading,
}: { concesionario: Concesionario; onSubmit: (d: Partial<ConcesionarioCreate>) => void; loading: boolean }) {
  const [formInicial] = useState<Partial<ConcesionarioCreate>>({ nombre: concesionario.nombre, direccion: concesionario.direccion ?? '' })
  const [form, setForm] = useState<Partial<ConcesionarioCreate>>(formInicial)
  const isDirty = useFormDirty(formInicial, form)

  return (
    <form onSubmit={(e) => { e.preventDefault(); onSubmit(form) }} className="space-y-4">
      <div>
        <label className="form-label">Nombre *</label>
        <input value={form.nombre ?? ''} onChange={(e) => setForm(f => ({ ...f, nombre: aMayusculas(e.target.value) }))} required className="input" />
      </div>
      <div>
        <label className="form-label">Dirección</label>
        <input value={form.direccion ?? ''} onChange={(e) => setForm(f => ({ ...f, direccion: aMayusculas(e.target.value) }))} className="input" />
      </div>
      <button type="submit" disabled={loading || !isDirty} className="w-full btn-primary flex items-center justify-center gap-2 py-3">
        {loading ? <><Loader2 size={16} className="animate-spin" /> Guardando...</> : 'Guardar cambios'}
      </button>
    </form>
  )
}

function ConcesionariosTab() {
  const qc = useQueryClient()
  const [showModal, setShowModal] = useState(false)
  const [editando, setEditando] = useState<Concesionario | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['concesionarios'],
    queryFn: () => concesionariosApi.list({ per_page: 100 }),
  })

  const crearMutation = useMutation({
    mutationFn: (d: ConcesionarioCreate) => concesionariosApi.create(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['concesionarios'] }); setShowModal(false) },
  })

  const editarMutation = useMutation({
    mutationFn: (d: Partial<ConcesionarioCreate>) => concesionariosApi.update(editando!.id, d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['concesionarios'] }); setEditando(null) },
  })

  const eliminarMutation = useMutation({
    mutationFn: (id: string) => concesionariosApi.delete(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['concesionarios'] }),
  })

  const concesionarios: Concesionario[] = data?.data.data ?? []

  return (
    <div className="space-y-4">
      <div className="flex justify-end">
        <button onClick={() => setShowModal(true)} className="btn-primary flex items-center gap-2">
          <Plus size={16} /> Nuevo concesionario
        </button>
      </div>

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">Código</th>
                <th className="text-left px-5 py-3.5">Nombre</th>
                <th className="text-left px-5 py-3.5 hidden md:table-cell">Dirección</th>
                <th className="text-right px-5 py-3.5">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr><td colSpan={4} className="text-center py-8" style={{ color: '#5B6167' }}><Loader2 className="animate-spin inline mr-2" size={16} />Cargando...</td></tr>
              )}
              {!isLoading && concesionarios.length === 0 && (
                <tr><td colSpan={4} className="text-center py-8" style={{ color: '#5B6167' }}>Sin concesionarios</td></tr>
              )}
              {concesionarios.map(c => (
                <tr key={c.id} className="hover:bg-white/5 transition-colors">
                  <td className="px-5 py-3.5"><span className="mono text-xs" style={{ color: '#5B6167' }}>{c.codigo_concesionario}</span></td>
                  <td className="px-5 py-3.5 font-medium text-white">{c.nombre}</td>
                  <td className="px-5 py-3.5 hidden md:table-cell" style={{ color: '#5B6167' }}>{c.direccion || <span style={{ color: '#6B7280' }}>—</span>}</td>
                  <td className="px-5 py-3.5">
                    <div className="flex items-center justify-end gap-1">
                      <button onClick={() => setEditando(c)} className="p-2 rounded-lg transition-colors btn-ghost" title="Editar">
                        <Pencil size={16} />
                      </button>
                      <button
                        onClick={() => eliminarMutation.mutate(c.id)}
                        className="p-2 rounded-lg transition-colors btn-ghost hover:text-red-400"
                        title="Eliminar"
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {eliminarMutation.isError && (
          <p className="text-xs px-5 py-2" style={{ color: '#EF4444' }}>
            {apiErrorMessage(eliminarMutation.error, 'No se pudo eliminar el concesionario')}
          </p>
        )}
      </div>

      {showModal && (
        <Modal title="Nuevo concesionario" onClose={() => setShowModal(false)}>
          <ConcesionarioForm onSubmit={(d) => crearMutation.mutate(d)} loading={crearMutation.isPending} />
          {crearMutation.isError && (
            <p className="text-xs mt-2" style={{ color: '#EF4444' }}>{apiErrorMessage(crearMutation.error, 'No se pudo crear el concesionario')}</p>
          )}
        </Modal>
      )}
      {editando && (
        <Modal title={`Editar — ${editando.nombre}`} onClose={() => setEditando(null)}>
          <EditarConcesionarioForm concesionario={editando} onSubmit={(d) => editarMutation.mutate(d)} loading={editarMutation.isPending} />
          {editarMutation.isError && (
            <p className="text-xs mt-2" style={{ color: '#EF4444' }}>{apiErrorMessage(editarMutation.error, 'No se pudo actualizar el concesionario')}</p>
          )}
        </Modal>
      )}
    </div>
  )
}

// WHY: encabezado/pie de página/logo/datos de la empresa de los 7 formatos
// CCV en PDF (antes hardcodeados en .env) — ver src/templates/documentos/base.html.
function CompaniaTab() {
  const qc = useQueryClient()
  const [form, setForm] = useState<ConfiguracionDocumentosUpdate | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['configuracion-documentos'],
    queryFn: () => configuracionDocumentosApi.get(),
  })
  const config = data?.data.data

  const guardarMutation = useMutation({
    mutationFn: (d: ConfiguracionDocumentosUpdate) => configuracionDocumentosApi.update(d),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['configuracion-documentos'] }),
  })

  const subirLogoMutation = useMutation({
    mutationFn: (archivo: Blob) => configuracionDocumentosApi.subirLogo(archivo),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['configuracion-documentos'] }),
  })

  const quitarLogoMutation = useMutation({
    mutationFn: () => configuracionDocumentosApi.quitarLogo(),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['configuracion-documentos'] }),
  })

  // WHY: valores del form se inicializan una sola vez desde la config ya
  // cargada — evita pisar lo que el usuario está escribiendo cada vez que
  // react-query revalida en segundo plano.
  const valores: ConfiguracionDocumentosUpdate = form ?? {
    nombre_empresa: config?.nombre_empresa ?? '',
    nit: config?.nit ?? '',
    direccion: config?.direccion ?? '',
    telefono: config?.telefono ?? '',
    pie_pagina: config?.pie_pagina ?? '',
  }

  if (isLoading) {
    return <p className="text-sm" style={{ color: '#5B6167' }}><Loader2 size={14} className="animate-spin inline mr-2" />Cargando...</p>
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <form
        onSubmit={(e) => { e.preventDefault(); guardarMutation.mutate(valores); setForm(null) }}
        className="card p-5 space-y-4"
      >
        <h3 className="text-sm font-semibold text-white flex items-center gap-2"><Building2 size={16} /> Datos de la empresa</h3>
        <div>
          <label className="form-label">Nombre de la empresa *</label>
          <input
            value={valores.nombre_empresa ?? ''} required
            onChange={(e) => setForm({ ...valores, nombre_empresa: aMayusculas(e.target.value) })}
            className="input"
          />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="form-label">NIT</label>
            <input value={valores.nit ?? ''} onChange={(e) => setForm({ ...valores, nit: e.target.value })} className="input" />
          </div>
          <div>
            <label className="form-label">Teléfono</label>
            <input value={valores.telefono ?? ''} onChange={(e) => setForm({ ...valores, telefono: e.target.value })} className="input" />
          </div>
        </div>
        <div>
          <label className="form-label">Dirección</label>
          <input value={valores.direccion ?? ''} onChange={(e) => setForm({ ...valores, direccion: aMayusculas(e.target.value) })} className="input" />
        </div>
        <div>
          <label className="form-label">Pie de página</label>
          <textarea
            value={valores.pie_pagina ?? ''} rows={3}
            onChange={(e) => setForm({ ...valores, pie_pagina: aMayusculas(e.target.value) })}
            placeholder="Texto que aparece en cada hoja de los formatos, junto al número de página y la fecha"
            className="input"
          />
        </div>
        <button type="submit" disabled={guardarMutation.isPending || form === null} className="btn-primary flex items-center justify-center gap-2 py-2.5 w-full">
          {guardarMutation.isPending ? <Loader2 size={16} className="animate-spin" /> : null} Guardar cambios
        </button>
        {guardarMutation.isError && (
          <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(guardarMutation.error, 'No se pudo guardar')}</p>
        )}
        {guardarMutation.isSuccess && !form && <p className="text-xs" style={{ color: '#22C55E' }}>Guardado.</p>}
      </form>

      <div className="card p-5 space-y-4">
        <h3 className="text-sm font-semibold text-white flex items-center gap-2"><Image size={16} /> Logo (encabezado y pie de página de los PDF)</h3>
        {config?.logo_url ? (
          <div className="space-y-3">
            <img src={config.logo_url} alt="Logo de la empresa" className="max-w-[180px] max-h-[180px] rounded-lg bg-white p-2" />
            <button
              onClick={() => quitarLogoMutation.mutate()}
              disabled={quitarLogoMutation.isPending}
              className="btn-ghost text-xs px-3 py-1.5 flex items-center gap-1.5"
              style={{ color: '#EF4444' }}
            >
              <Trash2 size={14} /> Quitar logo
            </button>
          </div>
        ) : (
          <p className="text-sm" style={{ color: '#5B6167' }}>Sin logo configurado.</p>
        )}
        <label className="btn-ghost text-xs px-3 py-1.5 flex items-center gap-1.5 w-fit cursor-pointer">
          {subirLogoMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} />}
          {config?.logo_url ? 'Reemplazar logo' : 'Subir logo'}
          <input
            type="file" accept="image/png,image/jpeg" className="hidden"
            onChange={(e) => { const f = e.target.files?.[0]; if (f) subirLogoMutation.mutate(f) }}
          />
        </label>
        {subirLogoMutation.isError && (
          <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(subirLogoMutation.error, 'No se pudo subir el logo')}</p>
        )}
      </div>
    </div>
  )
}

// WHY: catálogo parametrizable de niveles de experiencia + % de comisión —
// no usa CatalogoTab genérico porque agrega una columna editable extra
// (porcentaje_comision) que los otros 5 maestros no tienen.
function SeniorityTab() {
  const qc = useQueryClient()
  const [nombreNuevo, setNombreNuevo] = useState('')
  const [comisionNueva, setComisionNueva] = useState('')
  const [editando, setEditando] = useState<{ id: string; nombre: string; porcentaje_comision: string } | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['seniority'],
    queryFn: () => seniorityApi.list(false),
  })
  const items: Seniority[] = data?.data.data ?? []

  const crearMutation = useMutation({
    mutationFn: () => seniorityApi.create(nombreNuevo.trim(), parseFloat(comisionNueva || '0')),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['seniority'] }); setNombreNuevo(''); setComisionNueva('') },
  })

  const actualizarMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: { nombre?: string; porcentaje_comision?: number; activo?: boolean } }) =>
      seniorityApi.update(id, data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['seniority'] }); setEditando(null) },
  })

  const guardarEdicion = () => {
    if (!editando) return
    const item = items.find(i => i.id === editando.id)
    if (!item) return
    const nombre = editando.nombre.trim()
    const comision = parseFloat(editando.porcentaje_comision)
    const cambios: { nombre?: string; porcentaje_comision?: number } = {}
    if (nombre && nombre !== item.nombre) cambios.nombre = nombre
    if (!isNaN(comision) && comision !== parseFloat(item.porcentaje_comision)) cambios.porcentaje_comision = comision
    if (Object.keys(cambios).length > 0) {
      actualizarMutation.mutate({ id: editando.id, data: cambios })
    } else {
      setEditando(null)
    }
  }

  return (
    <div className="space-y-4">
      <form
        onSubmit={(e) => { e.preventDefault(); if (nombreNuevo.trim()) crearMutation.mutate() }}
        className="flex gap-2"
      >
        <input
          value={nombreNuevo} onChange={(e) => setNombreNuevo(aMayusculas(e.target.value))}
          placeholder="Nuevo nivel (ej. junior)..." className="input max-w-xs"
        />
        <input
          value={comisionNueva} onChange={(e) => setComisionNueva(e.target.value)}
          type="number" min={0} max={100} step="0.01" placeholder="% comisión" className="input w-32"
        />
        <button type="submit" disabled={!nombreNuevo.trim() || crearMutation.isPending} className="btn-primary px-4 flex items-center gap-2">
          {crearMutation.isPending ? <Loader2 size={16} className="animate-spin" /> : <Plus size={16} />} Agregar
        </button>
      </form>
      {(crearMutation.isError || actualizarMutation.isError) && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(crearMutation.error ?? actualizarMutation.error, 'No se pudo guardar')}
        </p>
      )}

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">Nivel</th>
                <th className="text-right px-5 py-3.5">% Comisión</th>
                <th className="text-right px-5 py-3.5">Estado</th>
                <th className="text-right px-5 py-3.5">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr><td colSpan={4} className="text-center py-8" style={{ color: '#5B6167' }}><Loader2 className="animate-spin inline mr-2" size={16} />Cargando...</td></tr>
              )}
              {!isLoading && items.length === 0 && (
                <tr><td colSpan={4} className="text-center py-8" style={{ color: '#5B6167' }}>Sin registros — agrega el primero arriba</td></tr>
              )}
              {items.map(item => {
                const enEdicion = editando?.id === item.id
                return (
                  <tr key={item.id} className="hover:bg-white/5 transition-colors">
                    <td className="px-5 py-3">
                      {enEdicion ? (
                        <input
                          autoFocus
                          value={editando!.nombre}
                          onChange={(e) => setEditando({ ...editando!, nombre: aMayusculas(e.target.value) })}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') guardarEdicion()
                            if (e.key === 'Escape') setEditando(null)
                          }}
                          className="input max-w-xs capitalize"
                        />
                      ) : (
                        <span className={item.activo ? 'text-white capitalize' : 'line-through capitalize'} style={item.activo ? undefined : { color: '#6B7280' }}>
                          {item.nombre}
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-3 text-right">
                      {enEdicion ? (
                        <input
                          type="number" min={0} max={100} step="0.01"
                          value={editando!.porcentaje_comision}
                          onChange={(e) => setEditando({ ...editando!, porcentaje_comision: e.target.value })}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') guardarEdicion()
                            if (e.key === 'Escape') setEditando(null)
                          }}
                          className="input w-24 text-right"
                        />
                      ) : (
                        <span style={{ color: '#5B6167' }}>{item.porcentaje_comision}%</span>
                      )}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <span className={`badge ${item.activo ? 'badge-success' : 'badge-danger'}`}>
                        {item.activo ? 'Activo' : 'Inactivo'}
                      </span>
                    </td>
                    <td className="px-5 py-3">
                      <div className="flex items-center justify-end gap-1">
                        {enEdicion ? (
                          <>
                            <button
                              onClick={guardarEdicion}
                              disabled={actualizarMutation.isPending}
                              title="Guardar"
                              className="p-2 rounded-lg transition-colors btn-ghost hover:text-emerald-400"
                            >
                              <Check size={16} />
                            </button>
                            <button onClick={() => setEditando(null)} title="Cancelar" className="p-2 rounded-lg transition-colors btn-ghost">
                              <X size={16} />
                            </button>
                          </>
                        ) : (
                          <>
                            <button
                              onClick={() => setEditando({ id: item.id, nombre: item.nombre, porcentaje_comision: item.porcentaje_comision })}
                              title="Editar"
                              className="p-2 rounded-lg transition-colors btn-ghost"
                            >
                              <Pencil size={16} />
                            </button>
                            {item.activo ? (
                              <button
                                onClick={() => actualizarMutation.mutate({ id: item.id, data: { activo: false } })}
                                disabled={actualizarMutation.isPending}
                                title="Eliminar"
                                className="p-2 rounded-lg transition-colors btn-ghost hover:text-red-400"
                              >
                                <Trash2 size={16} />
                              </button>
                            ) : (
                              <button
                                onClick={() => actualizarMutation.mutate({ id: item.id, data: { activo: true } })}
                                disabled={actualizarMutation.isPending}
                                title="Reactivar"
                                className="p-2 rounded-lg transition-colors btn-ghost hover:text-emerald-400"
                              >
                                <RotateCcw size={16} />
                              </button>
                            )}
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

// WHY: cada aseguradora puede tener uno o varios peritos (correo + teléfono
// de contacto) — sub-tabla anidada dentro de la fila expandida de su
// aseguradora, mismo patrón Editar/Eliminar que el resto de Parametrización.
function PeritosDeAseguradora({ aseguradoraId }: { aseguradoraId: string }) {
  const qc = useQueryClient()
  const [nombreNuevo, setNombreNuevo] = useState('')
  const [emailNuevo, setEmailNuevo] = useState('')
  const [telefonoNuevo, setTelefonoNuevo] = useState('')
  const [editando, setEditando] = useState<{ id: string; nombre: string; email: string; telefono: string } | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['peritos', aseguradoraId],
    queryFn: () => peritosApi.list(aseguradoraId, false),
  })
  const peritos: Perito[] = data?.data.data ?? []

  const crearMutation = useMutation({
    mutationFn: () => peritosApi.create(aseguradoraId, {
      nombre: nombreNuevo.trim(), email: emailNuevo.trim(), telefono: telefonoNuevo.trim(),
    }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['peritos', aseguradoraId] })
      setNombreNuevo(''); setEmailNuevo(''); setTelefonoNuevo('')
    },
  })

  const actualizarMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: PeritoUpdate }) => peritosApi.update(id, data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['peritos', aseguradoraId] }); setEditando(null) },
  })

  const guardarEdicion = () => {
    if (!editando) return
    const perito = peritos.find(p => p.id === editando.id)
    if (!perito) return
    const cambios: PeritoUpdate = {}
    if (editando.nombre.trim() && editando.nombre.trim() !== perito.nombre) cambios.nombre = editando.nombre.trim()
    if (editando.email.trim() && editando.email.trim() !== perito.email) cambios.email = editando.email.trim()
    if (editando.telefono.trim() && editando.telefono.trim() !== perito.telefono) cambios.telefono = editando.telefono.trim()
    if (Object.keys(cambios).length > 0) {
      actualizarMutation.mutate({ id: editando.id, data: cambios })
    } else {
      setEditando(null)
    }
  }

  return (
    <div className="pl-9 pr-3 py-3 space-y-3" style={{ background: 'rgba(255,255,255,0.02)' }}>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (nombreNuevo.trim() && emailNuevo.trim() && telefonoNuevo.trim()) crearMutation.mutate()
        }}
        className="grid grid-cols-4 gap-2"
      >
        <input value={nombreNuevo} onChange={(e) => setNombreNuevo(aMayusculas(e.target.value))} placeholder="Nombre del perito" className="input" />
        <input value={emailNuevo} onChange={(e) => setEmailNuevo(e.target.value)} type="email" placeholder="Correo" className="input" />
        <input value={telefonoNuevo} onChange={(e) => setTelefonoNuevo(e.target.value)} placeholder="Teléfono" className="input" />
        <button
          type="submit"
          disabled={!nombreNuevo.trim() || !emailNuevo.trim() || !telefonoNuevo.trim() || crearMutation.isPending}
          className="btn-primary flex items-center justify-center gap-2 text-sm"
        >
          {crearMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />} Agregar perito
        </button>
      </form>
      {(crearMutation.isError || actualizarMutation.isError) && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(crearMutation.error ?? actualizarMutation.error, 'No se pudo guardar')}
        </p>
      )}

      {isLoading ? (
        <p className="text-xs flex items-center gap-1.5" style={{ color: '#5B6167' }}><Loader2 size={12} className="animate-spin" />Cargando peritos...</p>
      ) : peritos.length === 0 ? (
        <p className="text-xs" style={{ color: '#5B6167' }}>Sin peritos registrados para esta aseguradora.</p>
      ) : (
        <table className="table-dark w-full">
          <thead>
            <tr>
              <th className="text-left px-3 py-2">Nombre</th>
              <th className="text-left px-3 py-2">Correo</th>
              <th className="text-left px-3 py-2">Teléfono</th>
              <th className="text-right px-3 py-2">Estado</th>
              <th className="text-right px-3 py-2">Acciones</th>
            </tr>
          </thead>
          <tbody>
            {peritos.map(p => {
              const enEdicion = editando?.id === p.id
              return (
                <tr key={p.id}>
                  <td className="px-3 py-2">
                    {enEdicion ? (
                      <input
                        autoFocus value={editando!.nombre}
                        onChange={(e) => setEditando({ ...editando!, nombre: aMayusculas(e.target.value) })}
                        onKeyDown={(e) => { if (e.key === 'Enter') guardarEdicion(); if (e.key === 'Escape') setEditando(null) }}
                        className="input"
                      />
                    ) : (
                      <span className={p.activo ? 'text-white' : 'line-through'} style={p.activo ? undefined : { color: '#6B7280' }}>{p.nombre}</span>
                    )}
                  </td>
                  <td className="px-3 py-2">
                    {enEdicion ? (
                      <input
                        value={editando!.email}
                        onChange={(e) => setEditando({ ...editando!, email: e.target.value })}
                        onKeyDown={(e) => { if (e.key === 'Enter') guardarEdicion(); if (e.key === 'Escape') setEditando(null) }}
                        className="input"
                      />
                    ) : (
                      <span style={{ color: '#5B6167' }}>{p.email}</span>
                    )}
                  </td>
                  <td className="px-3 py-2">
                    {enEdicion ? (
                      <input
                        value={editando!.telefono}
                        onChange={(e) => setEditando({ ...editando!, telefono: e.target.value })}
                        onKeyDown={(e) => { if (e.key === 'Enter') guardarEdicion(); if (e.key === 'Escape') setEditando(null) }}
                        className="input"
                      />
                    ) : (
                      <span style={{ color: '#5B6167' }}>{p.telefono}</span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-right">
                    <span className={`badge ${p.activo ? 'badge-success' : 'badge-neutral'}`}>{p.activo ? 'Activo' : 'Inactivo'}</span>
                  </td>
                  <td className="px-3 py-2">
                    <div className="flex items-center justify-end gap-1">
                      {enEdicion ? (
                        <>
                          <button onClick={guardarEdicion} disabled={actualizarMutation.isPending} title="Guardar" className="p-1.5 rounded-lg transition-colors btn-ghost hover:text-emerald-400"><Check size={14} /></button>
                          <button onClick={() => setEditando(null)} title="Cancelar" className="p-1.5 rounded-lg transition-colors btn-ghost"><X size={14} /></button>
                        </>
                      ) : (
                        <>
                          <button
                            onClick={() => setEditando({ id: p.id, nombre: p.nombre, email: p.email, telefono: p.telefono })}
                            title="Editar" className="p-1.5 rounded-lg transition-colors btn-ghost"
                          >
                            <Pencil size={14} />
                          </button>
                          {p.activo ? (
                            <button
                              onClick={() => actualizarMutation.mutate({ id: p.id, data: { activo: false } })}
                              disabled={actualizarMutation.isPending} title="Eliminar" className="p-1.5 rounded-lg transition-colors btn-ghost hover:text-red-400"
                            >
                              <Trash2 size={14} />
                            </button>
                          ) : (
                            <button
                              onClick={() => actualizarMutation.mutate({ id: p.id, data: { activo: true } })}
                              disabled={actualizarMutation.isPending} title="Reactivar" className="p-1.5 rounded-lg transition-colors btn-ghost hover:text-emerald-400"
                            >
                              <RotateCcw size={14} />
                            </button>
                          )}
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
    </div>
  )
}

// WHY: ciudades anidadas bajo su departamento — mismo patrón que
// PeritosDeAseguradora, pero filtrado por query param (departamento_id)
// en vez de un recurso anidado por URL, porque así ya expone el backend
// GET /catalogos/ciudades.
function CiudadesDeDepartamento({ departamentoId }: { departamentoId: string }) {
  const qc = useQueryClient()
  const [nombreNuevo, setNombreNuevo] = useState('')
  const [codigoDaneNuevo, setCodigoDaneNuevo] = useState('')
  const [editando, setEditando] = useState<{ id: string; nombre: string; codigo_dane: string } | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['ciudades', departamentoId, 'todas'],
    queryFn: () => catalogosApi.ciudades(departamentoId, false),
  })
  const ciudades: Ciudad[] = data?.data.data ?? []

  const crearMutation = useMutation({
    mutationFn: () => ciudadesApi.create({
      departamento_id: departamentoId, nombre: nombreNuevo.trim(),
      codigo_dane: codigoDaneNuevo.trim() || undefined,
    }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['ciudades', departamentoId] })
      setNombreNuevo('')
      setCodigoDaneNuevo('')
    },
  })

  const actualizarMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: { nombre?: string; codigo_dane?: string; activo?: boolean } }) =>
      ciudadesApi.update(id, data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['ciudades', departamentoId] }); setEditando(null) },
  })

  const guardarEdicion = () => {
    if (!editando) return
    const ciudad = ciudades.find(c => c.id === editando.id)
    if (!ciudad) return
    const nombre = editando.nombre.trim()
    const codigoDane = editando.codigo_dane.trim()
    const cambios: { nombre?: string; codigo_dane?: string } = {}
    if (nombre && nombre !== ciudad.nombre) cambios.nombre = nombre
    if (codigoDane !== (ciudad.codigo_dane ?? '')) cambios.codigo_dane = codigoDane
    if (Object.keys(cambios).length > 0) {
      actualizarMutation.mutate({ id: editando.id, data: cambios })
    } else {
      setEditando(null)
    }
  }

  return (
    <div className="pl-9 pr-3 py-3 space-y-3" style={{ background: 'rgba(255,255,255,0.02)' }}>
      <form
        onSubmit={(e) => { e.preventDefault(); if (nombreNuevo.trim()) crearMutation.mutate() }}
        className="flex gap-2"
      >
        <input value={nombreNuevo} onChange={(e) => setNombreNuevo(aMayusculas(e.target.value))} placeholder="Nueva ciudad..." className="input max-w-xs" />
        <input
          value={codigoDaneNuevo} onChange={(e) => setCodigoDaneNuevo(e.target.value)}
          placeholder="Cód. DANE" maxLength={5} className="input w-28"
        />
        <button
          type="submit"
          disabled={!nombreNuevo.trim() || crearMutation.isPending}
          className="btn-primary flex items-center justify-center gap-2 text-sm"
        >
          {crearMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />} Agregar ciudad
        </button>
      </form>
      {(crearMutation.isError || actualizarMutation.isError) && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(crearMutation.error ?? actualizarMutation.error, 'No se pudo guardar')}
        </p>
      )}

      {isLoading ? (
        <p className="text-xs flex items-center gap-1.5" style={{ color: '#5B6167' }}><Loader2 size={12} className="animate-spin" />Cargando ciudades...</p>
      ) : ciudades.length === 0 ? (
        <p className="text-xs" style={{ color: '#5B6167' }}>Sin ciudades registradas para este departamento.</p>
      ) : (
        <table className="table-dark w-full">
          <thead>
            <tr>
              <th className="text-left px-3 py-2">Nombre</th>
              <th className="text-left px-3 py-2">Cód. DANE</th>
              <th className="text-right px-3 py-2">Estado</th>
              <th className="text-right px-3 py-2">Acciones</th>
            </tr>
          </thead>
          <tbody>
            {ciudades.map(c => {
              const enEdicion = editando?.id === c.id
              return (
                <tr key={c.id}>
                  <td className="px-3 py-2">
                    {enEdicion ? (
                      <input
                        autoFocus value={editando!.nombre}
                        onChange={(e) => setEditando({ ...editando!, nombre: aMayusculas(e.target.value) })}
                        onKeyDown={(e) => { if (e.key === 'Enter') guardarEdicion(); if (e.key === 'Escape') setEditando(null) }}
                        className="input"
                      />
                    ) : (
                      <span className={c.activo ? 'text-white' : 'line-through'} style={c.activo ? undefined : { color: '#6B7280' }}>{c.nombre}</span>
                    )}
                  </td>
                  <td className="px-3 py-2">
                    {enEdicion ? (
                      <input
                        value={editando!.codigo_dane}
                        onChange={(e) => setEditando({ ...editando!, codigo_dane: e.target.value })}
                        onKeyDown={(e) => { if (e.key === 'Enter') guardarEdicion(); if (e.key === 'Escape') setEditando(null) }}
                        maxLength={5} className="input w-24 mono"
                      />
                    ) : (
                      <span className="mono text-xs" style={{ color: '#5B6167' }}>{c.codigo_dane || '—'}</span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-right">
                    <span className={`badge ${c.activo ? 'badge-success' : 'badge-neutral'}`}>{c.activo ? 'Activa' : 'Inactiva'}</span>
                  </td>
                  <td className="px-3 py-2">
                    <div className="flex items-center justify-end gap-1">
                      {enEdicion ? (
                        <>
                          <button onClick={guardarEdicion} disabled={actualizarMutation.isPending} title="Guardar" className="p-1.5 rounded-lg transition-colors btn-ghost hover:text-emerald-400"><Check size={14} /></button>
                          <button onClick={() => setEditando(null)} title="Cancelar" className="p-1.5 rounded-lg transition-colors btn-ghost"><X size={14} /></button>
                        </>
                      ) : (
                        <>
                          <button
                            onClick={() => setEditando({ id: c.id, nombre: c.nombre, codigo_dane: c.codigo_dane ?? '' })}
                            title="Editar" className="p-1.5 rounded-lg transition-colors btn-ghost"
                          >
                            <Pencil size={14} />
                          </button>
                          {c.activo ? (
                            <button
                              onClick={() => actualizarMutation.mutate({ id: c.id, data: { activo: false } })}
                              disabled={actualizarMutation.isPending} title="Eliminar" className="p-1.5 rounded-lg transition-colors btn-ghost hover:text-red-400"
                            >
                              <Trash2 size={14} />
                            </button>
                          ) : (
                            <button
                              onClick={() => actualizarMutation.mutate({ id: c.id, data: { activo: true } })}
                              disabled={actualizarMutation.isPending} title="Reactivar" className="p-1.5 rounded-lg transition-colors btn-ghost hover:text-emerald-400"
                            >
                              <RotateCcw size={14} />
                            </button>
                          )}
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
    </div>
  )
}

// WHY: catálogo administrado de departamentos (pedido explícito del
// usuario, ago 2026), con sus ciudades anidadas (1 departamento : N
// ciudades) expandibles por fila — mismo patrón que AseguradorasTab/Peritos.
function DepartamentosTab() {
  const qc = useQueryClient()
  const [nombreNuevo, setNombreNuevo] = useState('')
  const [codigoDaneNuevo, setCodigoDaneNuevo] = useState('')
  const [editando, setEditando] = useState<{ id: string; nombre: string; codigo_dane: string } | null>(null)
  const [expandido, setExpandido] = useState<string | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['departamentos-admin'],
    queryFn: () => catalogosApi.departamentos(false),
  })
  const items: Departamento[] = data?.data.data ?? []

  const crearMutation = useMutation({
    mutationFn: () => departamentosApi.create({
      nombre: nombreNuevo.trim(), codigo_dane: codigoDaneNuevo.trim() || undefined,
    }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['departamentos-admin'] })
      setNombreNuevo('')
      setCodigoDaneNuevo('')
    },
  })

  const actualizarMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: { nombre?: string; codigo_dane?: string; activo?: boolean } }) =>
      departamentosApi.update(id, data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['departamentos-admin'] }); setEditando(null) },
  })

  const guardarEdicion = () => {
    if (!editando) return
    const item = items.find(i => i.id === editando.id)
    if (!item) return
    const nombre = editando.nombre.trim()
    const codigoDane = editando.codigo_dane.trim()
    const cambios: { nombre?: string; codigo_dane?: string } = {}
    if (nombre && nombre !== item.nombre) cambios.nombre = nombre
    if (codigoDane !== (item.codigo_dane ?? '')) cambios.codigo_dane = codigoDane
    if (Object.keys(cambios).length > 0) {
      actualizarMutation.mutate({ id: editando.id, data: cambios })
    } else {
      setEditando(null)
    }
  }

  return (
    <div className="space-y-4">
      <form
        onSubmit={(e) => { e.preventDefault(); if (nombreNuevo.trim()) crearMutation.mutate() }}
        className="flex gap-2"
      >
        <input value={nombreNuevo} onChange={(e) => setNombreNuevo(aMayusculas(e.target.value))} placeholder="Nuevo departamento..." className="input max-w-xs" />
        <input
          value={codigoDaneNuevo} onChange={(e) => setCodigoDaneNuevo(e.target.value)}
          placeholder="Cód. DANE" maxLength={2} className="input w-28"
        />
        <button type="submit" disabled={!nombreNuevo.trim() || crearMutation.isPending} className="btn-primary px-4 flex items-center gap-2">
          {crearMutation.isPending ? <Loader2 size={16} className="animate-spin" /> : <Plus size={16} />} Agregar
        </button>
      </form>
      {(crearMutation.isError || actualizarMutation.isError) && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(crearMutation.error ?? actualizarMutation.error, 'No se pudo guardar')}
        </p>
      )}

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">Departamento</th>
                <th className="text-left px-5 py-3.5">Cód. DANE</th>
                <th className="text-right px-5 py-3.5">Estado</th>
                <th className="text-right px-5 py-3.5">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr><td colSpan={4} className="text-center py-8" style={{ color: '#5B6167' }}><Loader2 className="animate-spin inline mr-2" size={16} />Cargando...</td></tr>
              )}
              {!isLoading && items.length === 0 && (
                <tr><td colSpan={4} className="text-center py-8" style={{ color: '#5B6167' }}>Sin departamentos registrados todavía — agrega el primero arriba</td></tr>
              )}
              {items.map(item => {
                const enEdicion = editando?.id === item.id
                const expandida = expandido === item.id
                return (
                  <Fragment key={item.id}>
                    <tr className="hover:bg-white/5 transition-colors">
                      <td className="px-5 py-3">
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => setExpandido(expandida ? null : item.id)}
                            title={expandida ? 'Ocultar ciudades' : 'Ver ciudades'}
                            className="p-1 rounded btn-ghost shrink-0"
                          >
                            <ChevronRight size={14} className="transition-transform" style={{ transform: expandida ? 'rotate(90deg)' : undefined }} />
                          </button>
                          {enEdicion ? (
                            <input
                              autoFocus value={editando!.nombre}
                              onChange={(e) => setEditando({ ...editando!, nombre: aMayusculas(e.target.value) })}
                              onKeyDown={(e) => { if (e.key === 'Enter') guardarEdicion(); if (e.key === 'Escape') setEditando(null) }}
                              className="input max-w-xs"
                            />
                          ) : (
                            <span className={item.activo ? 'text-white' : 'line-through'} style={item.activo ? undefined : { color: '#6B7280' }}>
                              {item.nombre}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-5 py-3">
                        {enEdicion ? (
                          <input
                            value={editando!.codigo_dane}
                            onChange={(e) => setEditando({ ...editando!, codigo_dane: e.target.value })}
                            onKeyDown={(e) => { if (e.key === 'Enter') guardarEdicion(); if (e.key === 'Escape') setEditando(null) }}
                            maxLength={2} className="input w-20 mono"
                          />
                        ) : (
                          <span className="mono text-xs" style={{ color: '#5B6167' }}>{item.codigo_dane || '—'}</span>
                        )}
                      </td>
                      <td className="px-5 py-3 text-right">
                        <span className={`badge ${item.activo ? 'badge-success' : 'badge-neutral'}`}>{item.activo ? 'Activo' : 'Inactivo'}</span>
                      </td>
                      <td className="px-5 py-3">
                        <div className="flex items-center justify-end gap-1">
                          {enEdicion ? (
                            <>
                              <button onClick={guardarEdicion} disabled={actualizarMutation.isPending} title="Guardar" className="p-2 rounded-lg transition-colors btn-ghost hover:text-emerald-400"><Check size={16} /></button>
                              <button onClick={() => setEditando(null)} title="Cancelar" className="p-2 rounded-lg transition-colors btn-ghost"><X size={16} /></button>
                            </>
                          ) : (
                            <>
                              <button
                                onClick={() => setEditando({ id: item.id, nombre: item.nombre, codigo_dane: item.codigo_dane ?? '' })}
                                title="Editar" className="p-2 rounded-lg transition-colors btn-ghost"
                              >
                                <Pencil size={16} />
                              </button>
                              {item.activo ? (
                                <button
                                  onClick={() => actualizarMutation.mutate({ id: item.id, data: { activo: false } })}
                                  disabled={actualizarMutation.isPending} title="Eliminar" className="p-2 rounded-lg transition-colors btn-ghost hover:text-red-400"
                                >
                                  <Trash2 size={16} />
                                </button>
                              ) : (
                                <button
                                  onClick={() => actualizarMutation.mutate({ id: item.id, data: { activo: true } })}
                                  disabled={actualizarMutation.isPending} title="Reactivar" className="p-2 rounded-lg transition-colors btn-ghost hover:text-emerald-400"
                                >
                                  <RotateCcw size={16} />
                                </button>
                              )}
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                    {expandida && (
                      <tr>
                        <td colSpan={4} className="p-0">
                          <CiudadesDeDepartamento departamentoId={item.id} />
                        </td>
                      </tr>
                    )}
                  </Fragment>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

// WHY (QA Yasmin #3): catálogo de países — obligatorio en Cliente para
// Facturación Electrónica. Mismo patrón CRUD que DepartamentosTab, sin
// expandible (no tiene hijos, a diferencia de Departamento/Ciudad).
function PaisesTab() {
  const qc = useQueryClient()
  const [nombreNuevo, setNombreNuevo] = useState('')
  const [codigoIsoNuevo, setCodigoIsoNuevo] = useState('')
  const [editando, setEditando] = useState<{ id: string; nombre: string; codigo_iso: string } | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['paises-admin'],
    queryFn: () => catalogosApi.paises(false),
  })
  const items: Pais[] = data?.data.data ?? []

  const crearMutation = useMutation({
    mutationFn: () => paisesApi.create({
      nombre: nombreNuevo.trim(), codigo_iso: codigoIsoNuevo.trim() || undefined,
    }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['paises-admin'] })
      setNombreNuevo('')
      setCodigoIsoNuevo('')
    },
  })

  const actualizarMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: { nombre?: string; codigo_iso?: string; activo?: boolean } }) =>
      paisesApi.update(id, data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['paises-admin'] }); setEditando(null) },
  })

  const guardarEdicion = () => {
    if (!editando) return
    const item = items.find(i => i.id === editando.id)
    if (!item) return
    const nombre = editando.nombre.trim()
    const codigoIso = editando.codigo_iso.trim()
    const cambios: { nombre?: string; codigo_iso?: string } = {}
    if (nombre && nombre !== item.nombre) cambios.nombre = nombre
    if (codigoIso !== (item.codigo_iso ?? '')) cambios.codigo_iso = codigoIso
    if (Object.keys(cambios).length > 0) {
      actualizarMutation.mutate({ id: editando.id, data: cambios })
    } else {
      setEditando(null)
    }
  }

  return (
    <div className="space-y-4">
      <form
        onSubmit={(e) => { e.preventDefault(); if (nombreNuevo.trim()) crearMutation.mutate() }}
        className="flex gap-2"
      >
        <input value={nombreNuevo} onChange={(e) => setNombreNuevo(aMayusculas(e.target.value))} placeholder="Nuevo país..." className="input max-w-xs" />
        <input
          value={codigoIsoNuevo} onChange={(e) => setCodigoIsoNuevo(e.target.value.toUpperCase())}
          placeholder="Cód. ISO" maxLength={3} className="input w-28"
        />
        <button type="submit" disabled={!nombreNuevo.trim() || crearMutation.isPending} className="btn-primary px-4 flex items-center gap-2">
          {crearMutation.isPending ? <Loader2 size={16} className="animate-spin" /> : <Plus size={16} />} Agregar
        </button>
      </form>
      {(crearMutation.isError || actualizarMutation.isError) && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(crearMutation.error ?? actualizarMutation.error, 'No se pudo guardar')}
        </p>
      )}

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">País</th>
                <th className="text-left px-5 py-3.5">Cód. ISO</th>
                <th className="text-right px-5 py-3.5">Estado</th>
                <th className="text-right px-5 py-3.5">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr><td colSpan={4} className="text-center py-8" style={{ color: '#5B6167' }}><Loader2 className="animate-spin inline mr-2" size={16} />Cargando...</td></tr>
              )}
              {!isLoading && items.length === 0 && (
                <tr><td colSpan={4} className="text-center py-8" style={{ color: '#5B6167' }}>Sin países registrados todavía — agrega el primero arriba</td></tr>
              )}
              {items.map(item => {
                const enEdicion = editando?.id === item.id
                return (
                  <tr key={item.id} className="hover:bg-white/5 transition-colors">
                    <td className="px-5 py-3">
                      {enEdicion ? (
                        <input
                          autoFocus value={editando!.nombre}
                          onChange={(e) => setEditando({ ...editando!, nombre: aMayusculas(e.target.value) })}
                          onKeyDown={(e) => { if (e.key === 'Enter') guardarEdicion(); if (e.key === 'Escape') setEditando(null) }}
                          className="input max-w-xs"
                        />
                      ) : (
                        <span className={item.activo ? 'text-white' : 'line-through'} style={item.activo ? undefined : { color: '#6B7280' }}>
                          {item.nombre}
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-3">
                      {enEdicion ? (
                        <input
                          value={editando!.codigo_iso}
                          onChange={(e) => setEditando({ ...editando!, codigo_iso: e.target.value.toUpperCase() })}
                          onKeyDown={(e) => { if (e.key === 'Enter') guardarEdicion(); if (e.key === 'Escape') setEditando(null) }}
                          maxLength={3} className="input w-20 mono"
                        />
                      ) : (
                        <span className="mono text-xs" style={{ color: '#5B6167' }}>{item.codigo_iso || '—'}</span>
                      )}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <span className={`badge ${item.activo ? 'badge-success' : 'badge-neutral'}`}>{item.activo ? 'Activo' : 'Inactivo'}</span>
                    </td>
                    <td className="px-5 py-3">
                      <div className="flex items-center justify-end gap-1">
                        {enEdicion ? (
                          <>
                            <button onClick={guardarEdicion} disabled={actualizarMutation.isPending} title="Guardar" className="p-2 rounded-lg transition-colors btn-ghost hover:text-emerald-400"><Check size={16} /></button>
                            <button onClick={() => setEditando(null)} title="Cancelar" className="p-2 rounded-lg transition-colors btn-ghost"><X size={16} /></button>
                          </>
                        ) : (
                          <>
                            <button
                              onClick={() => setEditando({ id: item.id, nombre: item.nombre, codigo_iso: item.codigo_iso ?? '' })}
                              title="Editar" className="p-2 rounded-lg transition-colors btn-ghost"
                            >
                              <Pencil size={16} />
                            </button>
                            {item.activo ? (
                              <button
                                onClick={() => actualizarMutation.mutate({ id: item.id, data: { activo: false } })}
                                disabled={actualizarMutation.isPending} title="Eliminar" className="p-2 rounded-lg transition-colors btn-ghost hover:text-red-400"
                              >
                                <Trash2 size={16} />
                              </button>
                            ) : (
                              <button
                                onClick={() => actualizarMutation.mutate({ id: item.id, data: { activo: true } })}
                                disabled={actualizarMutation.isPending} title="Reactivar" className="p-2 rounded-lg transition-colors btn-ghost hover:text-emerald-400"
                              >
                                <RotateCcw size={16} />
                              </button>
                            )}
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

// WHY (QA Yasmin #20): catálogo de importadores, para asociarlo a Marca
// (ver MarcasVehiculoTab más abajo) — mismo patrón simple que Aseguradora.
function ImportadoresTab() {
  const qc = useQueryClient()
  const [nombreNuevo, setNombreNuevo] = useState('')
  const [editando, setEditando] = useState<{ id: string; nombre: string } | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['importadores-admin'],
    queryFn: () => catalogosApi.importadores(false),
  })
  const items: Importador[] = data?.data.data ?? []

  const crearMutation = useMutation({
    mutationFn: () => importadoresApi.create({ nombre: nombreNuevo.trim() }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['importadores-admin'] })
      qc.invalidateQueries({ queryKey: ['importadores'] })
      setNombreNuevo('')
    },
  })

  const actualizarMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: ImportadorUpdate }) => importadoresApi.update(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['importadores-admin'] })
      qc.invalidateQueries({ queryKey: ['importadores'] })
      setEditando(null)
    },
  })

  const guardarEdicion = () => {
    if (!editando) return
    const item = items.find(i => i.id === editando.id)
    if (!item) return
    const nombre = editando.nombre.trim()
    if (nombre && nombre !== item.nombre) {
      actualizarMutation.mutate({ id: editando.id, data: { nombre } })
    } else {
      setEditando(null)
    }
  }

  return (
    <div className="space-y-4">
      <form
        onSubmit={(e) => { e.preventDefault(); if (nombreNuevo.trim()) crearMutation.mutate() }}
        className="flex gap-2"
      >
        <input value={nombreNuevo} onChange={(e) => setNombreNuevo(aMayusculas(e.target.value))} placeholder="Nuevo importador..." className="input max-w-xs" />
        <button type="submit" disabled={!nombreNuevo.trim() || crearMutation.isPending} className="btn-primary px-4 flex items-center gap-2">
          {crearMutation.isPending ? <Loader2 size={16} className="animate-spin" /> : <Plus size={16} />} Agregar
        </button>
      </form>
      {(crearMutation.isError || actualizarMutation.isError) && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(crearMutation.error ?? actualizarMutation.error, 'No se pudo guardar')}
        </p>
      )}

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">Importador</th>
                <th className="text-right px-5 py-3.5">Estado</th>
                <th className="text-right px-5 py-3.5">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr><td colSpan={3} className="text-center py-8" style={{ color: '#5B6167' }}><Loader2 className="animate-spin inline mr-2" size={16} />Cargando...</td></tr>
              )}
              {!isLoading && items.length === 0 && (
                <tr><td colSpan={3} className="text-center py-8" style={{ color: '#5B6167' }}>Sin importadores registrados todavía — agrega el primero arriba</td></tr>
              )}
              {items.map(item => {
                const enEdicion = editando?.id === item.id
                return (
                  <tr key={item.id} className="hover:bg-white/5 transition-colors">
                    <td className="px-5 py-3">
                      {enEdicion ? (
                        <input
                          autoFocus value={editando!.nombre}
                          onChange={(e) => setEditando({ ...editando!, nombre: aMayusculas(e.target.value) })}
                          onKeyDown={(e) => { if (e.key === 'Enter') guardarEdicion(); if (e.key === 'Escape') setEditando(null) }}
                          className="input max-w-xs"
                        />
                      ) : (
                        <span className={item.activo ? 'text-white' : 'line-through'} style={item.activo ? undefined : { color: '#6B7280' }}>
                          {item.nombre}
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <span className={`badge ${item.activo ? 'badge-success' : 'badge-neutral'}`}>{item.activo ? 'Activo' : 'Inactivo'}</span>
                    </td>
                    <td className="px-5 py-3">
                      <div className="flex items-center justify-end gap-1">
                        {enEdicion ? (
                          <>
                            <button onClick={guardarEdicion} disabled={actualizarMutation.isPending} title="Guardar" className="p-2 rounded-lg transition-colors btn-ghost hover:text-emerald-400"><Check size={16} /></button>
                            <button onClick={() => setEditando(null)} title="Cancelar" className="p-2 rounded-lg transition-colors btn-ghost"><X size={16} /></button>
                          </>
                        ) : (
                          <>
                            <button
                              onClick={() => setEditando({ id: item.id, nombre: item.nombre })}
                              title="Editar" className="p-2 rounded-lg transition-colors btn-ghost"
                            >
                              <Pencil size={16} />
                            </button>
                            {item.activo ? (
                              <button
                                onClick={() => actualizarMutation.mutate({ id: item.id, data: { activo: false } })}
                                disabled={actualizarMutation.isPending} title="Eliminar" className="p-2 rounded-lg transition-colors btn-ghost hover:text-red-400"
                              >
                                <Trash2 size={16} />
                              </button>
                            ) : (
                              <button
                                onClick={() => actualizarMutation.mutate({ id: item.id, data: { activo: true } })}
                                disabled={actualizarMutation.isPending} title="Reactivar" className="p-2 rounded-lg transition-colors btn-ghost hover:text-emerald-400"
                              >
                                <RotateCcw size={16} />
                              </button>
                            )}
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

// WHY (multimarcas): las marcas de vehículo se crean "al vuelo" desde
// Vehículos (ver catalogosApi.crearOReusarMarca) — acá solo se administra
// cuáles son "propias" (las que la empresa representa oficialmente) y su
// logo, que se agrega junto al de la empresa en los 7 formatos PDF cuando
// una orden es de esa marca (ver DocumentoService._contexto_base).
function MarcasVehiculoTab() {
  const qc = useQueryClient()
  const invalidar = () => qc.invalidateQueries({ queryKey: ['marcas-vehiculo-admin'] })
  const [nombreNuevo, setNombreNuevo] = useState('')
  const [aEliminar, setAEliminar] = useState<Marca | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['marcas-vehiculo-admin'],
    queryFn: () => catalogosApi.marcas(),
  })
  const items: Marca[] = data?.data.data ?? []

  // WHY (QA Yasmin #20): Marca -> Importador, administrado desde acá mismo.
  const { data: importadores } = useQuery({
    queryKey: ['importadores'],
    queryFn: () => catalogosApi.importadores(),
  })

  const crearMutation = useMutation({
    mutationFn: () => catalogosApi.crearOReusarMarca(nombreNuevo.trim()),
    onSuccess: () => { invalidar(); setNombreNuevo('') },
  })
  const togglePropiaMutation = useMutation({
    mutationFn: ({ id, es_propia }: { id: string; es_propia: boolean }) => marcasVehiculoApi.actualizar(id, { es_propia }),
    onSuccess: invalidar,
  })
  const asignarImportadorMutation = useMutation({
    mutationFn: ({ id, importador_id }: { id: string; importador_id: string | null }) =>
      marcasVehiculoApi.actualizar(id, { importador_id }),
    onSuccess: invalidar,
  })
  const subirLogoMutation = useMutation({
    mutationFn: ({ id, archivo }: { id: string; archivo: Blob }) => marcasVehiculoApi.subirLogo(id, archivo),
    onSuccess: invalidar,
  })
  const quitarLogoMutation = useMutation({
    mutationFn: (id: string) => marcasVehiculoApi.quitarLogo(id),
    onSuccess: invalidar,
  })
  const eliminarMutation = useMutation({
    mutationFn: (id: string) => marcasVehiculoApi.eliminar(id),
    onSuccess: () => { invalidar(); setAEliminar(null) },
  })

  return (
    <div className="space-y-4">
      <p className="text-sm" style={{ color: '#5B6167' }}>
        Marca la(s) marca(s) que la empresa representa oficialmente — su logo aparecerá junto al
        de la empresa en los 7 formatos PDF cuando el vehículo de la orden sea de esa marca. Las
        marcas también se crean automáticamente al registrar un vehículo en Vehículos.
      </p>
      <form
        onSubmit={(e) => { e.preventDefault(); if (nombreNuevo.trim()) crearMutation.mutate() }}
        className="flex gap-2"
      >
        <input value={nombreNuevo} onChange={(e) => setNombreNuevo(aMayusculas(e.target.value))} placeholder="Nueva marca..." className="input max-w-xs" />
        <button type="submit" disabled={!nombreNuevo.trim() || crearMutation.isPending} className="btn-primary px-4 flex items-center gap-2">
          {crearMutation.isPending ? <Loader2 size={16} className="animate-spin" /> : <Plus size={16} />} Agregar
        </button>
      </form>
      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">Marca</th>
                <th className="text-left px-5 py-3.5">Importador</th>
                <th className="text-center px-5 py-3.5">Marca propia</th>
                <th className="text-left px-5 py-3.5">Logo</th>
                <th className="text-right px-5 py-3.5">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr><td colSpan={5} className="text-center py-8" style={{ color: '#5B6167' }}><Loader2 className="animate-spin inline mr-2" size={16} />Cargando...</td></tr>
              )}
              {!isLoading && items.length === 0 && (
                <tr><td colSpan={5} className="text-center py-8" style={{ color: '#5B6167' }}>Sin marcas registradas todavía — agrega la primera arriba</td></tr>
              )}
              {items.map(item => (
                <tr key={item.id} className="hover:bg-white/5 transition-colors">
                  <td className="px-5 py-3 text-white">{item.nombre}</td>
                  <td className="px-5 py-3">
                    <select
                      value={item.importador_id ?? ''}
                      onChange={(e) => asignarImportadorMutation.mutate({ id: item.id, importador_id: e.target.value || null })}
                      disabled={asignarImportadorMutation.isPending}
                      className="input text-xs py-1.5"
                    >
                      <option value="">Sin asignar</option>
                      {importadores?.data.data.map(i => <option key={i.id} value={i.id}>{i.nombre}</option>)}
                    </select>
                  </td>
                  <td className="px-5 py-3 text-center">
                    <input
                      type="checkbox"
                      checked={item.es_propia}
                      onChange={(e) => togglePropiaMutation.mutate({ id: item.id, es_propia: e.target.checked })}
                      disabled={togglePropiaMutation.isPending}
                      className="w-4 h-4 cursor-pointer"
                    />
                  </td>
                  <td className="px-5 py-3">
                    {!item.es_propia ? (
                      <span className="text-xs" style={{ color: '#6B7280' }}>Marca "propia" para habilitar logo</span>
                    ) : (
                      <div className="flex items-center gap-3">
                        {item.logo_url ? (
                          <>
                            <img src={item.logo_url} alt={`Logo ${item.nombre}`} className="w-10 h-10 object-contain rounded bg-white p-1" />
                            <button
                              onClick={() => quitarLogoMutation.mutate(item.id)}
                              disabled={quitarLogoMutation.isPending}
                              className="btn-ghost text-xs px-2 py-1 flex items-center gap-1"
                              style={{ color: '#EF4444' }}
                            >
                              <Trash2 size={12} /> Quitar
                            </button>
                          </>
                        ) : (
                          <span className="text-xs" style={{ color: '#5B6167' }}>Sin logo</span>
                        )}
                        <label className="btn-ghost text-xs px-2 py-1 flex items-center gap-1 cursor-pointer">
                          {subirLogoMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : <Upload size={12} />}
                          {item.logo_url ? 'Reemplazar' : 'Subir'}
                          <input
                            type="file" accept="image/png,image/jpeg" className="hidden"
                            onChange={(e) => { const f = e.target.files?.[0]; if (f) subirLogoMutation.mutate({ id: item.id, archivo: f }) }}
                          />
                        </label>
                      </div>
                    )}
                  </td>
                  <td className="px-5 py-3 text-right">
                    <button
                      onClick={() => setAEliminar(item)}
                      title="Eliminar marca"
                      className="p-2 rounded-lg transition-colors btn-ghost hover:text-red-400"
                    >
                      <Trash2 size={16} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {(crearMutation.isError || togglePropiaMutation.isError || subirLogoMutation.isError || quitarLogoMutation.isError) && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(
            crearMutation.error ?? togglePropiaMutation.error ?? subirLogoMutation.error ?? quitarLogoMutation.error,
            'No se pudo guardar',
          )}
        </p>
      )}

      {aEliminar && (
        <Modal title="Eliminar marca" onClose={() => setAEliminar(null)}>
          <div className="space-y-4">
            <p className="text-sm text-white">
              ¿Eliminar la marca "{aEliminar.nombre}"? Esta acción no se puede deshacer.
            </p>
            <p className="text-xs" style={{ color: '#5B6167' }}>
              Si hay vehículos registrados con esta marca, no se podrá eliminar.
            </p>
            {eliminarMutation.isError && (
              <p className="text-xs" style={{ color: '#EF4444' }}>{apiErrorMessage(eliminarMutation.error, 'No se pudo eliminar')}</p>
            )}
            <div className="flex gap-2 justify-end">
              <button onClick={() => setAEliminar(null)} className="btn-ghost text-sm px-3 py-1.5">Cancelar</button>
              <button
                onClick={() => eliminarMutation.mutate(aEliminar.id)}
                disabled={eliminarMutation.isPending}
                className="btn-danger text-sm px-3 py-1.5 flex items-center gap-1.5"
              >
                {eliminarMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <Trash2 size={14} />} Eliminar
              </button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  )
}

// WHY: catálogo administrado de aseguradoras (Fase 3 CTI — Recepción), con
// sus peritos anidados (1 aseguradora : N peritos) expandibles por fila.
function AseguradorasTab() {
  const qc = useQueryClient()
  const [nombreNuevo, setNombreNuevo] = useState('')
  const [nitNuevo, setNitNuevo] = useState('')
  const [editando, setEditando] = useState<{ id: string; nombre: string; nit: string; tiene_convenio: boolean } | null>(null)
  const [expandido, setExpandido] = useState<string | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['aseguradoras-admin'],
    queryFn: () => catalogosApi.aseguradoras(false),
  })
  const items: Aseguradora[] = data?.data.data ?? []

  const crearMutation = useMutation({
    mutationFn: () => aseguradorasApi.create({ nombre: nombreNuevo.trim(), nit: nitNuevo.trim() || undefined }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['aseguradoras-admin'] }); setNombreNuevo(''); setNitNuevo('') },
  })

  const actualizarMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: AseguradoraUpdate }) => aseguradorasApi.update(id, data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['aseguradoras-admin'] }); setEditando(null) },
  })

  const guardarEdicion = () => {
    if (!editando) return
    const item = items.find(i => i.id === editando.id)
    if (!item) return
    const cambios: AseguradoraUpdate = {}
    if (editando.nombre.trim() && editando.nombre.trim() !== item.nombre) cambios.nombre = editando.nombre.trim()
    if (editando.nit.trim() !== (item.nit ?? '')) cambios.nit = editando.nit.trim() || undefined
    if (editando.tiene_convenio !== item.tiene_convenio) cambios.tiene_convenio = editando.tiene_convenio
    if (Object.keys(cambios).length > 0) {
      actualizarMutation.mutate({ id: editando.id, data: cambios })
    } else {
      setEditando(null)
    }
  }

  return (
    <div className="space-y-4">
      <form
        onSubmit={(e) => { e.preventDefault(); if (nombreNuevo.trim()) crearMutation.mutate() }}
        className="flex gap-2"
      >
        <input value={nombreNuevo} onChange={(e) => setNombreNuevo(aMayusculas(e.target.value))} placeholder="Nueva aseguradora..." className="input max-w-xs" />
        <input value={nitNuevo} onChange={(e) => setNitNuevo(e.target.value)} placeholder="NIT (opcional)" className="input w-40" />
        <button type="submit" disabled={!nombreNuevo.trim() || crearMutation.isPending} className="btn-primary px-4 flex items-center gap-2">
          {crearMutation.isPending ? <Loader2 size={16} className="animate-spin" /> : <Plus size={16} />} Agregar
        </button>
      </form>
      {(crearMutation.isError || actualizarMutation.isError) && (
        <p className="text-xs" style={{ color: '#EF4444' }}>
          {apiErrorMessage(crearMutation.error ?? actualizarMutation.error, 'No se pudo guardar')}
        </p>
      )}

      <div className="card">
        <div className="overflow-x-auto">
          <table className="table-dark w-full">
            <thead>
              <tr>
                <th className="text-left px-5 py-3.5">Nombre</th>
                <th className="text-left px-5 py-3.5">NIT</th>
                <th className="text-center px-5 py-3.5">Convenio</th>
                <th className="text-right px-5 py-3.5">Estado</th>
                <th className="text-right px-5 py-3.5">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr><td colSpan={5} className="text-center py-8" style={{ color: '#5B6167' }}><Loader2 className="animate-spin inline mr-2" size={16} />Cargando...</td></tr>
              )}
              {!isLoading && items.length === 0 && (
                <tr><td colSpan={5} className="text-center py-8" style={{ color: '#5B6167' }}>Sin registros — agrega la primera arriba</td></tr>
              )}
              {items.map(item => {
                const enEdicion = editando?.id === item.id
                const expandida = expandido === item.id
                return (
                  <Fragment key={item.id}>
                    <tr className="hover:bg-white/5 transition-colors">
                      <td className="px-5 py-3">
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => setExpandido(expandida ? null : item.id)}
                            title={expandida ? 'Ocultar peritos' : 'Ver peritos'}
                            className="p-1 rounded btn-ghost shrink-0"
                          >
                            <ChevronRight size={14} className="transition-transform" style={{ transform: expandida ? 'rotate(90deg)' : undefined }} />
                          </button>
                          {enEdicion ? (
                            <input
                              autoFocus value={editando!.nombre}
                              onChange={(e) => setEditando({ ...editando!, nombre: aMayusculas(e.target.value) })}
                              onKeyDown={(e) => { if (e.key === 'Enter') guardarEdicion(); if (e.key === 'Escape') setEditando(null) }}
                              className="input max-w-xs"
                            />
                          ) : (
                            <span className={item.activo ? 'text-white' : 'line-through'} style={item.activo ? undefined : { color: '#6B7280' }}>
                              {item.nombre}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-5 py-3">
                        {enEdicion ? (
                          <input
                            value={editando!.nit}
                            onChange={(e) => setEditando({ ...editando!, nit: e.target.value })}
                            onKeyDown={(e) => { if (e.key === 'Enter') guardarEdicion(); if (e.key === 'Escape') setEditando(null) }}
                            className="input max-w-[160px]"
                          />
                        ) : (
                          <span style={{ color: '#5B6167' }}>{item.nit || '—'}</span>
                        )}
                      </td>
                      <td className="px-5 py-3 text-center">
                        {enEdicion ? (
                          <input
                            type="checkbox" checked={editando!.tiene_convenio}
                            onChange={(e) => setEditando({ ...editando!, tiene_convenio: e.target.checked })}
                          />
                        ) : (
                          <span className={`badge ${item.tiene_convenio ? 'badge-success' : 'badge-neutral'}`}>{item.tiene_convenio ? 'Sí' : 'No'}</span>
                        )}
                      </td>
                      <td className="px-5 py-3 text-right">
                        <span className={`badge ${item.activo ? 'badge-success' : 'badge-neutral'}`}>{item.activo ? 'Activo' : 'Inactivo'}</span>
                      </td>
                      <td className="px-5 py-3">
                        <div className="flex items-center justify-end gap-1">
                          {enEdicion ? (
                            <>
                              <button onClick={guardarEdicion} disabled={actualizarMutation.isPending} title="Guardar" className="p-2 rounded-lg transition-colors btn-ghost hover:text-emerald-400"><Check size={16} /></button>
                              <button onClick={() => setEditando(null)} title="Cancelar" className="p-2 rounded-lg transition-colors btn-ghost"><X size={16} /></button>
                            </>
                          ) : (
                            <>
                              <button
                                onClick={() => setEditando({ id: item.id, nombre: item.nombre, nit: item.nit ?? '', tiene_convenio: item.tiene_convenio })}
                                title="Editar" className="p-2 rounded-lg transition-colors btn-ghost"
                              >
                                <Pencil size={16} />
                              </button>
                              {item.activo ? (
                                <button
                                  onClick={() => actualizarMutation.mutate({ id: item.id, data: { activo: false } })}
                                  disabled={actualizarMutation.isPending} title="Eliminar" className="p-2 rounded-lg transition-colors btn-ghost hover:text-red-400"
                                >
                                  <Trash2 size={16} />
                                </button>
                              ) : (
                                <button
                                  onClick={() => actualizarMutation.mutate({ id: item.id, data: { activo: true } })}
                                  disabled={actualizarMutation.isPending} title="Reactivar" className="p-2 rounded-lg transition-colors btn-ghost hover:text-emerald-400"
                                >
                                  <RotateCcw size={16} />
                                </button>
                              )}
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                    {expandida && (
                      <tr>
                        <td colSpan={5} className="p-0">
                          <PeritosDeAseguradora aseguradoraId={item.id} />
                        </td>
                      </tr>
                    )}
                  </Fragment>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

// WHY: agrupar visualmente por dominio (pedido explícito del usuario) — el
// mismo array sigue siendo la única fuente de verdad para el fallback
// genérico de CatalogoTab, solo se le agrega a qué grupo pertenece cada tab.
const GRUPOS_TABS = ['Inventario', 'Vehículo', 'Otros'] as const

const TABS = [
  { id: 'lineas', label: 'Línea', icon: Layers, grupo: 'Inventario' },
  { id: 'tipos', label: 'Tipo', icon: Tags, grupo: 'Inventario' },
  { id: 'marcas', label: 'Marca', icon: Boxes, grupo: 'Inventario' },
  { id: 'categorias', label: 'Categoría', icon: FolderTree, grupo: 'Inventario' },
  { id: 'unidadesMedida', label: 'Unidad de Medida', icon: Ruler, grupo: 'Inventario' },
  { id: 'clasesVehiculo', label: 'Clase de Vehículo', icon: Car, grupo: 'Vehículo' },
  { id: 'tiposCarroceria', label: 'Tipo de Carrocería', icon: Layers3, grupo: 'Vehículo' },
  { id: 'combustibles', label: 'Combustible', icon: Fuel, grupo: 'Vehículo' },
  { id: 'transmisiones', label: 'Transmisión', icon: Cog, grupo: 'Vehículo' },
  { id: 'marcasVehiculo', label: 'Marcas (logo)', icon: BadgeCheck, grupo: 'Vehículo' },
  { id: 'seniority', label: 'Seniority', icon: Award, grupo: 'Otros' },
  { id: 'aseguradoras', label: 'Aseguradoras', icon: Shield, grupo: 'Otros' },
  { id: 'importadores', label: 'Importadores', icon: Car, grupo: 'Vehículo' },
  { id: 'paises', label: 'Países', icon: MapPin, grupo: 'Otros' },
  { id: 'departamentos', label: 'Departamentos', icon: MapPin, grupo: 'Otros' },
  { id: 'usuarios', label: 'Usuarios', icon: Users, grupo: 'Otros' },
  { id: 'concesionarios', label: 'Concesionarios', icon: Building2, grupo: 'Otros' },
  { id: 'compania', label: 'Compañía', icon: Building2, grupo: 'Otros' },
] as const

// WHY: mapa único (Producto + Vehículo) para el fallback genérico de
// CatalogoTab — evita un if/else por cada catálogo nuevo.
const CATALOGO_APIS: Record<string, typeof catalogosInventarioApi['marcas']> = {
  lineas: catalogosInventarioApi.lineas,
  tipos: catalogosInventarioApi.tipos,
  marcas: catalogosInventarioApi.marcas,
  categorias: catalogosInventarioApi.categorias,
  unidadesMedida: catalogosInventarioApi.unidadesMedida,
  clasesVehiculo: vehiculoCatalogosApi.clasesVehiculo,
  tiposCarroceria: vehiculoCatalogosApi.tiposCarroceria,
  combustibles: vehiculoCatalogosApi.combustibles,
  transmisiones: vehiculoCatalogosApi.transmisiones,
}

export default function Parametrizacion() {
  const [tab, setTab] = useState<(typeof TABS)[number]['id']>('lineas')

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2 text-sm mb-1" style={{ color: '#5B6167' }}>
          <Settings size={16} />
          <span>Administración</span>
        </div>
        <h1 className="page-title">Parametrización</h1>
        <p className="page-subtitle mt-0.5">Maestros de inventario y usuarios del sistema</p>
      </div>

      <div className="space-y-3">
        {GRUPOS_TABS.map(grupo => (
          <div key={grupo}>
            <p className="text-xs font-semibold uppercase tracking-wider mb-1.5" style={{ color: '#6B7280' }}>
              {grupo}
            </p>
            <div className="flex gap-2 flex-wrap">
              {TABS.filter(t => t.grupo === grupo).map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  onClick={() => setTab(id)}
                  className={`flex items-center gap-2 px-4 py-2 rounded-lg border text-sm font-medium transition-colors ${
                    tab === id ? 'bg-corp-accent text-white border-corp-accent' : 'border-white/20 hover:border-white/40'
                  }`}
                  style={tab !== id ? { color: '#5B6167' } : undefined}
                >
                  <Icon size={16} /> {label}
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>

      {tab === 'usuarios' ? (
        <UsuariosTab />
      ) : tab === 'concesionarios' ? (
        <ConcesionariosTab />
      ) : tab === 'compania' ? (
        <CompaniaTab />
      ) : tab === 'seniority' ? (
        <SeniorityTab />
      ) : tab === 'aseguradoras' ? (
        <AseguradorasTab />
      ) : tab === 'importadores' ? (
        <ImportadoresTab />
      ) : tab === 'paises' ? (
        <PaisesTab />
      ) : tab === 'departamentos' ? (
        <DepartamentosTab />
      ) : tab === 'marcasVehiculo' ? (
        <MarcasVehiculoTab />
      ) : (
        <CatalogoTab api={CATALOGO_APIS[tab]} queryKey={tab} titulo={TABS.find(t => t.id === tab)!.label} />
      )}
    </div>
  )
}
