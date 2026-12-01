# Módulo 1: Recepción, Registro e Inicio de Transacción

## 1. Flujo Lógico
1. **1.1 Gestión de Cliente:** Se busca al cliente por documento (`GET`). Si no existe, se crea (`POST`), definiendo obligatoriamente si es Persona Natural o Jurídica.
2. **1.2 Gestión de Vehículo:** Se busca por placa (`GET`). Si no existe, se crea (`POST`) y se asocia relacionalmente al Cliente.
3. **1.3 Creación de Llave ID:** Se genera la "Orden de Servicio" (transacción maestra). Se documentan los síntomas y solicitudes reportadas.
4. **1.4 Inventario de Vehículo:** Se registra el estado físico del carro al ingresar (combustible, rayones, etc.) asociándolo a la misma Llave ID.

## 2. Esquema de Base de Datos
* **Cliente:** `cliente_id` (PK), `tipo_cliente`, `datos_basicos`.
* **Vehiculo:** `placa` (PK), `cliente_id` (FK).
* **Orden_Servicio (Llave ID):** `llave_id` (PK), `placa` (FK), `fecha_ingreso`, `estado_actual` (Valor inicial: 'Recepción').
* **Sintoma_Solicitud:** `sintoma_id` (PK), `llave_id` (FK), `descripcion_problema`.
* **Inventario_Recepcion:** `inventario_id` (PK), `llave_id` (FK), `estado_vehiculo`.

## 3. Endpoints (API REST)
* `GET /clientes/{documento}` | `POST /clientes`
* `GET /vehiculos/{placa}` | `POST /vehiculos`
* `POST /ordenes-servicio` (Crea la Llave ID)
* `POST /ordenes-servicio/{llave_id}/sintomas`
* `POST /ordenes-servicio/{llave_id}/inventario`