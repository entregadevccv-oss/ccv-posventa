# CTI — Guía de Implementación desde Escenarios BDD (v2)

> Fuente: `ESCENARIOS_BDD_V1.xlsx` — versión actualizada. Reemplaza la guía anterior: el alcance creció de 126 a **265 escenarios** y de 51 a **534 reglas de negocio**, incorporando módulos completos que antes no existían (Inventario del Vehículo, Diagnóstico con SLA, Presupuesto multi-responsable con versionamiento, Planificación de Reparación, e Inventario/Compras con Kardex).

---

## 0. Cómo usar este documento

Cada **Fase** = un incremento entregable, con dependencias claras hacia las fases anteriores. Cada fase trae:
- Entidades y modelo de datos
- Reglas de negocio (RN) agrupadas por prefijo — resumen funcional, no transcripción literal (consulta el Excel, hoja "Reglas de Negocio", para el texto completo de cada regla)
- Escenarios con ID original (trazabilidad con QA)
- Endpoints sugeridos
- Puntos de decisión / notas del propio insumo que conviene resolver con el funcional

**Orden de implementación recomendado** (sigue el ciclo de vida real de la Orden de Servicio):

```
Fase 0  Catálogos base y maestros comerciales
Fase 1  Cliente
Fase 2  Vehículo
Fase 3  Recepción del Vehículo → crea la Orden de Servicio (OS)
Fase 4  Inventario de Ingreso del Vehículo
Fase 5  Diagnóstico (Inspección → Prueba de Ruta Inicial → Asignación Técnico → Control SLA)
Fase 6  Presupuesto — Construcción (usa catálogos de Fase 0)
Fase 7  Revisión del Presupuesto (multi-responsable de pago)
Fase 8  Nuevas Versiones del Presupuesto
Fase 9  Planificación y Asignación de la Reparación → Orden de Trabajo
Fase 10 Inventario/Compras transaccional (Notas de Entrada, Movimientos, Salidas, Kardex)
Fase 11 Reparación — Prueba de Ruta Final
Fase 12 (PENDIENTE) Control de Calidad, Entrega, Cierre — sin escenarios aún
```

**Nota de arquitectura:** la Fase 10 (Proveedores, Bodegas, Notas de Entrada por compra) puede construirse en **paralelo desde el inicio** junto con la Fase 0, porque no depende de la Orden de Servicio — solo la *entrega de repuestos a la OS* (`SAL-001..006`) depende de que exista una OS en estado "En Reparación" (Fase 9). Si tu equipo lo permite, es buen candidato a paralelizar con otro desarrollador mientras el resto avanza secuencialmente.

---

## 1. Fase 0 — Catálogos base y maestros comerciales

### Catálogos operativos (para Cliente/Vehículo)
```
TipoPersona, TipoIdentificacion (N:M con TipoPersona), Departamento, Ciudad (FK Departamento),
Marca, Linea (FK Marca), Color, ClaseVehiculo, TipoCarroceria, Combustible,
MotivoExcepcionKilometraje, MotivoIngreso (Mantenimiento | Aseguradora), TipoMantenimiento, Aseguradora
```

### Catálogos comerciales (para Presupuesto — RN-MOB, RN-REP, RN-PAQ)
Estos tres catálogos son **prerequisito de la Fase 6 (Presupuesto)** — constrúyelos antes.

**`ManoDeObra`** (RN-MOB-001 a 021, 21 reglas)
- Tipo: Interna / Externa. Descripción única obligatoria. Afecto/no afecto IVA.
- Tiempo estándar (horas) + Costo → **Precio de Venta calculado automáticamente** si es Interna (usando Valor Hora del taller); si es Externa, el precio se registra manualmente.
- Código interno autogenerado, unidad de medida siempre "Horas", estado inicial Activo.
- **No se elimina, solo se inactiva** (RN-MOB-016) — la inactivación no afecta históricos.
- Escenarios: `MOB001-005` (5) — Administrar Catálogo de Manos de Obra.

**`Repuesto`** (RN-REP-001 a 026/028, 27 reglas)
- Tipo desde catálogo, descripción + código proveedor (opcional) **únicos como combinación** (RN-REP-011/026).
- `ControlaStock` (booleano) → si true, Stock Mínimo y Máximo obligatorios y Máximo > Mínimo.
- Costo administrado automáticamente por el sistema (promedio ponderado desde compras, ver Fase 10) — **no editable manualmente**.
- Código interno autogenerado; no se elimina, solo Activo/Inactivo.
- Escenarios: `REP001-008` (8) — Administrar Catálogo de Repuestos.

**`Paquete`** (RN-PAQ-001 a 029, 29 reglas — el catálogo más complejo de esta fase)
- Compuesto por 1..n Manos de Obra + 0..n Repuestos (no puede ser solo repuestos, RN-PAQ-008).
- Vigencia (fecha inicio obligatoria, fin opcional); mismo nombre permitido si vigencias distintas.
- **Estrategia comercial** (una de 4): Precio Calculado, Descuento % , Descuento en Valor, Precio Fijo — define cómo se calcula el precio de venta sobre el valor base (suma de componentes).
- Cada componente define su forma de presentación: **"incluido en el paquete"** (no aparece como ítem independiente en cotización/factura) vs **"mostrar al cliente"** (aparece informativamente). Ambos van completos en la Orden de Trabajo del técnico.
- Cambios de composición/precio requieren **nueva versión del paquete** (RN-PAQ-023) — no se edita el vigente.
- Escenarios: `PAQ001-016` (16) — Administrar Catálogo de Paquetes.

