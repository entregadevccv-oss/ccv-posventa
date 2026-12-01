"""
src/api/router.py

WHY: Router principal que agrupa todos los sub-routers de la API.
      Un solo punto de montaje — para agregar un nuevo módulo,
      solo se registra su router aquí.

Responsabilidad única: ensamblar y exponer todos los routers.
NO hace: definir endpoints, lógica de negocio.
"""

from __future__ import annotations

from fastapi import APIRouter

from src.api.ai import router as ai_router
from src.api.auth import router as auth_router
from src.api.bodegas import router as bodegas_router
from src.api.catalogos import router as catalogos_router
from src.api.citas import router as citas_router
from src.api.clientes import router as clientes_router
from src.api.concesionarios import router as concesionarios_router
from src.api.configuracion_documentos import router as configuracion_documentos_router
from src.api.constancia import router as constancia_router
from src.api.control_calidad import router as control_calidad_router
from src.api.control_diagnostico import router as control_diagnostico_router
from src.api.cotizacion import router as cotizacion_router
from src.api.diagnostico import router as diagnostico_router
from src.api.diagnostico import tempario_router
from src.api.documentos import router as documentos_router
from src.api.empleados import router as empleados_router
from src.api.inventario_catalogos import categorias_router
from src.api.inventario_catalogos import lineas_router as lineas_producto_router
from src.api.inventario_catalogos import marcas_router as marcas_producto_router
from src.api.inventario_catalogos import tipos_router
from src.api.inventario_catalogos import unidades_medida_router
from src.api.kardex import router as kardex_router
from src.api.movimientos_inventario import router as movimientos_inventario_router
from src.api.notas_entrada import router as notas_entrada_router
from src.api.notas_salida import router as notas_salida_router
from src.api.notifications import router as notifications_router
from src.api.ordenes_trabajo import router as ordenes_router
from src.api.paquetes import aplicar_router as paquetes_aplicar_router
from src.api.paquetes import catalogo_router as catalogo_items_router
from src.api.paquetes import config_router as configuracion_precios_router
from src.api.paquetes import modelos_router as vehiculo_modelos_router
from src.api.paquetes import router as paquetes_router
from src.api.planificacion import router as planificacion_router
from src.api.portal_cliente import router as portal_cliente_router
from src.api.productos import router as productos_router
from src.api.proveedores import router as proveedores_router
from src.api.prueba_ruta_final import router as prueba_ruta_final_router
from src.api.recepcion import router as recepcion_router
from src.api.seniority import router as seniority_router
from src.api.service import router as service_router
from src.api.servicios import router as servicios_router
from src.api.usuarios import router as usuarios_router
from src.api.vehiculo_catalogos import (
    clases_vehiculo_router,
    combustibles_router,
    tipos_carroceria_router,
)
from src.api.vehiculo_fotos import router as vehiculo_fotos_router
from src.api.vehiculo_ocr import router as vehiculo_ocr_router
from src.api.vehiculos import router as vehiculos_router
from src.api.webhooks import router as webhooks_router
from src.core.config import get_settings

settings = get_settings()

router = APIRouter(prefix=settings.API_V1_PREFIX)


@router.get("/health", tags=["system"])
async def health_check():
    """
    NOTE: Health check sin DB para que balances de carga y orquestadores
          puedan verificar que el servicio está vivo sin dependencias.
    """
    return {"status": "ok", "environment": settings.ENV}


# ── Routers de la aplicación ──────────────────────────────────────────────

# Autenticación (sesión propia)
router.include_router(auth_router, prefix="/auth", tags=["auth"])

# Administración de usuarios (Parametrización, admin-only)
router.include_router(usuarios_router, prefix="/usuarios", tags=["usuarios"])

# Gestión de clientes
router.include_router(clientes_router, prefix="/clientes", tags=["clientes"])

# Ecosistema CCV — puente de Cliente para otros módulos (ej. Ventas),
# auth por X-API-Key (get_service_caller), separado de get_current_user
router.include_router(service_router, prefix="/service", tags=["service"])

# Catálogos transversales (Fase 1 CTI — TipoPersona, TipoIdentificacion, Departamento, Ciudad)
router.include_router(catalogos_router, prefix="/catalogos", tags=["catalogos"])

# Gestión de vehículos
router.include_router(vehiculos_router, prefix="/vehiculos", tags=["vehiculos"])
router.include_router(vehiculo_fotos_router, prefix="/vehiculos", tags=["vehiculos_fotos"])
router.include_router(vehiculo_ocr_router, prefix="/vehiculos", tags=["vehiculos_ocr"])

# Gestión de productos e inventario
router.include_router(productos_router, prefix="/productos", tags=["productos"])

# Parametrización — maestros de inventario (Marca/Línea/Tipo/Categoría/Unidad de Medida)
router.include_router(marcas_producto_router, prefix="/catalogos-inventario/marcas", tags=["parametrizacion"])
router.include_router(lineas_producto_router, prefix="/catalogos-inventario/lineas", tags=["parametrizacion"])
router.include_router(tipos_router, prefix="/catalogos-inventario/tipos", tags=["parametrizacion"])
router.include_router(categorias_router, prefix="/catalogos-inventario/categorias", tags=["parametrizacion"])
router.include_router(unidades_medida_router, prefix="/catalogos-inventario/unidades-medida", tags=["parametrizacion"])

