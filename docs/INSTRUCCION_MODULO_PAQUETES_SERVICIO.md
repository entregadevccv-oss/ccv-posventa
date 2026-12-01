# Instrucción para el agente — Módulo Constructor de Paquetes de Servicio

> **Rol del agente:** Actúa como ingeniero full-stack del sistema. Vas a diseñar e implementar un **módulo de paquetización de servicios** que permita al usuario construir servicios de taller combinando **mano de obra** y **repuestos** provenientes de la base de datos, de forma totalmente configurable y parametrizable.
>
> **Caso de referencia canónico:** el archivo `ACEITE_2025_Andres_JUNIO2026.xlsx` (cambio de aceite por modelo de vehículo) es el ejemplo de cómo debe quedar un servicio ya parametrizado. Tu módulo debe ser capaz de reproducir ese servicio a partir de la BD y de generar cualquier otro con la misma mecánica.
>
> **Fuente de datos maestra:** `BD_MANO_DE_OBRA_REPUESTOS_Draft_Yas_01072026.xlsx`, hojas `REPUESTOS` y `MANO DE OBRA`.

---

## 1. Objetivo

Construir un módulo donde un usuario de negocio (asesor de servicio / jefe de taller) pueda:

1. **Buscar** ítems en los catálogos de repuestos y mano de obra.
2. **Ensamblar** un paquete de servicio agregando líneas de mano de obra, repuestos y consumibles (aceite).
3. **Parametrizar** cantidades, litros de aceite, IVA por línea, márgenes/descuentos y aplicabilidad por modelo de vehículo.
4. **Ver el precio en vivo** (subtotal, IVA, total) mientras construye.
5. **Guardar, versionar y clonar** paquetes para reutilizarlos o replicarlos por modelo.

El resultado no es un archivo estático: es un catálogo de servicios **editable** por el usuario, no hardcodeado en código.

---

## 2. Hechos del dominio (extraídos de los archivos reales — respétalos)

Estos valores salen de la data cargada. No los inventes ni los cambies sin confirmar.

### 2.1 Mano de obra (hoja `MANO DE OBRA`)
- 11.350 operaciones. Columnas relevantes: `Descripción`, `Codigo Proveedor`, `nac_ucmp` (**horas**), `Afecta IVA`, `PRECIO DE VENTA`, `Unidad de Medida` = `HRS`.
- **Tarifa de mano de obra uniforme = 160.000 COP/hora.** Se verifica que `PRECIO DE VENTA = horas × 160.000` en el 100% de las filas.
  - → La tarifa/hora debe ser un **parámetro global configurable** (`TARIFA_HORA_MO`, default 160.000). Si el usuario la cambia, todos los precios de MO se recalculan.
- Todas las operaciones tienen `Afecta IVA = SI` (19%).

### 2.2 Repuestos (hoja `REPUESTOS`)
- 5.355 ítems. Columnas relevantes: `Descripción`, `Codigo Proveedor` (número de parte), `Afecta IVA`, `PRECIO VENTA`, `Unidad de Medida` = `UND`.
- `Afecta IVA`: 5.335 = `SI`, 19 = `NO`, 1 nulo → **el IVA es por ítem**, no global.
- Todos tienen `SERVICIO = NO` (son bienes, no servicios).

### 2.3 Consumibles / Aceite (caso especial)
Del ejemplo `ACEITE`, el aceite se comporta distinto a un repuesto normal:
- Se cobra por **litro**: `total_línea = precio_unitario_litro × litros`.
- Los litros **varían por modelo de vehículo** (en el ejemplo: entre 5 y 10 L).
- → El aceite (y cualquier consumible medido por volumen) debe modelarse como **componente con `cantidad` decimal y unidad `L`**, no como una línea de cantidad entera.

