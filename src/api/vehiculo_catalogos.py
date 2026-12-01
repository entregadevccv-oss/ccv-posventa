"""
src/api/vehiculo_catalogos.py

WHY: Endpoints REST de los catálogos de clasificación de vehículo
     (Clase, Tipo de Carrocería, Combustible) administrados
     desde Parametrización — antes listas fijas validadas en
     schemas/vehiculos.py. Misma forma que los maestros de inventario de
     Producto, así que se reusa el mismo factory de router en vez de
     repetir el boilerplate FastAPI 3 veces más.

Responsabilidad única: endpoints HTTP de estos 3 catálogos.
NO hace: lógica de negocio (usa services/inventario_catalogos.py), CRUD de
Vehiculo (usa api/vehiculos.py).
"""

from __future__ import annotations

from src.api.inventario_catalogos import crear_router_catalogo
from src.models.catalogos import ClaseVehiculo, Combustible, TipoCarroceria

clases_vehiculo_router = crear_router_catalogo(ClaseVehiculo, "Clase de vehículo")
tipos_carroceria_router = crear_router_catalogo(TipoCarroceria, "Tipo de carrocería")
combustibles_router = crear_router_catalogo(Combustible, "Combustible")
