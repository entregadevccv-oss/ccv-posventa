"""
src/models/__init__.py

WHY: Paquete que expone todos los modelos SQLAlchemy del taller.
      Import central para que Alembic detecte modelos automáticamente.
"""

from src.core.database import Base

# Importar todos los modelos para que SQLAlchemy los registre
from src.models.usuarios import Usuario
from src.models.concesionarios import Concesionario
from src.models.clientes import Cliente
from src.models.proveedores import Proveedor
from src.models.productos import Producto
from src.models.inventario_catalogos import (
    MarcaProducto, LineaProducto, TipoProducto, CategoriaProducto, UnidadMedida,
)
from src.models.vehiculos import Propietario, Vehiculo, VehiculoFoto
from src.models.empleados import Empleado, Seniority
from src.models.servicios import Servicio
from src.models.citas import Cita
from src.models.ordenes_trabajo import OrdenTrabajo, OrdenServicio, OrdenProducto
from src.models.recepcion import (
    SintomaSolicitud, InventarioRecepcion, InventarioDano,
    InventarioZona, InventarioZonaFoto, InventarioFotoGeneral,
)
from src.models.diagnostico import CatalogoTempario, ManoObraCotizada, PruebaRuta
from src.models.catalogos import (
    TipoPersona, TipoIdentificacion, Pais, Departamento, Ciudad, Importador, Marca, Linea, Color, Aseguradora, Perito,
    ClaseVehiculo, TipoCarroceria, Combustible,
)
from src.models.terceros import Tercero, TipoRelacion, VehiculoTerceroRelacion
from src.models.paquetes import (
    CatalogoItem,
    VehiculoModelo,
    PaqueteServicio,
    PaqueteComponente,
    PaqueteModeloAplicable,
    ConfiguracionPrecios,
    PaqueteAplicado,
    PaqueteAplicadoItem,
)
from src.models.cotizacion import TokenAccesoCliente
from src.models.documentos import DocumentoFirma
from src.models.control_calidad import ControlCalidad, ControlCalidadItem
from src.models.constancia import ConstanciaReparacion
from src.models.configuracion_documentos import ConfiguracionDocumentos

__all__ = [
    "Base",
    "Usuario",
    "Concesionario",
    "TipoPersona",
    "TipoIdentificacion",
    "Pais",
    "Departamento",
    "Ciudad",
    "Importador",
    "Marca",
    "Linea",
    "Color",
    "Aseguradora",
    "Perito",
    "ClaseVehiculo",
    "TipoCarroceria",
    "Combustible",
    "Tercero",
    "TipoRelacion",
    "VehiculoTerceroRelacion",
    "Cliente",
    "Proveedor",
    "Producto",
    "MarcaProducto",
    "LineaProducto",
    "TipoProducto",
    "CategoriaProducto",
    "UnidadMedida",
    "Propietario",
    "Vehiculo",
    "VehiculoFoto",
    "Empleado",
    "Seniority",
    "Servicio",
    "Cita",
    "OrdenTrabajo",
    "OrdenServicio",
    "OrdenProducto",
    "SintomaSolicitud",
    "InventarioRecepcion",
    "InventarioDano",
    "InventarioZona",
    "InventarioZonaFoto",
    "InventarioFotoGeneral",
    "CatalogoTempario",
    "ManoObraCotizada",
    "PruebaRuta",
    "CatalogoItem",
    "VehiculoModelo",
    "PaqueteServicio",
    "PaqueteComponente",
    "PaqueteModeloAplicable",
    "ConfiguracionPrecios",
    "PaqueteAplicado",
    "PaqueteAplicadoItem",
    "TokenAccesoCliente",
    "DocumentoFirma",
    "ControlCalidad",
    "ControlCalidadItem",
    "ConstanciaReparacion",
    "ConfiguracionDocumentos",
]
