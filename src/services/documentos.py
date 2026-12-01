"""
src/services/documentos.py

WHY: Expedición de formatos CCV (docs/FORMATOS_CCV_Yas_16072026) — Síntomas y
     Solicitud de Reparación, Presupuesto y Autorización de Reparación
     (Cotización), e Inventario. Reutiliza los datos ya digitados en la
     orden (OrdenTrabajoService, RecepcionService, CotizacionService) —
     este módulo solo arma el PDF y las firmas.

Responsabilidad única: captura de firmas + render de PDF por tipo de
documento. NO hace: digitación de presupuesto/síntomas/inventario (ya
existe), envío de notificaciones, facturación (fuera de alcance — ver plan
de expedición de formatos, sección "Fuera de alcance").
"""

from __future__ import annotations

import io
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import UploadFile
from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload
from xhtml2pdf import pisa

from src.core.config import PROJECT_ROOT, get_settings
from src.models.control_calidad import GRUPOS_CONTROL_CALIDAD, ITEMS_CONTROL_CALIDAD
from src.models.documentos import ROLES_FIRMANTE, TIPOS_DOCUMENTO, DocumentoFirma
from src.models.ordenes_trabajo import OrdenProducto, OrdenServicio, OrdenTrabajo
from src.models.vehiculos import Vehiculo
from src.schemas.control_calidad import LABEL_GRUPO_CONTROL_CALIDAD, LABEL_ITEM_CONTROL_CALIDAD
from src.schemas.recepcion import CAMPOS_ACCESORIO, LABEL_ACCESORIO
from src.services.configuracion_documentos import ConfiguracionDocumentosService
from src.services.constancia import ConstanciaService
from src.services.control_calidad import ControlCalidadService
from src.services.cotizacion import CotizacionService
from src.services.diagnostico import DiagnosticoService
from src.services.email import EmailService
from src.services.notifications import WhatsAppService
from src.services.ordenes_trabajo import OrdenTrabajoService
from src.services.paquetes import PaqueteAplicadoService
from src.services.recepcion import RecepcionService

# WHY: título humano por tipo de documento — subject de email, caption de
# WhatsApp y nombre de archivo, un solo lugar para no desincronizar con el
# título que ya se ve en el PDF (base.html::titulo-formato).
_TITULOS_DOCUMENTO = {
    "sintomas_solicitud": "Síntomas y Solicitud de Reparación",
    "cotizacion": "Presupuesto y Autorización de Reparación",
    "inventario": "Inventario",
    "prueba_ruta": "Prueba de Ruta",
    "control_calidad": "Control de Calidad en Reparación",
    "constancia_reparacion": "Constancia de Reparación",
    "paquete_reparacion": "Paquete de Reparación",
}

settings = get_settings()

TEMPLATES_DIR = PROJECT_ROOT / "src" / "templates" / "documentos"

_jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html"]),
)


def _upload_root() -> Path:
    root = Path(settings.UPLOAD_DIR)
    return root if root.is_absolute() else PROJECT_ROOT / root