### Endpoints sugeridos
```
POST/GET/PUT  /catalogos/manos-obra
POST/GET/PUT  /catalogos/repuestos
POST/GET/PUT  /catalogos/paquetes
```

---

## 2. Fase 1 — Cliente

Sin cambios estructurales de fondo respecto a la versión anterior del análisis, con dos reglas nuevas explícitas:
- **RN-CLI-012**: deben diligenciarse todos los campos obligatorios definidos por el negocio (regla general, antes implícita).
- **RN-CLI-013**: Email y Móvil deben cumplir formato antes de guardar (antes eran escenarios sueltos, ahora es RN explícita).

### Reglas clave (13 RN — CLI-001 a 013)
- (tipo_identificacion, numero_identificacion) = clave única de negocio (RN-CLI-002).
- Tipo de identificación condicionado por tipo de persona; NIT solo para Jurídica y con dígito de verificación (RN-CLI-001/010).
- Ciudad filtrada por departamento (RN-CLI-005).
- Mientras no se guarde, todo es editable (RN-CLI-011).

### Escenarios (26): `CL001-026`
Consultar (3) · Registrar nuevo (21, incluye cancelaciones) · Actualizar (1) — mismo detalle que la guía anterior.

### Endpoints
```
GET /clientes?identificacion=&razon_social=
POST /clientes
PUT /clientes/{id}
```

---

## 3. Fase 2 — Vehículo

Estructuralmente igual a la versión anterior. **RN-VEH-006 y 007** ahora son explícitas como reglas generales (obligatoriedad de campos, edición libre mientras no se guarde).

### Reglas clave (8 RN — VEH-001 a 008)
- Placa, VIN y motor: **tres identificadores únicos independientes** (RN-VEH-001/002/003).
- Línea filtrada por marca (RN-VEH-005).

### Escenarios (20): `VEH001-020`
Registro (17, incluye creación dinámica de marca/línea/color) · Consultar (1) · Actualizar (1) · Cancelar.

> **Nota:** la versión anterior dejaba abierta la pregunta de si VIN/motor deberían bloquearse tras el registro. El insumo actualizado no la resuelve explícitamente — sigue siendo una decisión a validar con el funcional antes de habilitar edición completa post-creación.

### Endpoints
```
GET /vehiculos?placa=
POST /vehiculos
PUT /vehiculos/{id}
POST /catalogos/marcas | /lineas | /colores
```

---

## 4. Fase 3 — Recepción del Vehículo (crea la Orden de Servicio)

### Cambio importante respecto a la versión anterior
El "segundo set" de escenarios de siniestro/aseguradora que antes aparecía duplicado y desordenado (`REC-001` a `REC-003` con guion) **ya fue consolidado** dentro del set principal como `REC009-012`. Ya no hay ambigüedad entre dos procesos — es un solo flujo de Recepción con motivo de ingreso.

### Entidad `OrdenServicio` — campos nuevos respecto a la versión anterior
| Campo nuevo | Obligatorio | Regla |
|---|---|---|
| motivo_ingreso | Sí | Mantenimiento \| Aseguradora (RN-REC-024/025) |
| tipo_mantenimiento | Condicional | Obligatorio si motivo = Mantenimiento (RN-REC-026) |
| aseguradora_id | Condicional | Obligatorio si motivo = Aseguradora |
| identificador_siniestro | Condicional | Obligatorio si motivo = Aseguradora |
| numero_poliza | Condicional | Obligatorio si motivo = Aseguradora |
| perito_nombre / perito_contacto | Condicional | Obligatorio si motivo = Aseguradora (RN-REC-027) |
| requiere_inventario_ingreso | Sí | Booleano definido por el Asesor durante la recepción (RN-REC-022/023) |

El resto del modelo (síntomas, operaciones, kilometraje condicional, SOAT/tecnomecánica) se mantiene igual a lo ya documentado.

### Reglas clave adicionales (27 RN — REC-001 a 027)
- **RN-REC-017**: no más de una OS activa por vehículo (constraint transaccional, no solo UI).
- **RN-REC-013**: síntomas u operaciones — al menos uno.
- **RN-REC-021** (actualizada): el kilometraje pendiente ahora se puede completar **hasta antes de finalizar el diagnóstico** (antes decía "en cualquier etapa posterior") — ajusta la validación de bloqueo en Fase 5 (Control del Diagnóstico), no solo en Recepción.
- **RN-REC-022/023/008**: si se marca que la OS requiere inventario de ingreso, el sistema debe habilitar esa opción y **bloquear el avance a inspección hasta finalizarlo** (ver RN-INV-008 en Fase 4).