### 2.4 IVA
- IVA general del 19% en Colombia.
- **Inconsistencia a manejar:** en el ejemplo `ACEITE` el aceite figura con IVA 0, pero en la BD los aceites tienen `Afecta IVA = SI`. Por eso el IVA debe:
  1. tomarse por defecto del flag `Afecta IVA` del ítem en la BD, y
  2. poder **sobreescribirse por línea** en el constructor de paquetes.

### 2.5 Calidad de datos (precondición obligatoria)
En `REPUESTOS`, **1.197 de 5.353 precios están guardados como TEXTO** con separador de miles (ej. `"53,000.00"`) y 2 vienen **nulos**.
- Antes de exponer el catálogo, implementa una **capa de normalización** que:
  - convierta precios de texto a numérico (elimina comas de miles y separa decimales),
  - marque como `precio_invalido = true` los nulos/no parseables, para que el usuario los corrija y **no** puedan agregarse a un paquete sin precio.
- Normaliza también `Afecta IVA` (hay valores con espacios: `"SI "`) → boolean.

---

## 3. Modelo de dominio

Implementa estas entidades (nombres orientativos; adáptalos a la convención del proyecto):

```
CatalogoItem            # unificación consultable de repuestos + mano de obra
 ├─ id
 ├─ tipo                # ENUM: REPUESTO | MANO_DE_OBRA | CONSUMIBLE
 ├─ codigo_proveedor    # nº de parte o código de operación
 ├─ descripcion
 ├─ unidad              # UND | HRS | L
 ├─ horas               # solo MANO_DE_OBRA (nac_ucmp)
 ├─ precio_unitario     # numérico normalizado (MO = horas × tarifa_hora)
 ├─ afecta_iva          # boolean (default de la BD)
 └─ precio_invalido     # boolean (bloquea uso hasta corregir)

PaqueteServicio
 ├─ id
 ├─ nombre              # ej. "Cambio de Aceite"
 ├─ codigo              # SKU interno del servicio, autogenerado/editable
 ├─ descripcion
 ├─ version            # versionado; clonar crea nueva versión/paquete
 ├─ estado             # BORRADOR | ACTIVO | ARCHIVADO
 ├─ modelos_aplicables # lista de VehiculoModelo (aplicabilidad)
 ├─ margen_pct         # margen global opcional sobre costo (parametrizable)
 ├─ descuento_pct      # descuento global opcional
 └─ componentes[]      # -> PaqueteComponente

PaqueteComponente
 ├─ catalogo_item_id   # referencia al ítem (NO copia el precio; lo enlaza)
 ├─ cantidad           # decimal (litros para aceite, unidades para repuesto,
 │                     #          multiplicador para MO si aplica)
 ├─ precio_override     # opcional: precio unitario manual para esta línea
 ├─ afecta_iva_override # opcional: fuerza IVA sí/no en esta línea
 └─ obligatorio         # boolean: si el componente es opcional en el servicio

VehiculoModelo
 ├─ nombre              # ej. "REXTON G4 DIESEL", "ACTYON TORRES"
 ├─ motor / combustible # GSL | DSL, cilindraje si aplica
 └─ params_default      # ej. litros_aceite default para ese modelo
```

**Regla de integridad clave:** un `PaqueteComponente` **enlaza** al `CatalogoItem` por id, no copia su precio. Así, si mañana cambia el precio de un repuesto o la tarifa/hora, todos los paquetes que lo usan reflejan el cambio (salvo que tengan `precio_override`).

---

## 4. Motor de precios (reglas de cálculo)

Calcula **por línea** y luego agrega. Todo debe ser función pura y testeable.

```
# Precio unitario efectivo de la línea
precio_unit = componente.precio_override
              ?? (item.horas × TARIFA_HORA_MO   si item.tipo == MANO_DE_OBRA)
              ?? item.precio_unitario

# Base de la línea
base_linea  = precio_unit × componente.cantidad

# IVA de la línea
aplica_iva  = componente.afecta_iva_override ?? item.afecta_iva
iva_linea   = base_linea × IVA_PCT   si aplica_iva   else 0
total_linea = base_linea + iva_linea

# Paquete
subtotal    = Σ base_linea (de componentes incluidos)
iva_total   = Σ iva_linea
descuento   = subtotal × descuento_pct
total_pkg   = subtotal - descuento + iva_total    # define y documenta si el
                                                  # descuento aplica antes o
                                                  # después de IVA (ver §10)
```