class DocumentoService:
    """WHY: separado de OrdenTrabajoService — maneja I/O de archivos (firmas) y
    render de PDF, no lógica de negocio de la orden en sí."""

    @staticmethod
    async def listar_firmas(
        db: AsyncSession,
        orden_id: uuid.UUID,
        tipo_documento: str,
        referencia_id: uuid.UUID | None = None,
    ) -> list[DocumentoFirma]:
        result = await db.execute(
            select(DocumentoFirma).where(
                DocumentoFirma.orden_id == orden_id,
                DocumentoFirma.tipo_documento == tipo_documento,
                DocumentoFirma.referencia_id == referencia_id,
            )
        )
        return list(result.scalars().all())

    @staticmethod
    async def agregar_firma(
        db: AsyncSession,
        orden_id: uuid.UUID,
        tipo_documento: str,
        rol_firmante: str,
        archivo: UploadFile,
        nombre_firmante: str | None = None,
        numero_identificacion: str | None = None,
        referencia_id: uuid.UUID | None = None,
    ) -> DocumentoFirma:
        """
        WHY: capturar de nuevo la firma de un rol sobrescribe la anterior —
        no se acumulan versiones (ver DocumentoFirma). referencia_id solo
        aplica a tipo_documento='paquete_reparacion' (un paquete puede
        aplicarse varias veces a la misma orden, cada aplicación necesita
        su propia firma) — NULL para los demás tipos, que solo tienen una
        instancia por orden.
        """
        if tipo_documento not in TIPOS_DOCUMENTO:
            raise ValueError(f"tipo_documento debe ser uno de: {', '.join(TIPOS_DOCUMENTO)}")
        if rol_firmante not in ROLES_FIRMANTE:
            raise ValueError(f"rol_firmante debe ser uno de: {', '.join(ROLES_FIRMANTE)}")

        extension = Path(archivo.filename or "").suffix.lower()
        if extension != ".png":
            raise ValueError("La firma debe ser un archivo PNG")

        contenido = await archivo.read()
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if len(contenido) > max_bytes:
            raise ValueError(f"La firma supera el tamaño máximo de {settings.MAX_UPLOAD_SIZE_MB}MB")

        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")

        carpeta_orden = _upload_root() / "documentos" / str(orden_id)
        carpeta_orden.mkdir(parents=True, exist_ok=True)
        nombre_archivo = f"{tipo_documento}_{rol_firmante}_{uuid.uuid4().hex}.png"
        ruta_completa = carpeta_orden / nombre_archivo
        ruta_completa.write_bytes(contenido)
        ruta_relativa = f"documentos/{orden_id}/{nombre_archivo}"

        result = await db.execute(
            select(DocumentoFirma).where(
                DocumentoFirma.orden_id == orden_id,
                DocumentoFirma.tipo_documento == tipo_documento,
                DocumentoFirma.rol_firmante == rol_firmante,
                DocumentoFirma.referencia_id == referencia_id,
            )
        )
        firma = result.scalar_one_or_none()

        ruta_anterior: Path | None = None
        if firma:
            ruta_anterior = _upload_root() / firma.ruta_archivo
            firma.ruta_archivo = ruta_relativa
            firma.nombre_firmante = nombre_firmante
            firma.numero_identificacion = numero_identificacion
        else:
            firma = DocumentoFirma(
                orden_id=orden_id,
                tipo_documento=tipo_documento,
                rol_firmante=rol_firmante,
                ruta_archivo=ruta_relativa,
                nombre_firmante=nombre_firmante,
                numero_identificacion=numero_identificacion,
                referencia_id=referencia_id,
            )
            db.add(firma)

        await db.flush()
        await db.refresh(firma)

        if ruta_anterior and ruta_anterior.exists() and ruta_anterior != ruta_completa:
            ruta_anterior.unlink()

        return firma

    @staticmethod
    def _ruta_firma(firmas_por_rol: dict[str, DocumentoFirma], rol: str) -> str | None:
        """WHY: xhtml2pdf acepta una ruta absoluta de archivo local como src de
        <img> — si el rol no ha firmado, el template deja la línea en blanco."""
        firma = firmas_por_rol.get(rol)
        if not firma:
            return None
        ruta_absoluta = _upload_root() / firma.ruta_archivo
        return str(ruta_absoluta) if ruta_absoluta.exists() else None

    @staticmethod
    async def _contexto_base(db: AsyncSession, vehiculo: Vehiculo | None = None) -> dict:
        """
        WHY: encabezado (empresa/logo) y pie de página (texto + logo chico +
        número de página + fecha) son compartidos por los 7 formatos — un
        solo lugar que arma este contexto evita repetir la carga de
        ConfiguracionDocumentos y la resolución del logo en cada
        generar_pdf_*. Reemplaza el antiguo `settings=settings` (que leía
        settings.EMPRESA_* hardcodeado en .env) — ahora viene de
        Parametrización, editable sin reiniciar el servidor.

        WHY (multimarcas): si el vehículo de la orden es de una marca marcada
        como "propia" (Marca.es_propia) y esa marca tiene logo subido, se
        agrega junto al logo de la empresa en el encabezado (no lo
        reemplaza — confirmado con el usuario). Vehículos de marcas de
        terceros (es_propia=False o sin logo) no cambian el PDF actual.
        """
        config = await ConfiguracionDocumentosService.get_or_create(db)
        logo_ruta = None
        if config.logo_ruta:
            ruta_absoluta = _upload_root() / config.logo_ruta
            if ruta_absoluta.exists():
                logo_ruta = str(ruta_absoluta)

        logo_marca_ruta = None
        marca = getattr(vehiculo, "marca", None)
        if marca and marca.es_propia and marca.logo_ruta:
            ruta_absoluta = _upload_root() / marca.logo_ruta
            if ruta_absoluta.exists():
                logo_marca_ruta = str(ruta_absoluta)

        return {
            "config": config,
            "logo_ruta": logo_ruta,
            "logo_marca_ruta": logo_marca_ruta,
            "fecha_generacion": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
        }

    @staticmethod
    async def generar_pdf_sintomas_solicitud(db: AsyncSession, orden_id: uuid.UUID) -> bytes:
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")

        sintomas = await RecepcionService.listar_sintomas(db, orden_id)
        firmas = await DocumentoService.listar_firmas(db, orden_id, "sintomas_solicitud")
        firmas_por_rol = {f.rol_firmante: f for f in firmas}

        template = _jinja_env.get_template("sintomas_solicitud.html")
        html = template.render(
            **await DocumentoService._contexto_base(db, orden.vehiculo),
            orden=orden,
            operaciones_solicitadas=[s for s in sintomas if s.tipo_registro == "operacion_solicitada"],
            sintomas_reportados=[s for s in sintomas if s.tipo_registro == "sintoma"],
            firma_asesor=DocumentoService._ruta_firma(firmas_por_rol, "asesor"),
            firma_jefe_taller=DocumentoService._ruta_firma(firmas_por_rol, "jefe_taller"),
        )
        return DocumentoService._render_pdf(html)

    @staticmethod
    async def generar_pdf_cotizacion(db: AsyncSession, orden_id: uuid.UUID) -> bytes:
        orden = await CotizacionService.get_orden_con_cotizacion(db, orden_id)
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")

        firmas = await DocumentoService.listar_firmas(db, orden_id, "cotizacion")
        firmas_por_rol = {f.rol_firmante: f for f in firmas}

        template = _jinja_env.get_template("cotizacion.html")
        html = template.render(
            **await DocumentoService._contexto_base(db, orden.vehiculo),
            orden=orden,
            firma_asesor=DocumentoService._ruta_firma(firmas_por_rol, "asesor"),
            firma_cliente=DocumentoService._ruta_firma(firmas_por_rol, "cliente"),
        )
        return DocumentoService._render_pdf(html)

    @staticmethod
    async def _orden_con_vehiculo_completo(db: AsyncSession, orden_id: uuid.UUID) -> OrdenTrabajo | None:
        """
        WHY: OrdenTrabajoService.get_by_id no trae vehiculo.color eager-cargado
        (no lo necesitaba hasta ahora) — el formato de Inventario sí lo
        muestra. Query dedicada para no tocar el get_by_id compartido.
        """
        query = (
            select(OrdenTrabajo)
            .options(
                joinedload(OrdenTrabajo.cliente),
                joinedload(OrdenTrabajo.vehiculo).joinedload(Vehiculo.marca),
                joinedload(OrdenTrabajo.vehiculo).joinedload(Vehiculo.linea),
                joinedload(OrdenTrabajo.vehiculo).joinedload(Vehiculo.color),
            )
            .where(OrdenTrabajo.id == orden_id, OrdenTrabajo.deleted_at.is_(None))
        )
        result = await db.execute(query)
        return result.unique().scalar_one_or_none()

    @staticmethod
    async def _orden_para_constancia(db: AsyncSession, orden_id: uuid.UUID) -> OrdenTrabajo | None:
        """
        WHY: la Constancia necesita vehiculo.color (como Inventario) Y las
        líneas con aprobado_cliente (mano_obra_cotizada/servicios/productos,
        como Cotización) al mismo tiempo — ninguna de las dos queries
        existentes (CotizacionService.get_orden_con_cotizacion,
        DocumentoService._orden_con_vehiculo_completo) trae ambas cosas.
        """
        query = (
            select(OrdenTrabajo)
            .options(
                joinedload(OrdenTrabajo.cliente),
                joinedload(OrdenTrabajo.vehiculo).joinedload(Vehiculo.marca),
                joinedload(OrdenTrabajo.vehiculo).joinedload(Vehiculo.linea),
                joinedload(OrdenTrabajo.vehiculo).joinedload(Vehiculo.color),
                selectinload(OrdenTrabajo.mano_obra_cotizada),
                selectinload(OrdenTrabajo.servicios).joinedload(OrdenServicio.servicio),
                selectinload(OrdenTrabajo.productos).joinedload(OrdenProducto.producto),
            )
            .where(OrdenTrabajo.id == orden_id, OrdenTrabajo.deleted_at.is_(None))
        )
        result = await db.execute(query)
        return result.unique().scalar_one_or_none()

    @staticmethod
    async def generar_pdf_inventario(db: AsyncSession, orden_id: uuid.UUID) -> bytes:
        orden = await DocumentoService._orden_con_vehiculo_completo(db, orden_id)
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")

        inventario = await RecepcionService.get_inventario(db, orden_id)
        if not inventario:
            raise ValueError("Esta orden todavía no tiene un inventario de recepción registrado")

        firmas = await DocumentoService.listar_firmas(db, orden_id, "inventario")
        firmas_por_rol = {f.rol_firmante: f for f in firmas}

        # WHY: agrupar el checklist de accesorios en filas de 4 para el PDF
        # (grilla legible) — un solo lugar donde se arma, no en el template.
        valores = [(LABEL_ACCESORIO[campo], getattr(inventario, campo)) for campo in CAMPOS_ACCESORIO]
        accesorios_filas = [valores[i:i + 4] for i in range(0, len(valores), 4)]

        template = _jinja_env.get_template("inventario.html")
        html = template.render(
            **await DocumentoService._contexto_base(db, orden.vehiculo),
            orden=orden,
            inventario=inventario,
            accesorios_filas=accesorios_filas,
            firma_asesor=DocumentoService._ruta_firma(firmas_por_rol, "asesor"),
            firma_cliente=DocumentoService._ruta_firma(firmas_por_rol, "cliente"),
        )
        return DocumentoService._render_pdf(html)

    @staticmethod
    async def generar_pdf_prueba_ruta(db: AsyncSession, orden_id: uuid.UUID) -> bytes:
        """
        WHY: el formato físico es de una sola prueba — si la orden tiene
        varias (repeticiones), se expide la más reciente. No lleva firmas
        en el formato original (a diferencia de los demás documentos).
        """
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")

        pruebas = await DiagnosticoService.listar_pruebas_ruta(db, orden_id)
        if not pruebas:
            raise ValueError("Esta orden todavía no tiene una prueba de ruta registrada")
        prueba = pruebas[-1]

        sintomas = await RecepcionService.listar_sintomas(db, orden_id)

        template = _jinja_env.get_template("prueba_ruta.html")
        html = template.render(
            **await DocumentoService._contexto_base(db, orden.vehiculo),
            orden=orden,
            prueba=prueba,
            sintomas=sintomas,
        )
        return DocumentoService._render_pdf(html)

    @staticmethod
    async def generar_pdf_control_calidad(db: AsyncSession, orden_id: uuid.UUID) -> bytes:
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")

        control = await ControlCalidadService.get_control_calidad(db, orden_id)
        if not control:
            raise ValueError("Esta orden todavía no tiene un control de calidad registrado")

        firmas = await DocumentoService.listar_firmas(db, orden_id, "control_calidad")
        firmas_por_rol = {f.rol_firmante: f for f in firmas}

        # WHY: arma cada grupo con TODOS los ítems canónicos en orden fijo
        # (ver ITEMS_CONTROL_CALIDAD) — si un ítem no se diligenció, se
        # muestra "—" en el PDF en vez de omitirlo (el checklist siempre
        # se ve completo, igual que el formato físico en blanco).
        resultados_por_item = {i.item: i.resultado for i in control.items}
        grupos = [
            {
                "titulo": LABEL_GRUPO_CONTROL_CALIDAD[grupo],
                "filas": [
                    (LABEL_ITEM_CONTROL_CALIDAD[item], resultados_por_item.get(item))
                    for item in ITEMS_CONTROL_CALIDAD[grupo]
                ],
            }
            for grupo in GRUPOS_CONTROL_CALIDAD
        ]

        template = _jinja_env.get_template("control_calidad.html")
        html = template.render(
            **await DocumentoService._contexto_base(db, orden.vehiculo),
            orden=orden,
            control=control,
            grupos=grupos,
            firma_jefe_taller=DocumentoService._ruta_firma(firmas_por_rol, "jefe_taller"),
            firma_asesor=DocumentoService._ruta_firma(firmas_por_rol, "asesor"),
        )
        return DocumentoService._render_pdf(html)

    @staticmethod
    async def generar_pdf_constancia_reparacion(db: AsyncSession, orden_id: uuid.UUID) -> bytes:
        """
        WHY: la mayoría de los datos (operaciones/repuestos autorizados o no)
        se derivan de aprobado_cliente ya digitado vía el módulo de
        Cotización — no se vuelven a capturar acá, solo se reutilizan.
        """
        orden = await DocumentoService._orden_para_constancia(db, orden_id)
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")

        constancia = await ConstanciaService.get_constancia(db, orden_id)
        if not constancia:
            raise ValueError("Esta orden todavía no tiene una constancia de reparación registrada")

        firmas = await DocumentoService.listar_firmas(db, orden_id, "constancia_reparacion")
        firmas_por_rol = {f.rol_firmante: f for f in firmas}

        operaciones_autorizadas = [
            m.descripcion or "Mano de obra" for m in orden.mano_obra_cotizada if m.aprobado_cliente is True
        ] + [
            s.servicio.nombre for s in orden.servicios if s.aprobado_cliente is True
        ]
        operaciones_no_autorizadas = [
            m.descripcion or "Mano de obra" for m in orden.mano_obra_cotizada if m.aprobado_cliente is False
        ] + [
            s.servicio.nombre for s in orden.servicios if s.aprobado_cliente is False
        ]
        repuestos_autorizados = [p.producto.descripcion for p in orden.productos if p.aprobado_cliente is True]
        repuestos_no_autorizados = [p.producto.descripcion for p in orden.productos if p.aprobado_cliente is False]

        template = _jinja_env.get_template("constancia_reparacion.html")
        html = template.render(
            **await DocumentoService._contexto_base(db, orden.vehiculo),
            orden=orden,
            constancia=constancia,
            operaciones_autorizadas=operaciones_autorizadas,
            operaciones_no_autorizadas=operaciones_no_autorizadas,
            repuestos_autorizados=repuestos_autorizados,
            repuestos_no_autorizados=repuestos_no_autorizados,
            firma_cliente=DocumentoService._ruta_firma(firmas_por_rol, "cliente"),
            firma_asesor=DocumentoService._ruta_firma(firmas_por_rol, "asesor"),
            firma_jefe_taller=DocumentoService._ruta_firma(firmas_por_rol, "jefe_taller"),
        )
        return DocumentoService._render_pdf(html)

    @staticmethod
    async def generar_pdf_paquete_reparacion(
        db: AsyncSession, orden_id: uuid.UUID, paquete_aplicado_id: uuid.UUID
    ) -> bytes:
        """
        WHY: a diferencia de los demás documentos (1 instancia por orden),
        un paquete puede aplicarse varias veces a la misma orden — este
        formato expide el checklist de UNA aplicación puntual, identificada
        por paquete_aplicado_id (ver PaqueteServicioService.aplicar_a_orden).
        El formato físico real solo lleva firma del asesor de servicio.
        """
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")

        aplicado = await PaqueteAplicadoService.get_by_id(db, paquete_aplicado_id)
        if not aplicado or aplicado.orden_id != orden_id:
            raise ValueError(
                f"El paquete aplicado '{paquete_aplicado_id}' no existe para esta orden"
            )

        firmas = await DocumentoService.listar_firmas(
            db, orden_id, "paquete_reparacion", referencia_id=paquete_aplicado_id
        )
        firmas_por_rol = {f.rol_firmante: f for f in firmas}

        template = _jinja_env.get_template("paquete_reparacion.html")
        html = template.render(
            **await DocumentoService._contexto_base(db, orden.vehiculo),
            orden=orden,
            aplicado=aplicado,
            firma_asesor=DocumentoService._ruta_firma(firmas_por_rol, "asesor"),
        )
        return DocumentoService._render_pdf(html)

    @staticmethod
    async def generar_pdf(
        db: AsyncSession,
        orden_id: uuid.UUID,
        tipo_documento: str,
        paquete_aplicado_id: uuid.UUID | None = None,
    ) -> bytes:
        """
        WHY: punto de entrada único por tipo_documento — lo comparten la
        descarga directa (api/documentos.py) y los endpoints de envío por
        email/WhatsApp, para no duplicar el despacho especial de
        'paquete_reparacion' (único tipo que necesita paquete_aplicado_id).
        """
        if tipo_documento == "paquete_reparacion":
            if paquete_aplicado_id is None:
                raise ValueError(
                    "paquete_aplicado_id es obligatorio para tipo_documento='paquete_reparacion'"
                )
            return await DocumentoService.generar_pdf_paquete_reparacion(
                db, orden_id, paquete_aplicado_id
            )
        return await _GENERADORES[tipo_documento](db, orden_id)

    @staticmethod
    async def enviar_por_email(
        db: AsyncSession,
        orden_id: uuid.UUID,
        tipo_documento: str,
        email: str,
        paquete_aplicado_id: uuid.UUID | None = None,
    ) -> None:
        pdf_bytes = await DocumentoService.generar_pdf(db, orden_id, tipo_documento, paquete_aplicado_id)
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")

        titulo = _TITULOS_DOCUMENTO[tipo_documento]
        await EmailService().send_pdf(
            to_email=email,
            subject=f"{titulo} — Orden {orden.numero_orden}",
            body=f"Adjunto encontrará el documento '{titulo}' de la orden {orden.numero_orden}.",
            pdf_bytes=pdf_bytes,
            filename=f"{tipo_documento}_{orden.numero_orden}.pdf",
        )

    @staticmethod
    async def enviar_por_whatsapp(
        db: AsyncSession,
        orden_id: uuid.UUID,
        tipo_documento: str,
        telefono: str,
        paquete_aplicado_id: uuid.UUID | None = None,
    ) -> None:
        pdf_bytes = await DocumentoService.generar_pdf(db, orden_id, tipo_documento, paquete_aplicado_id)
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")

        titulo = _TITULOS_DOCUMENTO[tipo_documento]
        resultado = await WhatsAppService().send_document(
            phone_number=telefono,
            pdf_bytes=pdf_bytes,
            filename=f"{tipo_documento}_{orden.numero_orden}.pdf",
            caption=f"{titulo} — Orden {orden.numero_orden}",
        )
        if not resultado.success:
            raise ValueError(resultado.error or "No se pudo enviar el documento por WhatsApp")

    @staticmethod
    def _render_pdf(html: str) -> bytes:
        buffer = io.BytesIO()
        resultado = pisa.CreatePDF(html, dest=buffer)
        if resultado.err:
            raise ValueError("No se pudo generar el PDF del documento")
        return buffer.getvalue()


# WHY: mapea todos los tipos salvo 'paquete_reparacion' (manejado aparte en
# generar_pdf() porque necesita paquete_aplicado_id) — vive a nivel de
# módulo porque referencia los staticmethods ya definidos en la clase.
_GENERADORES = {
    "sintomas_solicitud": DocumentoService.generar_pdf_sintomas_solicitud,
    "cotizacion": DocumentoService.generar_pdf_cotizacion,
    "inventario": DocumentoService.generar_pdf_inventario,
    "prueba_ruta": DocumentoService.generar_pdf_prueba_ruta,
    "control_calidad": DocumentoService.generar_pdf_control_calidad,
    "constancia_reparacion": DocumentoService.generar_pdf_constancia_reparacion,
}