### Escenarios (12): `REC001-012`
- `REC001-006` Happy/alterno — recepción estándar (igual a antes)
- `REC007` Excepción — información obligatoria incompleta
- `REC008` Happy — consultar por OS
- `REC009` Regla — definir que la OS **no** requiere inventario de ingreso
- `REC010` Alterno — recepción por **aseguradora**
- `REC011` Alterno — recepción por **mantenimiento**
- `REC012` Excepción — recepción por aseguradora sin datos obligatorios del siniestro

### Endpoints
```
POST /ordenes-servicio
GET  /ordenes-servicio/{id}
```

---

## 5. Fase 4 — Inventario de Ingreso del Vehículo (módulo nuevo)

Se ejecuta **solo si** `requiere_inventario_ingreso = true` en la OS (Fase 3), y **antes** de poder inspeccionar (Fase 5).

### Entidad `InventarioIngreso`
- Accesorios, elementos y documentos entregados con el vehículo (RN-INV-002).
- Estado exterior / novedades observadas (RN-INV-003).
- Registro fotográfico como evidencia (RN-INV-004) — **conservar solo 1 mes** desde la entrega del vehículo al cliente (RN-INV-007, política de retención a implementar como job de limpieza).
- Firma del Asesor **y** del cliente/persona que entrega, obligatoria para finalizar (RN-INV-005).
- Al finalizar, genera automáticamente PDF asociado a la OS (RN-INV-006).

### Reglas clave (8 RN — INV-001 a 008)
- **RN-INV-001/008**: si es obligatorio, debe completarse antes de iniciar inspección — bloquea el avance de la OS.

### Escenarios (4): `INV001-004`
- `INV001` Happy — registrar inventario completo
- `INV002` Alterno — registrar con novedades en el estado del vehículo
- `INV003` Excepción — finalizar sin información obligatoria
- `INV004` Excepción — intentar avanzar a inspección sin finalizar el inventario obligatorio

### Endpoints
```
POST /ordenes-servicio/{id}/inventario-ingreso
GET  /ordenes-servicio/{id}/inventario-ingreso/pdf
```

---

## 6. Fase 5 — Diagnóstico (Inspección → Prueba de Ruta Inicial → Asignación → Control SLA)

Este es el módulo que más creció: pasó de un solo bloque (Inspección) a **4 subprocesos encadenados**, cada uno con su propia máquina de estados interna sobre la misma OS.

### 6.1 Inspección (`Jefe de Taller`) — 11 RN (INS-001 a 011), 12 escenarios `INS001-012`
Igual a la versión anterior en esencia (solo agregar, nunca modificar/eliminar síntomas u operaciones de recepción — RN-INS-002), con una adición importante:
- **RN-INS-007/008**: si la inspección determina que se requiere prueba de ruta inicial, **debe ejecutarse antes de asignar Técnico Responsable**, y la OS permanece en "Abierta" mientras esté pendiente.
- **RN-INS-010**: el documento "Síntomas y Solicitudes de Reparación" se consolida y regenera en cada etapa posterior (recepción → inspección → asignación).

Escenarios nuevos respecto a la v1: `INS006` (inspección que sí requiere prueba de ruta) y `INS007` (sin observaciones) — matiz de cobertura, no cambio de reglas.

### 6.2 Prueba de Ruta Inicial (`PRI`) — 10 RN (PRI-001 a 010), 9 escenarios `PRI001-009`
**Módulo completamente nuevo.**
- Solo aplica si fue marcada como requerida en la inspección, y solo sobre OS en estado "Abierta".
- Al iniciar: fecha, hora inicial, kilometraje inicial, nivel de combustible inicial, usuario autenticado (automático).
- Al finalizar: hora final, kilometraje final, combustible final, tipo de terreno (catálogo), si fue en presencia del cliente (si sí → nombre del acompañante obligatorio, RN-PRI-006).
- **Una vez finalizada, no puede modificarse** (RN-PRI-009) — inmutable, como un documento legal.
- Genera PDF automáticamente al finalizar (RN-PRI-007/010).

Escenarios: `PRI001` iniciar, `PRI002` finalizar, `PRI003` sin presencia del cliente, `PRI004` con incidentes durante el recorrido, `PRI005-008` excepciones (OS no abierta, info incompleta, acompañante faltante, intento de modificar ya finalizada), `PRI009` generar PDF.

### 6.3 Asignación de Técnico Responsable (`AST`) — 11 RN (AST-001 a 011), 3 escenarios `AST001-003`
**Módulo nuevo**, separado de la inspección (antes estaba fusionado).
- Técnico único por OS (RN-AST-002). Interno (solo asignable por Jefe de Taller, y solo si está Activo) o Externo (asignable también por Asesor de Posventa, requiere especialidad — RN-AST-003/004/005/006).
- **Al confirmar, la OS cambia automáticamente a "En Diagnóstico"** (RN-AST-008) — este es el punto exacto de la transición que en la guía anterior quedaba ambiguo ("Asignada" vs "En Diagnóstico"). **Queda resuelto: es "En Diagnóstico".**
- Regenera el PDF de Síntomas y Solicitudes de Reparación incluyendo firma del técnico (RN-AST-009/010).
- Debe generar eventos/notificaciones al técnico (RN-AST-011) — candidato a integrarse con tu pipeline n8n/WhatsApp.