# Parametrización — catálogos de clasificación de vehículo (Clase/Carrocería/Combustible)
router.include_router(clases_vehiculo_router, prefix="/catalogos-vehiculo/clases", tags=["parametrizacion"])
router.include_router(tipos_carroceria_router, prefix="/catalogos-vehiculo/tipos-carroceria", tags=["parametrizacion"])
router.include_router(combustibles_router, prefix="/catalogos-vehiculo/combustibles", tags=["parametrizacion"])

# Parametrización — encabezado/pie de página/logo/datos de la empresa en los PDF
router.include_router(configuracion_documentos_router, prefix="/configuracion-documentos", tags=["parametrizacion"])

# Parametrización — niveles de seniority y % de comisión de empleados
router.include_router(seniority_router, prefix="/seniority", tags=["parametrizacion"])

# Agentes de IA para asistencia del taller
router.include_router(ai_router, prefix="/ai", tags=["ai"])

# Sistema de notificaciones (WhatsApp + n8n)
router.include_router(notifications_router, prefix="/notifications", tags=["notifications"])

# Webhooks para automatización con n8n
router.include_router(webhooks_router, prefix="/webhooks", tags=["webhooks"])

# Gestión de proveedores
router.include_router(proveedores_router, prefix="/proveedores", tags=["proveedores"])

# Multi-concesionario — Fase A: catálogo de concesionarios
router.include_router(concesionarios_router, prefix="/concesionarios", tags=["concesionarios"])

# Fase 10 CTI v2 — Bodegas y stock por bodega
router.include_router(bodegas_router, prefix="/bodegas", tags=["bodegas"])

# Fase 10.3 CTI v2 — Nota de Entrada por Compra (RN-ENT)
router.include_router(notas_entrada_router, prefix="/inventario/notas-entrada", tags=["inventario_compras"])

# Fase 10.5 CTI v2 — Nota de Salida: entrega de repuestos a la OS (RN-SAL)
router.include_router(notas_salida_router, prefix="/ordenes", tags=["inventario_compras"])

# Fase 10.4/10.6 CTI v2 — Otros Movimientos de Entrada/Salida (RN-MEN/RN-OMS)
router.include_router(movimientos_inventario_router, prefix="/inventario", tags=["inventario_compras"])

# Fase 10.7 CTI v2 — Reporte de Kardex (RN-KDX)
router.include_router(kardex_router, prefix="/inventario", tags=["inventario_compras"])

# Fase 11 CTI v2 — Prueba de Ruta Final (RN-PRF)
router.include_router(prueba_ruta_final_router, prefix="/ordenes", tags=["reparacion"])

# Catálogo de servicios del taller
router.include_router(servicios_router, prefix="/servicios", tags=["servicios"])

# Gestión de empleados y técnicos
router.include_router(empleados_router, prefix="/empleados", tags=["empleados"])

# Programacion de citas del taller
router.include_router(citas_router, prefix="/citas", tags=["citas"])

# Ordenes de trabajo (servicio y facturacion)
router.include_router(ordenes_router, prefix="/ordenes", tags=["ordenes_trabajo"])

# Módulo 1 — Recepción y Registro (síntomas e inventario de recepción por Llave ID)
router.include_router(recepcion_router, prefix="/ordenes", tags=["recepcion_m1"])

# Módulo 2 — Diagnóstico Físico y Costeo de Taller (asignación, mano de obra por Llave ID)
router.include_router(diagnostico_router, prefix="/ordenes", tags=["diagnostico_m2"])
router.include_router(tempario_router, prefix="/tempario", tags=["diagnostico_m2"])

# Fase 5.4 CTI v2 — Control del Diagnóstico / SLA (RN-CDG)
router.include_router(control_diagnostico_router, prefix="/ordenes", tags=["diagnostico_m2"])

# Módulo Paquetes de Servicio (constructor de servicios parametrizables)
router.include_router(paquetes_router, prefix="/paquetes", tags=["paquetes_servicio"])
router.include_router(catalogo_items_router, prefix="/catalogo-items", tags=["paquetes_servicio"])
router.include_router(vehiculo_modelos_router, prefix="/vehiculo-modelos", tags=["paquetes_servicio"])
router.include_router(configuracion_precios_router, prefix="/configuracion-precios", tags=["paquetes_servicio"])
router.include_router(paquetes_aplicar_router, prefix="/ordenes", tags=["paquetes_servicio"])

# Módulo de Cotización — compartir (asesor, autenticado) + portal público del cliente (sin auth)
router.include_router(cotizacion_router, prefix="/ordenes", tags=["cotizacion"])
router.include_router(portal_cliente_router, prefix="/portal-cliente", tags=["portal_cliente"])

# Expedición de formatos CCV — firmas digitales + generación de PDF (piloto: síntomas, cotización)
router.include_router(documentos_router, prefix="/ordenes", tags=["documentos"])

# Documento 6 — Control de Calidad en Reparación
router.include_router(control_calidad_router, prefix="/ordenes", tags=["control_calidad"])

# Documento 4 — Constancia de Reparación
router.include_router(constancia_router, prefix="/ordenes", tags=["constancia"])

# Fase 9 CTI v2 — Planificación y Asignación de la Reparación (ejecutor por línea)
router.include_router(planificacion_router, prefix="/ordenes", tags=["planificacion"])