Parámetros globales (configurables, no hardcodeados):
- `IVA_PCT` = 0.19
- `TARIFA_HORA_MO` = 160000
- Regla de **redondeo** a peso colombiano (sin decimales) — define el modo (HALF_UP recomendado) y aplícalo consistentemente.

**Cero errores de cálculo:** el total de un paquete reconstruido desde la BD debe poder cuadrar contra el ejemplo `ACEITE` línea por línea (ver §8).

---

## 5. Parametrización por el usuario (requisito central)

El usuario debe poder, **sin tocar código**:

1. **Crear/editar/clonar/archivar** paquetes de servicio.
2. **Agregar/quitar** componentes buscando en el catálogo (repuestos, MO, consumibles).
3. **Ajustar cantidad** por componente (litros de aceite, nº de repuestos, multiplicador de MO).
4. **Sobreescribir precio unitario** de una línea (con indicador visual de que está overrideado vs. precio de catálogo).
5. **Forzar IVA** sí/no por línea.
6. Marcar componentes como **obligatorios u opcionales** dentro del paquete.
7. Definir **aplicabilidad por modelo de vehículo** y, por modelo, sus **defaults** (ej. litros de aceite).
8. Aplicar **margen y/o descuento** global al paquete.
9. Editar **parámetros globales** (tarifa/hora, IVA) desde una pantalla de configuración, con recálculo en cascada.

Todo cambio de parámetro debe **recalcular el precio en vivo**.

---

## 6. Comportamiento del módulo / UI

- **Explorador de catálogo:** buscador por texto (descripción/código), filtros por tipo (Repuesto / MO / Consumible) e IVA; los ítems con `precio_invalido` se muestran señalados y **no se pueden agregar** hasta corregir.
- **Constructor de paquetes (canvas):** lista editable de líneas con columnas *Descripción · Código · Cant · Unidad · P.Unit · IVA · Total línea*, réplica de la estructura del ejemplo `ACEITE` (M.O. / Filtro Aceite / Filtro Aire / Aceite / …).
- **Panel de totales en vivo:** Subtotal · Descuento · IVA · **Total**, actualizado ante cada cambio.
- **Aplicabilidad:** selector multi-modelo; al generar el paquete "por modelo", clona el paquete base y aplica los defaults del modelo (p. ej. litros de aceite), tal como el ejemplo tiene un bloque por vehículo.
- **Persistencia y versionado:** guardar como BORRADOR/ACTIVO; clonar crea copia versionada; historial de cambios de precio/estructura.
- **Exportar** el paquete (o el catálogo de paquetes) a Excel con el mismo layout del ejemplo, para validación del negocio.

---

## 7. Precondiciones y validaciones

- Normalización de precios (texto→numérico) y de flags IVA **antes** de exponer datos.
- Un paquete **no puede activarse** si contiene líneas con `precio_invalido` o cantidad ≤ 0.
- Aceite/consumibles exigen `cantidad` (> 0) y unidad `L`.
- Validar que ninguna línea quede con IVA indefinido (default de BD o override).
- Todos los importes en COP, redondeo consistente, sin decimales en el total final.

---

## 8. Escenarios de aceptación (BDD)

Usa el ejemplo `ACEITE` como oráculo. Formato Gherkin, consistente con `ESCENARIOS_BDD`.