Escenarios: `AST001` técnico interno, `AST002` técnico externo, `AST003` consultar/descargar/imprimir el PDF de síntomas.

### 6.4 Control del Diagnóstico — SLA (`CDG`) — 16 RN (CDG-001 a 016), 7 escenarios `CDG001-007`
**Módulo nuevo — introduce control de tiempos (SLA) por primera vez en todo el sistema.**
- Inicia automáticamente cuando la OS pasa a "En Diagnóstico" (RN-CDG-001).
- **Tiempo máximo: 1 hora** desde la asignación del técnico (RN-CDG-002).
- Si se cumple sin confirmación de finalización → notifica al Jefe de Taller (RN-CDG-003).
- Jefe de Taller puede autorizar **hasta 2 prórrogas de 15 min cada una** (RN-CDG-004/005) — máximo 1h30 total.
- Agotadas las 2 prórrogas sin finalizar → notifica a Jefe de Taller **y** Gerente de Posventa (RN-CDG-008) — escalamiento a segundo nivel.
- Solo el Jefe de Taller puede confirmar la finalización del diagnóstico (RN-CDG-009) — esto detiene el temporizador.
- Traza completa: fecha/hora inicio, fin, prórrogas, quién las autorizó (RN-CDG-006/011).
- El Técnico Responsable puede **reasignarse** mientras el diagnóstico está en curso (RN-CDG-014/015), con trazabilidad de todas las asignaciones.
- **El proceso de Presupuesto (Fase 6) solo puede iniciar cuando el diagnóstico se confirma como finalizado** (RN-CDG-016) — gate crítico entre fases.

Escenarios: `CDG001` iniciar control, `CDG002` confirmar finalización, `CDG003/004` autorizar 1ª/2ª prórroga, `CDG005` vencimiento del tiempo máximo, `CDG006` reasignar técnico, `CDG007` registrar kilometraje pendiente antes de finalizar diagnóstico (conecta con RN-REC-021).

**Recomendación de implementación:** este es el primer módulo que requiere un job/scheduler (para notificar vencimientos) — probablemente un cron o cola de trabajos diferidos (ej. n8n con nodo Wait, o un worker con `pg_cron`/Celery si tu stack ya usa Python/Postgres). No lo implementes como polling desde el frontend.

### Endpoints sugeridos (Fase 5 completa)
```
PATCH /ordenes-servicio/{id}/inspeccion
POST  /ordenes-servicio/{id}/sintomas        (origen=inspeccion, solo insert)
POST  /ordenes-servicio/{id}/operaciones     (origen=inspeccion, solo insert)
POST  /ordenes-servicio/{id}/prueba-ruta-inicial/iniciar
PATCH /ordenes-servicio/{id}/prueba-ruta-inicial/finalizar
GET   /ordenes-servicio/{id}/prueba-ruta-inicial/pdf
POST  /ordenes-servicio/{id}/tecnico-responsable
PATCH /ordenes-servicio/{id}/diagnostico/confirmar
POST  /ordenes-servicio/{id}/diagnostico/prorroga
```

---

## 7. Fase 6 — Presupuesto: Construcción (módulo nuevo, el más grande del sistema — 102 RN)

Este es, con diferencia, el subproceso más complejo del insumo. Recomiendo dividirlo en **sub-incrementos** dentro de la misma fase, en este orden:

### 7.1 Ciclo de vida y versión inicial (RN-PRE-001 a 015)
- Solo se puede crear Presupuesto sobre OS con **diagnóstico finalizado** (gate de Fase 5).
- Una OS tiene **una única versión vigente** de Presupuesto a la vez.
- La versión nace automáticamente al registrar el **primer concepto** (mano de obra, repuesto o paquete) — no hay un "crear presupuesto" explícito, es efecto colateral del primer ítem agregado (RN-PRE-003).
- Estado inicial: **"En Construcción"** — editable libremente, con múltiples sesiones de edición sin generar nuevas versiones (RN-PRE-006/007).
- Pasa a **"En Aprobación"** solo cuando: todos los conceptos tienen Responsable de Pago asignado Y el presupuesto está completo (RN-PRE-011/012). A partir de ahí, **inmutable** — cualquier cambio requiere nueva versión (Fase 8).

### 7.2 Incorporar Manos de Obra (RN-PRE-016 a 025)
- Se buscan por descripción/código interno/código proveedor, solo Activas.
- Precio unitario editable en el presupuesto **sin alterar** el catálogo (RN-PRE-020).
- Descuento porcentual individual por línea. Subtotal = precio − descuento; IVA sobre subtotal; total = subtotal + IVA.

