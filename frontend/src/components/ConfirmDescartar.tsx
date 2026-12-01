// WHY: Modal de confirmación reutilizable antes de descartar cambios sin
// guardar (CL025/CL026 en Clientes, VEH003 en Vehículos) — evita window.confirm()
// nativo para mantener consistencia con el tema oscuro de la app.
export function ConfirmDescartar({ onConfirm, onSeguir }: { onConfirm: () => void; onSeguir: () => void }) {
  return (
    <div className="modal-overlay" style={{ zIndex: 60 }}>
      <div className="modal-box w-full max-w-sm">
        <div className="modal-body space-y-4">
          <p className="text-sm text-white">¿Descartar los cambios sin guardar?</p>
          <div className="flex gap-2 justify-end">
            <button onClick={onSeguir} className="btn-ghost text-sm px-3 py-1.5">Seguir editando</button>
            <button onClick={onConfirm} className="btn-danger text-sm px-3 py-1.5">Descartar</button>
          </div>
        </div>
      </div>
    </div>
  )
}