```gherkin
Característica: Construcción parametrizable de paquetes de servicio

  Antecedentes:
    Dado que el catálogo de REPUESTOS y MANO DE OBRA está cargado y normalizado
    Y la tarifa de mano de obra global es 160000 COP/hora
    Y el IVA global es 19%

  Escenario: Reconstruir el paquete "Cambio de Aceite" para un modelo
    Dado un paquete nuevo llamado "Cambio de Aceite" aplicable a "REXTON G4 DIESEL"
    Cuando agrego una línea de MANO DE OBRA de cambio de aceite
    Y agrego el repuesto "Filtro Aceite" con cantidad 1
    Y agrego el repuesto "Filtro Aire" con cantidad 1
    Y agrego el consumible "Aceite 5W30" con cantidad 6 litros
    Entonces cada línea muestra P.Unit, IVA y Total correctos
    Y el Total del paquete es la suma de los totales de línea
    Y el resultado cuadra con el bloque correspondiente del archivo ACEITE de referencia

  Escenario: Cambiar litros de aceite por modelo
    Dado el paquete "Cambio de Aceite" con aceite a 6 litros
    Cuando cambio la aplicabilidad a "ACTYON TORRES" cuyo default es 5 litros
    Entonces la cantidad de aceite se ajusta a 5 litros
    Y el Total del paquete se recalcula en vivo

  Escenario: Override de IVA en una línea de aceite
    Dado un componente de aceite cuyo ítem de BD tiene Afecta IVA = SI
    Cuando fuerzo IVA = NO en esa línea
    Entonces el IVA de esa línea pasa a 0
    Y el subtotal no cambia pero el Total del paquete disminuye

  Escenario: Recálculo global al cambiar la tarifa/hora
    Dado un paquete con al menos una línea de mano de obra
    Cuando cambio la tarifa global de 160000 a 170000 COP/hora
    Entonces el precio de las líneas de mano de obra se recalcula
    Y los paquetes que las contienen actualizan su Total

  Escenario: Bloqueo por dato inválido
    Dado un repuesto cuyo precio en la BD estaba como texto y no se pudo parsear
    Cuando intento agregarlo a un paquete
    Entonces el sistema lo impide y señala el ítem como precio inválido
```

---

## 9. Entregables esperados del agente

1. **Capa de datos:** cargador + normalizador de las hojas `REPUESTOS` y `MANO DE OBRA` a un catálogo unificado consultable (con reporte de ítems inválidos).
2. **Modelo y persistencia** de `PaqueteServicio` / `PaqueteComponente` / `VehiculoModelo` (según stack del proyecto: PostgreSQL + SQLAlchemy/FastAPI si aplica).
3. **Motor de precios** puro y testeado (§4) con parámetros globales configurables.
4. **API** para CRUD de paquetes, búsqueda de catálogo y cálculo de totales.
5. **Módulo/UI** de construcción parametrizable (§6) con precio en vivo.
6. **Exportador** a Excel con el layout del ejemplo.
7. **Suite de tests** que incluya los escenarios BDD de §8, con el ejemplo `ACEITE` como caso de regresión.
8. Estructura de proyecto conforme a la estructura estándar del proyecto.

---

## 10. Supuestos que debes confirmar antes o durante la implementación

- **Orden descuento vs. IVA:** ¿el descuento global aplica sobre la base (antes de IVA) o sobre el total (después de IVA)? Definir con el negocio.
- **Multiplicador de mano de obra:** ¿una línea de MO puede llevar cantidad > 1 (repetir la operación) o siempre es 1? En el ejemplo es una sola línea por servicio.
- **Margen:** ¿el `margen_pct` se aplica sobre costo para derivar precio, o los precios de la BD ya son de venta final? (En la BD las columnas son "PRECIO VENTA"/"PRECIO DE VENTA", lo que sugiere que ya son de venta; el margen quedaría como palanca opcional).
- **Modelos de vehículo:** ¿existe un catálogo maestro de modelos o se derivan de los bloques del ejemplo `ACEITE`? Si no existe, créalo como entidad editable.
- **Stack destino:** confirmar dónde vive el módulo (webapp CTI existente / servicio nuevo) para alinear framework y UI.