### 7.3 Incorporar Repuestos y su asociación a Manos de Obra (RN-PRE-026 a 050)
- Un repuesto puede quedar **independiente** o **distribuido entre varias manos de obra** (ej. un kit de frenos usado en dos operaciones distintas).
- La suma de cantidades distribuidas **no puede superar** la cantidad total del repuesto en el presupuesto — validación crítica (RN-PRE-028/045/050).
- Al eliminar una mano de obra con repuestos asociados, el sistema **pregunta** si se conservan como conceptos independientes (RN-PRE-030) — UX explícita, no automática.
- Disponibilidad de stock se muestra **solo informativamente**, no bloquea (RN-PRE-036).

### 7.4 Incorporar Paquetes (RN-PRE-051 a 063)
- Al seleccionar un paquete, se copian automáticamente su composición y valores vigentes del catálogo — **inmutable** dentro del presupuesto (no se puede modificar composición, precios ni descuentos de un paquete ya incorporado, RN-PRE-058/059).
- Componentes "incluidos" no aparecen como ítems propios; "mostrar al cliente" sí aparecen informativamente.
- Al eliminar el paquete, se eliminan en cascada todos sus componentes (RN-PRE-062).

### 7.5 Responsables de Pago (RN-PRE-064 a 080)
- Un presupuesto puede tener **múltiples Responsables de Pago** simultáneos: Cliente, Persona Natural, Persona Jurídica, Aseguradora, Importadora, Taller (RN-PRE-066).
- Cada concepto (mano de obra, repuesto independiente, paquete) tiene **un único** Responsable de Pago.
- Los repuestos asociados a una mano de obra **heredan** su Responsable de Pago (RN-PRE-069) — si cambia el de la mano de obra, cambia el de sus repuestos automáticamente.
- Si un repuesto está distribuido entre manos de obra con **distintos** responsables, su cantidad también se distribuye entre esos responsables (RN-PRE-072) — caso de borde importante para el modelo de datos (relación N:M cantidad-ponderada, no solo FK simple).
- El sistema agrupa automáticamente los conceptos por responsable para generar el **"Presupuesto Individual"** de cada uno (RN-PRE-076/077/078).

### 7.6 Cálculo económico (RN-PRE-081 a 096)
- Subtotal/IVA/Total se calculan **por concepto**, luego se consolidan por Responsable de Pago (Presupuesto Individual), y finalmente se suman todos para el **Presupuesto General**.
- Repuestos: IVA solo si están marcados como gravados en el catálogo. Manos de obra: IVA según configuración tributaria del taller. Paquetes: IVA por componente "mostrado al cliente".
- **Toda modificación recalcula automáticamente** antes de permitir guardar (RN-PRE-095) — trátalo como una operación transaccional atómica, no cálculos parciales persistidos.

### 7.7 Documentos (RN-PRE-097 a 104)
- Se genera y actualiza automáticamente un **PDF del Presupuesto General** desde el primer concepto, más un **PDF independiente por cada Responsable de Pago**.

### Escenarios de Fase 6: 66 en total
- `PRE001-023` Crear Presupuesto – Versión Inicial (23)
- `PRE024-029` Responsables de Pago (6)
- `PRE030-034` Cálculo del Presupuesto (5)
- `PRE035-036` Documentos del Presupuesto (2)

### Endpoints sugeridos
```
POST   /ordenes-servicio/{id}/presupuesto/manos-obra
POST   /ordenes-servicio/{id}/presupuesto/repuestos
POST   /ordenes-servicio/{id}/presupuesto/paquetes
PATCH  /ordenes-servicio/{id}/presupuesto/responsable-pago
POST   /ordenes-servicio/{id}/presupuesto/enviar-aprobacion
GET    /ordenes-servicio/{id}/presupuesto/pdf
GET    /ordenes-servicio/{id}/presupuesto/{responsable_id}/pdf
```

> **Nota de la hoja "Cobertura"** (que en esta versión funciona como notas de diseño, no como tracker): hay una anotación del equipo funcional descartando explícitamente un estado intermedio "Listo para aprobación" — *"NO, podría pasar directamente a En Aprobación, el asesor deberá garantizar el envío al cliente"*. Confirma que el ciclo de vida es **En Construcción → En Aprobación** directo, sin estado intermedio. Úsalo como criterio de diseño del enum.

---

## 8. Fase 7 — Revisión del Presupuesto (59 RN — el segundo módulo más grande)

Ocurre **fuera del sistema interno**, vía un enlace único por Responsable de Pago (probable integración con tu flujo WhatsApp/portal externo).

### Reglas clave
- **RN-REV-001/002**: enlace único por Presupuesto Individual — cada Responsable de Pago solo ve sus propios conceptos, nunca los de otros responsables de la misma OS.
- **RN-REV-011 a 020**: aprobación/no aprobación por concepto (Mano de Obra, Repuesto, Paquete o componente de Paquete), con opción de aprobar/rechazar todo de una vez.
- **RN-REV-022 a 030 — lógica de Paquetes en revisión** (la parte más delicada):
  - Aprobar el paquete completo → todos sus componentes quedan Aprobados, se conserva el precio comercial del paquete.
  - Rechazar el paquete completo → todo No Aprobado.
  - Aprobar/rechazar componente por componente → si **todos** quedan aprobados, el paquete se mantiene como paquete con su precio comercial; si **algún** componente es rechazado, el sistema **"desarma" el paquete**: pierde el descuento comercial y recalcula cada componente aprobado a su **precio individual de catálogo** (RN-REV-027/028/036). Esto es lógica de negocio no trivial — impleméntalo como un servicio de recálculo dedicado, con tests específicos para el caso "paquete desarmado".
