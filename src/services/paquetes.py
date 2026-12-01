"""
src/services/paquetes.py

WHY: Lógica de negocio del módulo Paquetes de Servicio
     (docs/INSTRUCCION_MODULO_PAQUETES_SERVICIO.md). Orquesta catálogo,
     configuración global y paquetes, delegando el cálculo puro a
     services/motor_precios.py.

Responsabilidad única: CRUD y reglas de negocio de catálogo/paquetes.
NO hace: cálculo de precios (motor_precios.py), carga/normalización desde
Excel (scripts/importar_catalogo_repuestos_mo.py), endpoints HTTP.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.paquetes import (
    CatalogoItem,
    ConfiguracionPrecios,
    PaqueteAplicado,
    PaqueteAplicadoItem,
    PaqueteComponente,
    PaqueteServicio,
    VehiculoModelo,
)
from src.models.productos import Producto
from src.schemas.common import PaginationParams
from src.schemas.diagnostico import ManoObraCotizadaCreate
from src.schemas.ordenes_trabajo import OrdenProductoAdd
from src.schemas.paquetes import (
    AplicarPaqueteResponse,
    ConfiguracionPreciosUpdate,
    PaqueteComponenteAdd,
    PaqueteComponenteUpdate,
    PaqueteServicioCreate,
    PaqueteServicioUpdate,
    VehiculoModeloCreate,
)
from src.services.diagnostico import DiagnosticoService
from src.services.motor_precios import (
    ComponentePrecio,
    ItemPrecio,
    PaqueteCalculado,
    TarifasManoObra,
    calcular_linea,
    calcular_paquete,
)
from src.services.ordenes_trabajo import OrdenTrabajoService


class ConfiguracionPreciosService:
    """WHY: fila única (singleton) de parámetros globales — get_or_create evita duplicados."""

    @staticmethod
    async def get_or_create(db: AsyncSession) -> ConfiguracionPrecios:
        result = await db.execute(select(ConfiguracionPrecios).limit(1))
        config = result.scalar_one_or_none()
        if config is None:
            config = ConfiguracionPrecios()
            db.add(config)
            await db.flush()
            await db.refresh(config)
        return config

    @staticmethod
    async def update(db: AsyncSession, data: ConfiguracionPreciosUpdate) -> ConfiguracionPrecios:
        """WHY: recálculo en cascada (§5.9) — no se persiste nada más; los
        totales de cada paquete se recalculan en vivo la próxima vez que
        se consultan, porque el motor de precios siempre lee esta config."""
        config = await ConfiguracionPreciosService.get_or_create(db)
        for field, value in data.model_dump(exclude_none=True).items():
            setattr(config, field, value)
        await db.flush()
        await db.refresh(config)
        return config


class CatalogoItemService:
    """WHY: búsqueda/consulta del catálogo unificado repuestos + mano de obra."""

    @staticmethod
    async def get_by_id(db: AsyncSession, item_id: uuid.UUID) -> CatalogoItem | None:
        result = await db.execute(
            select(CatalogoItem).where(
                CatalogoItem.id == item_id, CatalogoItem.deleted_at.is_(None)
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def search(
        db: AsyncSession,
        q: str | None = None,
        tipo: str | None = None,
        solo_validos: bool = False,
        limit: int = 50,
    ) -> Sequence[CatalogoItem]:
        """WHY: solo_validos=True excluye precio_invalido — usado por el
        explorador de catálogo (§6) para no ofrecer ítems bloqueados."""
        conditions = [CatalogoItem.deleted_at.is_(None)]
        if q:
            termino = f"%{q.lower()}%"
            conditions.append(
                or_(
                    func.lower(CatalogoItem.descripcion).like(termino),
                    func.lower(CatalogoItem.codigo_proveedor).like(termino),
                )
            )
        if tipo:
            conditions.append(CatalogoItem.tipo == tipo)
        if solo_validos:
            conditions.append(CatalogoItem.precio_invalido.is_(False))

        query = (
            select(CatalogoItem)
            .where(*conditions)
            .order_by(CatalogoItem.descripcion)
            .limit(limit)
        )
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def vincular_producto(
        db: AsyncSession, item_id: uuid.UUID, producto_id: uuid.UUID | None
    ) -> CatalogoItem:
        """
        WHY: catalogo_items (Paquetes) y productos (inventario real, M3) son
        catalogos independientes — este es el unico puente entre ambos, para
        que "aplicar paquete a orden" pueda chequear/reservar stock real.
        Solo repuesto/consumible pueden vincularse (mano_de_obra no tiene
        stock que controlar).
        """
        item = await CatalogoItemService.get_by_id(db, item_id)
        if not item:
            raise ValueError(f"Ítem de catálogo '{item_id}' no encontrado")
        if item.tipo not in ("repuesto", "consumible"):
            raise ValueError("Solo ítems tipo repuesto o consumible pueden vincularse a un producto")

        if producto_id is not None:
            producto_result = await db.execute(
                select(Producto).where(Producto.id == producto_id, Producto.deleted_at.is_(None))
            )
            if producto_result.scalar_one_or_none() is None:
                raise ValueError(f"Producto '{producto_id}' no encontrado")

        item.producto_id = producto_id
        await db.flush()
        await db.refresh(item)
        return item


class VehiculoModeloService:
    """WHY: catálogo editable de modelo+motorización para aplicabilidad de paquetes (§10)."""

    @staticmethod
    async def create(db: AsyncSession, data: VehiculoModeloCreate) -> VehiculoModelo:
        modelo = VehiculoModelo(**data.model_dump())
        db.add(modelo)
        await db.flush()
        await db.refresh(modelo)
        return modelo

    @staticmethod
    async def get_by_id(db: AsyncSession, modelo_id: uuid.UUID) -> VehiculoModelo | None:
        result = await db.execute(
            select(VehiculoModelo).where(
                VehiculoModelo.id == modelo_id, VehiculoModelo.deleted_at.is_(None)
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def list_modelos(db: AsyncSession) -> Sequence[VehiculoModelo]:
        result = await db.execute(
            select(VehiculoModelo)
            .where(VehiculoModelo.deleted_at.is_(None))
            .order_by(VehiculoModelo.nombre)
        )
        return result.scalars().all()


class PaqueteServicioService:
    """WHY: orquesta la construcción parametrizable de paquetes (§5)."""

    @staticmethod
    async def _generar_codigo(db: AsyncSession) -> str:
        """WHY: SKU interno autogenerado PKG-0001, editable después por el usuario."""
        result = await db.execute(select(func.count(PaqueteServicio.id)))
        siguiente = result.scalar_one() + 1
        return f"PKG-{siguiente:04d}"

    @staticmethod
    async def _get_paquete_simple(db: AsyncSession, paquete_id: uuid.UUID) -> PaqueteServicio | None:
        """
        WHY: existencia/mutación sin selectinload. get_by_id (con eager load)
             "fija" la colección componentes en el mapa de identidad; si se
             usa para chequeos de existencia ANTES de insertar un componente,
             selectinload no la vuelve a poblar en llamadas posteriores sobre
             el mismo objeto (comportamiento de SQLAlchemy, no un bug de BD) —
             por eso los métodos de mutación usan este helper en vez de
             get_by_id para no "congelar" una colección vacía.
        """
        result = await db.execute(
            select(PaqueteServicio).where(
                PaqueteServicio.id == paquete_id, PaqueteServicio.deleted_at.is_(None)
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_id(db: AsyncSession, paquete_id: uuid.UUID) -> PaqueteServicio | None:
        result = await db.execute(
            select(PaqueteServicio)
            .options(
                selectinload(PaqueteServicio.componentes).selectinload(
                    PaqueteComponente.catalogo_item
                ),
                selectinload(PaqueteServicio.modelos_aplicables),
            )
            .where(PaqueteServicio.id == paquete_id, PaqueteServicio.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def list_paquetes(
        db: AsyncSession,
        pagination: PaginationParams,
        estado: str | None = None,
    ) -> tuple[Sequence[PaqueteServicio], int]:
        """WHY: vista liviana (sin componentes/modelos_aplicables) para listados."""
        conditions = [PaqueteServicio.deleted_at.is_(None)]
        if estado:
            conditions.append(PaqueteServicio.estado == estado)

        count_result = await db.execute(select(func.count(PaqueteServicio.id)).where(*conditions))
        total = count_result.scalar_one()

        offset = (pagination.page - 1) * pagination.per_page
        result = await db.execute(
            select(PaqueteServicio)
            .where(*conditions)
            .order_by(PaqueteServicio.created_at.desc())
            .offset(offset)
            .limit(pagination.per_page)
        )
        return result.scalars().all(), total

    @staticmethod
    async def create_paquete(db: AsyncSession, data: PaqueteServicioCreate) -> PaqueteServicio:
        codigo = await PaqueteServicioService._generar_codigo(db)
        paquete = PaqueteServicio(codigo=codigo, **data.model_dump())
        db.add(paquete)
        await db.flush()
        await db.refresh(paquete)
        return paquete

    @staticmethod
    async def update_paquete(
        db: AsyncSession, paquete_id: uuid.UUID, data: PaqueteServicioUpdate
    ) -> PaqueteServicio | None:
        paquete = await PaqueteServicioService.get_by_id(db, paquete_id)
        if not paquete:
            return None
        for field, value in data.model_dump(exclude_none=True).items():
            setattr(paquete, field, value)
        await db.flush()
        await db.refresh(paquete, attribute_names=["updated_at"])
        return paquete

    @staticmethod
    async def agregar_componente(
        db: AsyncSession, paquete_id: uuid.UUID, data: PaqueteComponenteAdd
    ) -> PaqueteComponente:
        """WHY: RN §7 — un ítem con precio_invalido no puede agregarse a un paquete."""
        paquete = await PaqueteServicioService._get_paquete_simple(db, paquete_id)
        if not paquete:
            raise ValueError(f"Paquete con id '{paquete_id}' no encontrado")

        item = await CatalogoItemService.get_by_id(db, data.catalogo_item_id)
        if not item:
            raise ValueError(f"Ítem de catálogo '{data.catalogo_item_id}' no encontrado")
        if item.precio_invalido:
            raise ValueError(
                f"'{item.descripcion}' tiene precio inválido en el catálogo — "
                f"corríjalo antes de agregarlo a un paquete"
            )

        componente = PaqueteComponente(paquete_id=paquete_id, **data.model_dump())
        db.add(componente)
        await db.flush()
        await db.refresh(componente)
        db.expire(paquete, ["componentes"])
        return componente

    @staticmethod
    async def actualizar_componente(
        db: AsyncSession, componente_id: uuid.UUID, data: PaqueteComponenteUpdate
    ) -> PaqueteComponente | None:
        result = await db.execute(
            select(PaqueteComponente).where(PaqueteComponente.id == componente_id)
        )
        componente = result.scalar_one_or_none()
        if not componente:
            return None
        for field, value in data.model_dump(exclude_none=True).items():
            setattr(componente, field, value)
        await db.flush()
        await db.refresh(componente)
        return componente

    @staticmethod
    async def quitar_componente(db: AsyncSession, componente_id: uuid.UUID) -> bool:
        result = await db.execute(
            select(PaqueteComponente).where(PaqueteComponente.id == componente_id)
        )
        componente = result.scalar_one_or_none()
        if not componente:
            return False
        paquete_id = componente.paquete_id
        await db.delete(componente)
        await db.flush()
        paquete = await PaqueteServicioService._get_paquete_simple(db, paquete_id)
        if paquete:
            db.expire(paquete, ["componentes"])
        return True

    @staticmethod
    async def set_modelos_aplicables(
        db: AsyncSession, paquete_id: uuid.UUID, modelo_ids: list[uuid.UUID]
    ) -> PaqueteServicio | None:
        paquete = await PaqueteServicioService.get_by_id(db, paquete_id)
        if not paquete:
            return None
        modelos = []
        for modelo_id in modelo_ids:
            modelo = await VehiculoModeloService.get_by_id(db, modelo_id)
            if not modelo:
                raise ValueError(f"Modelo de vehículo '{modelo_id}' no encontrado")
            modelos.append(modelo)
        # WHY: NO usar db.refresh(paquete) SIN attribute_names aqui — expiraria
        # (sin recargar de forma async-segura) las relaciones ya cargadas via
        # selectinload en get_by_id (componentes), causando MissingGreenlet en
        # accesos posteriores. La asignacion directa de la lista ya deja
        # modelos_aplicables correcto en memoria; solo se refresca updated_at
        # (columna con onupdate del lado del servidor, queda expirada tras el
        # flush y revienta la serializacion Pydantic si no se recarga).
        paquete.modelos_aplicables = modelos
        await db.flush()
        await db.refresh(paquete, attribute_names=["updated_at"])
        return paquete

    @staticmethod
    async def ajustar_a_modelo(
        db: AsyncSession, paquete_id: uuid.UUID, vehiculo_modelo_id: uuid.UUID
    ) -> PaqueteServicio | None:
        """
        WHY: Escenario BDD §8 'Cambiar litros de aceite por modelo' — al fijar
             la aplicabilidad a un modelo con litros_aceite_default, ajusta la
             cantidad de los componentes tipo 'consumible' del paquete a ese
             default. Asume un consumible (aceite) por paquete, consistente
             con el ejemplo real (un solo bloque ACEITE por vehículo).
        """
        paquete = await PaqueteServicioService.set_modelos_aplicables(
            db, paquete_id, [vehiculo_modelo_id]
        )
        if not paquete:
            return None
        modelo = await VehiculoModeloService.get_by_id(db, vehiculo_modelo_id)
        if modelo and modelo.litros_aceite_default is not None:
            for componente in paquete.componentes:
                if componente.catalogo_item.tipo == "consumible":
                    componente.cantidad = modelo.litros_aceite_default
            await db.flush()
        return paquete

    @staticmethod
    async def clonar_paquete(
        db: AsyncSession, paquete_id: uuid.UUID, nuevo_nombre: str | None = None
    ) -> PaqueteServicio | None:
        """WHY: §5.1/§6 — clonar crea una copia versionada, no un edit in-place."""
        original = await PaqueteServicioService.get_by_id(db, paquete_id)
        if not original:
            return None

        codigo = await PaqueteServicioService._generar_codigo(db)
        clon = PaqueteServicio(
            nombre=nuevo_nombre or original.nombre,
            codigo=codigo,
            descripcion=original.descripcion,
            version=original.version + 1,
            estado="borrador",
            margen_pct=original.margen_pct,
            descuento_pct=original.descuento_pct,
            modelos_aplicables=list(original.modelos_aplicables),
        )
        db.add(clon)
        await db.flush()

        for comp in original.componentes:
            db.add(PaqueteComponente(
                paquete_id=clon.id,
                catalogo_item_id=comp.catalogo_item_id,
                cantidad=comp.cantidad,
                precio_override=comp.precio_override,
                afecta_iva_override=comp.afecta_iva_override,
                obligatorio=comp.obligatorio,
            ))
        await db.flush()
        await db.refresh(clon)
        return await PaqueteServicioService.get_by_id(db, clon.id)

    @staticmethod
    async def activar_paquete(db: AsyncSession, paquete_id: uuid.UUID) -> PaqueteServicio | None:
        """WHY: RN §7 — no puede activarse con líneas de precio inválido o cantidad <= 0."""
        paquete = await PaqueteServicioService.get_by_id(db, paquete_id)
        if not paquete:
            return None
        if not paquete.componentes:
            raise ValueError("No se puede activar un paquete sin componentes")
        for comp in paquete.componentes:
            if comp.catalogo_item.precio_invalido and comp.precio_override is None:
                raise ValueError(
                    f"'{comp.catalogo_item.descripcion}' tiene precio inválido — "
                    f"corríjalo o defina un precio_override antes de activar"
                )
            if comp.cantidad <= 0:
                raise ValueError(f"'{comp.catalogo_item.descripcion}' tiene cantidad <= 0")

        paquete.estado = "activo"
        await db.flush()
        await db.refresh(paquete, attribute_names=["updated_at"])
        return paquete

    @staticmethod
    async def archivar_paquete(db: AsyncSession, paquete_id: uuid.UUID) -> PaqueteServicio | None:
        paquete = await PaqueteServicioService.get_by_id(db, paquete_id)
        if not paquete:
            return None
        paquete.estado = "archivado"
        await db.flush()
        await db.refresh(paquete, attribute_names=["updated_at"])
        return paquete

    @staticmethod
    async def delete_paquete(db: AsyncSession, paquete_id: uuid.UUID) -> bool:
        """WHY: soft delete — no elimina físicamente para mantener historial. Solo Admin (api/paquetes.py)."""
        paquete = await PaqueteServicioService._get_paquete_simple(db, paquete_id)
        if not paquete:
            return False
        from datetime import datetime, timezone
        paquete.deleted_at = datetime.now(timezone.utc)
        await db.flush()
        return True

    @staticmethod
    async def calcular_totales(
        db: AsyncSession, paquete_id: uuid.UUID, incluir_opcionales: bool = True
    ) -> PaqueteCalculado | None:
        """WHY: panel de totales en vivo (§6) — siempre lee la config global actual."""
        paquete = await PaqueteServicioService.get_by_id(db, paquete_id)
        if not paquete:
            return None

        config = await ConfiguracionPreciosService.get_or_create(db)
        tarifas_mo = TarifasManoObra(
            mecanica=config.tarifa_hora_mecanica,
            latoneria_y_pintura=config.tarifa_hora_latoneria_y_pintura,
            electrica=config.tarifa_hora_electrica,
        )
        items_y_componentes: list[tuple[ItemPrecio, ComponentePrecio]] = [
            (
                ItemPrecio(
                    tipo=comp.catalogo_item.tipo,
                    horas=comp.catalogo_item.horas,
                    precio_unitario=comp.catalogo_item.precio_unitario,
                    afecta_iva=comp.catalogo_item.afecta_iva,
                    categoria_mo=comp.catalogo_item.categoria_mo,
                ),
                ComponentePrecio(
                    cantidad=comp.cantidad,
                    precio_override=comp.precio_override,
                    afecta_iva_override=comp.afecta_iva_override,
                    obligatorio=comp.obligatorio,
                ),
            )
            for comp in paquete.componentes
        ]
        return calcular_paquete(
            items_y_componentes,
            tarifas_mo,
            config.iva_pct,
            paquete.descuento_pct,
            incluir_opcionales=incluir_opcionales,
        )

    @staticmethod
    async def aplicar_a_orden(
        db: AsyncSession, paquete_id: uuid.UUID, orden_id: uuid.UUID
    ) -> AplicarPaqueteResponse:
        """
        WHY: traduce un paquete (CatalogoItem) a líneas reales de la orden —
        mano de obra siempre se agrega como ManoObraCotizada (libre, no
        depende de inventario); repuesto/consumible se agrega como
        OrdenProducto (M3) SOLO si su CatalogoItem está vinculado a un
        Producto real (ver CatalogoItemService.vincular_producto) y hay
        stock suficiente — si no, se junta como alerta y esa línea
        simplemente no se agrega (no es todo o nada: lo que sí se puede
        agregar, se agrega).

        NOTA: el precio cobrado en la orden para un repuesto es el del
        Producto real (precio_venta, M3), no el precio_unitario que tiene
        el CatalogoItem del paquete — son catálogos independientes y M3 ya
        es la fuente de verdad de precios de venta de inventario.
        """
        paquete = await PaqueteServicioService.get_by_id(db, paquete_id)
        if not paquete:
            raise ValueError(f"Paquete '{paquete_id}' no encontrado")

        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")

        config = await ConfiguracionPreciosService.get_or_create(db)
        tarifas_mo = TarifasManoObra(
            mecanica=config.tarifa_hora_mecanica,
            latoneria_y_pintura=config.tarifa_hora_latoneria_y_pintura,
            electrica=config.tarifa_hora_electrica,
        )

        mano_obra_agregada = 0
        productos_agregados = 0
        alertas: list[str] = []

        # WHY: snapshot de la aplicación — el checklist de ejecución
        # (Documento 7, Paquete de Reparación) necesita sobrevivir aunque
        # el paquete/catálogo cambie después. Se crea siempre, incluso si
        # algunas líneas terminan en alerta (el checklist en el taller
        # debe mostrar TODOS los componentes, no solo los que se pudieron
        # traducir a líneas de la orden).
        paquete_aplicado = PaqueteAplicado(
            orden_id=orden_id,
            paquete_id=paquete.id,
            paquete_nombre=paquete.nombre,
            paquete_codigo=paquete.codigo,
        )
        db.add(paquete_aplicado)

        for comp in paquete.componentes:
            item = comp.catalogo_item
            db.add(
                PaqueteAplicadoItem(
                    paquete_aplicado=paquete_aplicado,
                    catalogo_item_id=item.id,
                    codigo=item.codigo_proveedor,
                    descripcion=item.descripcion,
                    tipo_formato="operacion" if item.tipo == "mano_de_obra" else "referencia",
                )
            )
            if item.tipo == "mano_de_obra":
                linea = calcular_linea(
                    ItemPrecio(
                        tipo=item.tipo, horas=item.horas, precio_unitario=item.precio_unitario,
                        afecta_iva=item.afecta_iva, categoria_mo=item.categoria_mo,
                    ),
                    ComponentePrecio(
                        cantidad=comp.cantidad, precio_override=comp.precio_override,
                        afecta_iva_override=comp.afecta_iva_override, obligatorio=comp.obligatorio,
                    ),
                    tarifas_mo, config.iva_pct,
                )
                await DiagnosticoService.agregar_mano_obra(
                    db, orden_id,
                    ManoObraCotizadaCreate(
                        descripcion=f"{item.descripcion} ({paquete.nombre})",
                        valor_final_aplicado=linea.base_linea,
                        tiempo_horas=item.horas * comp.cantidad if item.horas is not None else None,
                        cotizado_por=f"Paquete {paquete.codigo}",
                    ),
                )
                mano_obra_agregada += 1
            else:
                if item.producto_id is None:
                    alertas.append(
                        f"'{item.descripcion}' no está vinculado a un producto de inventario — "
                        f"agrégalo manualmente o vincúlalo en el catálogo del paquete."
                    )
                    continue
                try:
                    await OrdenTrabajoService.agregar_producto(
                        db, orden_id,
                        OrdenProductoAdd(producto_id=item.producto_id, cantidad=comp.cantidad),
                    )
                    productos_agregados += 1
                except ValueError as e:
                    alertas.append(f"'{item.descripcion}': {e}")

        await db.flush()

        return AplicarPaqueteResponse(
            paquete_aplicado_id=paquete_aplicado.id,
            mano_obra_agregada=mano_obra_agregada,
            productos_agregados=productos_agregados,
            alertas=alertas,
        )


class PaqueteAplicadoService:
    """
    WHY: separado de PaqueteServicioService — este servicio lee/actualiza el
    checklist de ejecución ya creado por aplicar_a_orden (Documento 7,
    Paquete de Reparación), no construye ni traduce paquetes.
    """

    @staticmethod
    async def get_by_id(db: AsyncSession, paquete_aplicado_id: uuid.UUID) -> PaqueteAplicado | None:
        result = await db.execute(
            select(PaqueteAplicado)
            .options(selectinload(PaqueteAplicado.items))
            .where(PaqueteAplicado.id == paquete_aplicado_id)
        )
        return result.unique().scalar_one_or_none()

    @staticmethod
    async def list_por_orden(db: AsyncSession, orden_id: uuid.UUID) -> Sequence[PaqueteAplicado]:
        result = await db.execute(
            select(PaqueteAplicado)
            .options(selectinload(PaqueteAplicado.items))
            .where(PaqueteAplicado.orden_id == orden_id)
            .order_by(PaqueteAplicado.created_at)
        )
        return result.unique().scalars().all()

    @staticmethod
    async def marcar_item(
        db: AsyncSession, paquete_aplicado_id: uuid.UUID, item_id: uuid.UUID, completado: bool
    ) -> PaqueteAplicadoItem:
        result = await db.execute(
            select(PaqueteAplicadoItem).where(
                PaqueteAplicadoItem.id == item_id,
                PaqueteAplicadoItem.paquete_aplicado_id == paquete_aplicado_id,
            )
        )
        item = result.scalar_one_or_none()
        if not item:
            raise ValueError(f"Ítem '{item_id}' no encontrado en el paquete aplicado '{paquete_aplicado_id}'")
        item.completado = completado
        await db.flush()
        return item