- **RN-REV-042 a 050**: al finalizar la revisión, se solicita confirmar a nombre de quién se factura (el mismo responsable o un tercero) — **esta información es solo de apoyo a facturación, no crea/actualiza clientes automáticamente** (RN-REV-047).
- **RN-REV-051 a 056 — estado del Presupuesto General** se deriva de los estados de todos los Presupuestos Individuales:
  - Todos Aprobados → General Aprobado
  - Todos No Aprobados → General No Aprobado
  - Mezcla → General en **Aprobación Parcial**
  - Al menos uno pendiente → General sigue En Aprobación
- **RN-REV-057/058**: los responsables revisan **en paralelo**, sin bloquearse entre sí.

### Escenarios (27): `REV001-027`

### Endpoints sugeridos
```
GET   /presupuesto-individual/{token}            (acceso público vía enlace único)
PATCH /presupuesto-individual/{token}/decision
POST  /presupuesto-individual/{token}/finalizar
```

---

## 9. Fase 8 — Nuevas Versiones del Presupuesto (37 RN)

Cubre el caso "el diagnóstico cambia de alcance" o "un responsable rechazó algo y hay que renegociar".

### Reglas clave
- Solo se genera nueva versión a partir de una **versión previamente finalizada**, y siempre desde la **última** versión (nunca desde una histórica intermedia) — RN-PREV-001/004.
- Solo puede existir **una versión "En Actualización" a la vez** por presupuesto (RN-PREV-005/006).
- Solo el **Asesor de Posventa** puede generar y editar nuevas versiones (RN-PREV-008/033).
- La nueva versión hereda la distribución de responsables de pago y el estado de aprobación de los conceptos no modificados (RN-PREV-009/010/034) — **solo se re-envían a revisión los responsables cuyos conceptos cambiaron** (RN-PREV-017/020), no todos.
- Conceptos previamente rechazados que se reincorporan quedan en estado **"Pendiente de Revisión"** (RN-PREV-031).
- Historial completo e inmutable de todas las versiones (RN-PREV-023 a 030) — modela esto como tabla append-only, nunca UPDATE sobre versiones cerradas.

### Escenarios (14): `PREV001-014`

### Endpoints sugeridos
```
POST /ordenes-servicio/{id}/presupuesto/nueva-version
GET  /ordenes-servicio/{id}/presupuesto/versiones
GET  /ordenes-servicio/{id}/presupuesto/versiones/{n}
```

---

## 10. Fase 9 — Planificación y Asignación de la Reparación (27 RN)

### Reglas clave
- Solo aplica cuando el Presupuesto General está **Aprobado** (RN-PLA-001).
- Fecha estimada de entrega: manual, considerando disponibilidad de técnicos/proveedores (RN-PLA-003/005) — **solo puede modificarse si hay una nueva versión de presupuesto que cambie el alcance** (RN-PLA-006).
- El sistema **propone** como ejecutor al técnico que hizo el diagnóstico, pero el usuario puede confirmarlo o asignar otro (RN-PLA-007/008).
- Cada Mano de Obra o Paquete aprobado tiene **un único ejecutor** (Interno o Externo, con especialidad si Externo) — RN-PLA-009/011/012/013.
- La **Orden de Trabajo (PDF)** solo se genera cuando **todos** los conceptos aprobados tienen ejecutor asignado (RN-PLA-014) — gate antes de avanzar.
- Al generarse la Orden de Trabajo, **la OS cambia automáticamente a "En Reparación"** (RN-PLA-022) — esta es la transición que habilita la Fase 10 (entrega de repuestos) y Fase 11 (prueba de ruta final).

### Escenarios (8): `PLA001-008`

### Endpoints sugeridos
```
POST /ordenes-servicio/{id}/planificacion/ejecutores
POST /ordenes-servicio/{id}/planificacion/orden-trabajo
GET  /ordenes-servicio/{id}/planificacion/orden-trabajo/pdf
```

---

## 11. Fase 10 — Inventario / Compras (subsistema transaccional, 76 RN entre ENT+MEN+SAL+OMS+KDX+PRV+BOD)

Como se indicó en la sección 0, **Proveedores y Bodegas se pueden construir desde la Fase 0**. Lo que sí depende de fases posteriores es la entrega de repuestos a una OS específica.

### 11.1 Proveedores (`PRV`, 9 RN) y Bodegas (`BOD`, 8 RN)
Catálogos estándar: identificación única, estado Activo/Inactivo (nunca eliminación física), sin afectar históricos al inactivar. Bodega adicionalmente exige nombre único y no permite inactivarse si tiene existencias (RN-BOD-006).
Escenarios: `PRV-001..008` (8), `BOD-001..008` (8).

### 11.2 Nota de Entrada por Compra (`ENT`, 20 RN)
- Compra Nacional o por Importación, asociada a proveedor activo + bodega activa + repuestos activos del catálogo.
- Opcionalmente asociable a una OS específica (compra por demanda).
- **Al registrar: incrementa stock, recalcula costo promedio ponderado, actualiza último precio de compra, y genera el movimiento en Kardex** — los cuatro efectos ocurren atómicamente (RN-ENT-012 a 015).
- Solo modificable si el repuesto **no** ha tenido movimientos de salida posteriores (RN-ENT-017/018).
- La hoja de notas ("Cobertura") incluye un ejemplo numérico completo de costo promedio ponderado — útil para tus tests unitarios: compra inicial 10×$100=$1.000 → compra 20×$120=$2.400 → nuevo promedio = (1.000+2.400)/30 = **$113,33**. Replica esta fórmula exacta: `nuevo_promedio = (stock_actual × costo_promedio_actual + cantidad_entrante × costo_entrante) / (stock_actual + cantidad_entrante)`.

Escenarios: `ENT-001..007` (7).

### 11.3 Otros Movimientos de Entrada (`MEN`, 25 RN)
Tipos: Inventario Inicial (una sola vez, RN-MEN-009), Ajuste Positivo (requiere motivo), Traslado Recibido (debe referenciar una Nota de Salida por Traslado pendiente), Devolución (referencia una Nota de Salida de Entrega al Taller, no puede exceder la cantidad entregada), Ingreso por Obsequio, Préstamo Recibido, Ingreso por Aprovechamiento (costo inicial = 0, solo repuestos tipo Aprovechamiento).
Escenarios: `MEN-001..009` (9).

### 11.4 Salidas — Entrega de Repuestos a la OS (`SAL`, 16 RN) — **depende de Fase 9**
- Una única Nota de Salida por OS, generable solo si la OS está **"En Reparación"** (RN-SAL-002).
- Carga automáticamente los repuestos **aprobados** en el presupuesto — no se pueden agregar/quitar referencias libremente (RN-SAL-004).
- Permite **entregas parciales** repetidas hasta completar la cantidad solicitada (RN-SAL-005/007), validando contra existencias disponibles.
- Cada entrega actualiza Kardex y el saldo de la OS; cuando se completa todo, la nota pasa a estado "Completa" — **requisito para poder finalizar la reparación** (RN-SAL-013/017).
- Si un repuesto pendiente ya no se va a usar, se exige **nueva versión del presupuesto** antes de cerrar (RN-SAL-018) — conecta de vuelta con Fase 8.

Escenarios: `SAL-001..006` (6).

### 11.5 Otros Movimientos de Salida (`OMS`, 17 RN)
Ajuste Negativo, Traslado Enviado (deja pendiente confirmación en bodega destino vía MEN), Entrega de Obsequio, Devolución de Préstamo (no puede exceder lo pendiente), Salida de Aprovechamiento, Obsolescencia (retiro definitivo). **Una Nota de Salida registrada nunca se modifica** (RN-OMS-007) — cualquier corrección es un nuevo movimiento.
Escenarios: `OMS-001..009` (9).

### 11.6 Kardex (`KDX`, 16 RN)
- Consulta de solo lectura (RN-KDX-016) — nunca se crea/edita/elimina desde aquí.
- Filtro por bodega (obligatorio), rango de fechas y repuesto (opcionales).
- Movimientos ordenados cronológicamente, agrupados por repuesto, con subtotales mensuales y resumen final (entradas, salidas, saldo, costo promedio, valor total).
- Exportable a Excel y PDF conservando filtros (RN-KDX-013).

Escenarios: `KDX-001..006` (6).

### Endpoints sugeridos
```
POST/GET/PUT  /proveedores
POST/GET/PUT  /bodegas
POST /inventario/notas-entrada           (compras)
POST /inventario/movimientos-entrada     (otros)
POST /ordenes-servicio/{id}/notas-salida (entrega a OS)
POST /inventario/movimientos-salida      (otros)
GET  /inventario/kardex?bodega=&repuesto=&desde=&hasta=
```

---

## 12. Fase 11 — Reparación: Prueba de Ruta Final (13 RN)

### Reglas clave
- Solo sobre OS en "En Reparación"; **opcional**, decisión del Jefe de Taller (RN-PRF-001/003) — aunque el sistema la **sugiere** si hubo prueba de ruta inicial (RN-PRF-004).
- Resultado binario: Aprobada / No Aprobada. Si No Aprobada, observaciones obligatorias y **la OS permanece En Reparación** (RN-PRF-008/009). Si Aprobada, **la OS cambia automáticamente a "Control de Calidad"** (RN-PRF-010).
- Se pueden registrar **múltiples** pruebas mientras no haya una Aprobada; una vez hay una Aprobada, no se permiten más para esa OS (RN-PRF-011/013).

### Escenarios (6): `PRF-001..006`

### Endpoints sugeridos
```
POST /ordenes-servicio/{id}/prueba-ruta-final
```

---

## 13. Fase 12 — Pendiente de especificación (gap confirmado)

El insumo actualizado **sigue sin tener escenarios BDD ni reglas de negocio** para: **Control de Calidad, Lista para Entrega, Entregada, Cerrada**. La máquina de estados (sección 14) ya define quién es responsable y cuándo se activa cada uno, pero antes de codificar esta fase necesitas el mismo nivel de detalle Gherkin + RN que tuvieron Diagnóstico y Presupuesto — en particular: criterios de aprobación del Control de Calidad, contenido del documento de cierre, y qué pasa si Control de Calidad rechaza y regresa a "En Reparación" (esa transición sí existe en la tabla de estados).

---

## 14. Máquina de estados completa de la Orden de Servicio

| Estado | Se establece cuando | Responsable | Transiciones permitidas |
|---|---|---|---|
| Abierta | Se registra la recepción | Asesor/Sistema | En Diagnóstico, Cancelada |
| En Diagnóstico | Se confirma la asignación del Técnico Responsable (RN-AST-008) | Jefe de Taller/Asesor | Pendiente Aprobación |
| Pendiente Aprobación | Técnico finaliza diagnóstico y cotiza | Técnico | Aprobada, Rechazada |
| Aprobada | Cliente aprueba cotización | Asesor | En Reparación |
| Rechazada | Cliente rechaza cotización | Asesor | Cerrada (⚠️ definir si puede reabrirse) |
| En Reparación | Se genera la Orden de Trabajo (RN-PLA-022) | Técnico | Pendiente Repuestos, Control de Calidad |
| Pendiente Repuestos | Falta de repuestos | Técnico/Jefe de Taller | En Reparación |
| Control de Calidad | Prueba de Ruta Final Aprobada (RN-PRF-010) o reparación termina | Resp. Calidad/Jefe de Taller | Lista para Entrega, En Reparación |
| Lista para Entrega | Supera control de calidad | Resp. Calidad | Entregada |
| Entregada | Se entrega al cliente | Asesor | Cerrada |
| Cerrada | Cierre administrativo | Sistema/Admin | Ninguno |
| Cancelada | Asesor cancela | Asesor | Ninguno |

**Confirmado por esta versión del insumo (ya no es ambiguo):** la transición a "En Diagnóstico" ocurre al confirmar el Técnico Responsable (Fase 5.3), no en un estado intermedio "Asignada" — la guía anterior señalaba esto como pendiente de resolver; ya está resuelto por RN-AST-008.

**Recomendación sin cambios:** modela las transiciones como tabla validada en backend (`estado_origen`, `estado_destino`, `responsable`), no solo en frontend — con este nivel de complejidad (12 estados, múltiples gates entre fases) es indispensable.

---

## 15. Escenarios WhatsApp (Escenarios WH) — sin cambios respecto a la versión anterior

Sigue cubriendo únicamente **Registrar/Actualizar Cliente** como máquina de estados conversacional (`INICIO_PROCESO → IDENTIFICANDO_CLIENTE → VALIDANDO_CLIENTE → ... → FIN_PROCESO`). No se agregó cobertura conversacional para Vehículo, Recepción, ni ningún módulo nuevo (Diagnóstico, Presupuesto, Inventario) — sigue siendo terreno a diseñar cuando development llegue a ese punto, reutilizando el mismo patrón de estados.

---

## 16. Checklist de implementación (orden recomendado)

- [ ] Fase 0a — Catálogos operativos (Cliente/Vehículo)
- [ ] Fase 0b — Catálogos comerciales: Mano de Obra → Repuestos → Paquetes (en ese orden, por dependencia)
- [ ] Fase 0c *(paralelizable)* — Proveedores, Bodegas
- [ ] Fase 1 — Cliente
- [ ] Fase 2 — Vehículo — **resolver si VIN/motor deben bloquearse tras el registro**
- [ ] Fase 3 — Recepción / creación de OS (incluye motivo de ingreso mantenimiento/aseguradora)
- [ ] Fase 4 — Inventario de Ingreso (condicional)
- [ ] Fase 5 — Diagnóstico: Inspección → Prueba Ruta Inicial → Asignación Técnico → Control SLA (requiere scheduler/jobs)
- [ ] Fase 6 — Presupuesto: Construcción (el bloque más grande — planea sprint dedicado, sub-incrementos 7.1 a 7.7 de este documento)
- [ ] Fase 7 — Revisión del Presupuesto (incluye lógica de "desarmado" de paquetes — tests dedicados)
- [ ] Fase 8 — Nuevas Versiones del Presupuesto
- [ ] Fase 9 — Planificación y Asignación → Orden de Trabajo
- [ ] Fase 10 — Inventario/Compras transaccional (Notas Entrada, Movimientos, Salidas, Kardex) — catálogos Proveedores/Bodegas pueden ir desde Fase 0c
- [ ] Fase 11 — Prueba de Ruta Final
- [ ] Máquina de estados de OS como validador transaccional en backend, desde la Fase 3 en adelante
- [ ] Solicitar al funcional escenarios Gherkin + RN para Control de Calidad, Entrega y Cierre antes de codificar la Fase 12
- [ ] Escenarios WhatsApp equivalentes para Vehículo y Recepción, extendiendo el patrón ya definido para Cliente
