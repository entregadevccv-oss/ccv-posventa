# CTI — Hallazgos de QA (Yasmin) — 13-15 Ago 2026

> Fuente: mensajes de Slack/Teams de Yasmin, 49 ítems sin estructurar, mezclando bugs, ajustes de UX y requisitos nuevos across 4 módulos. Reorganizado por módulo y tipo para poder convertirse directamente en tickets/tareas de desarrollo.

## Cómo se clasificó cada ítem
- 🐛 **Bug** — algo definido que no funciona como se especificó
- 🎨 **UX** — ajuste de experiencia/interacción, no cambia el modelo de datos
- 📋 **Regla nueva** — requisito de negocio no documentado antes en el BDD
- ⚠️ **Conflicto con BDD** — contradice o reemplaza algo ya definido en `CTI_Implementacion_Escenarios.md` (v2) — requiere decisión antes de tocar código

---

## 1. Módulo Cliente

### Campos y modelo de datos
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 2 | 📋 | Falta asociar móvil/número de la persona de contacto para Persona Jurídica | Agregar campo `contacto_telefono` al modelo Cliente (ya existe `nombre_contacto` según BDD; falta el teléfono asociado) |
| 3 | 📋 | Falta campo País — necesario para Facturación Electrónica (FE) | Agregar `pais` (catálogo), obligatorio |
| 4 | 📋 | Cargar catálogo Departamento/Ciudad desde DIVIPOLA (DANE, jun-2026) — se requiere **código de municipio** para DIAN y para reporte a contabilidad | Reemplazar el catálogo actual de Ciudad por el archivo DIVIPOLA adjunto; agregar campo `codigo_municipio_divipola` |
| 7 | 📋 ⚠️ | Renombrar "Celular" → **"Teléfono"**; eliminar "Teléfono fijo" como campo separado — un solo campo que admite fijo o móvil según lo que tenga el cliente | **Conflicto con BDD**: el modelo original (Fase 1) tenía `movil_contacto` y `telefono_fijo` como campos separados. Esto los unifica en un solo campo `telefono`. Ajustar modelo y todas las validaciones asociadas (ítems 8, 9, 13). |
| 13a | 📋 | Selector de país/indicativo para el campo Teléfono (Colombia primero en la lista); el campo inicia con el indicativo, el usuario solo digita el número | Requiere catálogo de indicativos telefónicos por país |
| 13b | 📋 | El teléfono debe aceptar longitudes y numeraciones distintas a 3XX (por teléfonos fijos o extranjeros) | Reemplaza la validación rígida de "empieza con 3XX y N dígitos" — la validación de formato pasa a depender del país seleccionado |
| 14 | 📋 | Agregar campo nuevo: **usuario de WhatsApp** | Nuevo campo `whatsapp_usuario`, relevante para tu integración con ARIA |
| 18 | 📋 | Agregar checkbox "Cliente es Aseguradora" — **solo aplica si tipo de identificación es NIT** | Nuevo campo `es_aseguradora` (booleano), con validación condicional a NIT. Nota: esto es distinto y compatible con el catálogo `Aseguradora` que ya existe en el BDD para motivo de ingreso "Aseguradora" en la OS — hay que decidir si este checkbox convierte automáticamente al cliente en una entrada del catálogo `Aseguradora`, o si son dos conceptos independientes. |

### Validación de dirección (regla nueva, no trivial)
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 6 | 📋 | La dirección debe normalizarse: sin caracteres especiales no autorizados, sin abreviaturas inventadas, sin dobles espacios, y **debe cumplir la nomenclatura oficial DIAN**. El asesor no debe poder guardar una dirección que no cumpla. | Requiere un validador/parser de nomenclatura vial colombiana (DIAN). Evalúa si existe una librería o servicio ya construido para esto en Colombia antes de escribir el parser desde cero — es una regla compleja y con muchos casos de borde (Calle, Carrera, Diagonal, Transversal, Avenida, números, letras, bis, sur/norte, interior/apto). Vale la pena una sesión aparte con el funcional para acotar el alcance exacto de "nomenclatura oficial" antes de estimar esto. |

### Validación de dígito de verificación NIT (resuelve un punto pendiente del BDD)
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 17 | 📋 ⚠️ | **Sí se debe calcular y validar el dígito de verificación del NIT** con el algoritmo estándar de la DIAN — todas las personas con RUT tienen DV aunque no se muestre en factura | **Esto resuelve la "decisión abierta CL012"** que quedó pendiente en la Fase 1 del documento de implementación. Implementar el algoritmo módulo-11 de la DIAN para NIT. |

### Reglas de unicidad — cambio de comportamiento
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 15 | 🐛/🎨 | Al intentar guardar con NIT/CC ya existente, correctamente no permite duplicar, **pero no es perceptible** que el sistema cargó la info del cliente existente | Agregar alerta/toast visible: *"Ya existe un cliente con esta identificación — se cargó su información para edición"*, inmediatamente al digitar el número (no solo al intentar guardar) |
| 16 | 🐛 ⚠️ | Mismo nombre + CC diferente **no permite guardar** — es un bug, RN-CLI-004 del BDD explícitamente permite homónimos con distinto tipo/número de identificación | Corregir: la validación de duplicado debe ser solo sobre (tipo_id, numero_id), nunca sobre razón social/nombre |

### Validación en tiempo real y mensajes de error
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 8 | 🎨 | Número de identificación y Teléfono: al digitar caracteres inválidos o longitud incorrecta, no guarda pero **no muestra error visible** | Mostrar validación inline al perder foco del campo (mismo patrón que Email), o restringir el input a solo dígitos mientras se digita |
| 9 | 🐛 | Teléfono fijo permite guardar letras/caracteres — validación de solo-números no está aplicada | Corregir input mask / validación backend |
| 31 | 🐛 | (Vehículo, pero mismo patrón) Mensaje genérico "No se pudo guardar — revisa los datos e intenta de nuevo" en vez de indicar el campo/error específico | Aplicar mensajes de error específicos por campo en todos los formularios, no solo VIN/motor |

### UX de formulario (confirmaciones y botón guardar)
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 10 | 🎨 | Al cerrar sin cambios, igual pregunta "¿Descartar los cambios sin guardar?" | Solo mostrar el diálogo de confirmación si `formDirty === true` |
| 11 | 🎨 | El botón Guardar no debería habilitarse si solo se hizo una consulta (sin edición) | Deshabilitar Guardar hasta que haya al menos un campo modificado |
| 12 | 🎨 | Botón Cancelar: mismo caso que el ítem 10 — no pedir confirmación si no hubo cambios | Mismo fix que el ítem 10, aplicado al flujo de Cancelar |
| 5 | 📋 | Toda la información debe guardarse en **MAYÚSCULA** — aplica a cualquier formulario del sistema, no solo Cliente | Normalizar a mayúsculas en el backend antes de persistir (no confiar solo en `text-transform: uppercase` de CSS, que es solo visual) |

---

## 2. Módulo Vehículo

### Modelo de datos — cambio de concepto importante
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 38 | 📋 ⚠️ | **El propietario del vehículo NO necesariamente es un Cliente registrado.** El vehículo puede ingresar a nombre de alguien distinto al responsable de pago del presupuesto. Durante el registro: si el propietario existe como cliente, se asocia; si no, se guarda nombre/razón social de la tarjeta de propiedad **sin obligar a crearlo como cliente**. | **Cambio de modelo significativo.** Agregar entidad `Propietario` independiente de `Cliente` (con FK opcional a Cliente cuando coincide). El campo "Propietario" del formulario de Vehículo pasa de ser una relación obligatoria a Cliente, a un campo de texto con autocompletado/búsqueda opcional contra Cliente. |
| 22 | 🐛 | Campo Propietario: la consulta por identificación no funciona | Bug — corregir una vez esté claro el nuevo modelo del ítem 38 (puede que el bug se resuelva solo al implementar el nuevo diseño) |
| 36 | 🐛 | En edición, no se muestra el campo Propietario | Bug de UI — verificar binding del formulario de edición |

### Placa, VIN, motor
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 23 | 📋 | Validar estructura de placa: **3 letras + 3 números** | Agregar regex `^[A-Z]{3}[0-9]{3}$` en frontend y backend |
| 30 | 🐛/📋 | Al digitar una placa ya existente, debe cargar la info del vehículo — mismo patrón que el ítem 15 de Cliente | Aplicar el mismo fix: alerta visible al digitar, no solo al intentar guardar |
| 32 | 📋 ⚠️ | La placa **solo se puede editar si el vehículo no tiene órdenes de servicio asociadas**. Si tiene órdenes y la placa está mal, se debe permitir **inactivar** el vehículo (rol Administrador) — no editar la placa directamente | **Resuelve la "decisión abierta VEH005"** que había quedado pendiente: no es "todo editable" ni "todo bloqueado", es una regla condicional específica. Implementar: `placa` editable solo si `COUNT(ordenes_servicio WHERE vehiculo_id) = 0`; agregar estado `Inactivo` al vehículo con permiso restringido a rol Administrador. |
| 34 | 🐛 | No está validando VIN duplicado | Bug — revisar por qué la regla RN-VEH-002 (ya documentada) no se está aplicando en este ambiente |

### Catálogos relacionados (Marca, Línea, Color, Carrocería, Clase)
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 20 | 📋 | Marca de vehículo debe asociarse a un **Importador** previamente creado | Agregar relación Marca → Importador (catálogo nuevo, no existía en el BDD) |
| 21 | 🐛 | Falta el listado de Líneas asociadas a Marca (parametrización pendiente, no bug de lógica sino de datos) | Cargar catálogo de líneas por marca |
| 25 | 📋 | Al escanear la tarjeta de propiedad (OCR), si Marca/Línea/Carrocería/Clase no existen, el sistema debe **pedir confirmación para crearlas** — el asesor no debe digitarlas manualmente (mitigar errores ortográficos/duplicidad) | Este es el mismo patrón "creación al vuelo con confirmación" que ya existe en el BDD (RN-VEH-006/007), pero ahora aplicado específicamente al flujo OCR — asegúrate que el flujo de escaneo reutilice el mismo servicio de deduplicación, no un camino paralelo |
| 35 | 🐛 | En edición, Marca no muestra "SSANYONG" recién creada, solo "KGM" | Bug — probablemente el selector de Marca en edición no está recargando el catálogo actualizado (caché stale) |

### Campos a eliminar / renombrar / mover
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 24 | 🎨 | Eliminar la consulta a RUNT de este formulario | Quitar integración RUNT del formulario de Vehículo (verificar si se reubica en otro flujo, p. ej. en la OS — ver ítem 47 que sí menciona "Link Consulta Rut" en Órdenes de Servicio) |
| 26 | 🎨 | Transmisión: no es necesario almacenarla | Eliminar campo del modelo (o dejar de exigirlo si ya hay datos históricos) |
| 27 | 📋 | Kilometraje → renombrar a **"Último Kilometraje Registrado"**; no debe mostrarse en creación, solo en edición | Ajustar formulario: ocultar en modo creación, mostrar solo en edición |
| 28 | 📋 | Agregar **fecha de matrícula**, digitada manualmente por el asesor | Ya existía como campo opcional en el BDD (RN-REC-012 la menciona a nivel de Recepción) — confirmar si va en Vehículo, en Recepción, o en ambos, para no duplicar |
| 33 | 🎨 | Campo Año: debe abrir vacío (no con un valor por defecto) para obligar selección | Quitar valor default del selector de año |
| 37 | 📋 | Campo Año: no puede ser superior al año actual | Agregar validación de rango máximo = año en curso |

### Estados del vehículo — concepto nuevo (dos módulos, dos máquinas de estado distintas)
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 29 | 📋 ⚠️ | El vehículo tiene **dos conjuntos de estados independientes** según el módulo: en **Ventas** → DISPONIBLE, SEPARADO, BLOQUEADO, FACTURADO, ENTREGADO; en **Posventa** (CTI) → ACTIVO, INACTIVO | Esto reemplaza la idea simple de "estado Activo al crear" del BDD original. Si Ventas y Posventa son sistemas/módulos distintos, define si es el mismo campo `estado` con dos catálogos según contexto, o dos campos separados (`estado_ventas`, `estado_posventa`) — para CTI (posventa) probablemente solo necesitas ACTIVO/INACTIVO, pero el modelo de datos debe dejar espacio para que Ventas escriba su propio estado sin colisionar. |

---

## 3. Módulo Citas (nuevo — no existía en el BDD)

> Este módulo **no está documentado en absoluto** en `CTI_Implementacion_Escenarios.md` — el mensaje del 14/08 12:35 dice *"ya quedaron los escenarios creados"*, lo que sugiere que existe un Excel/documento BDD de Citas aparte que aún no has recibido o incorporado. Vale la pena solicitarlo antes de codificar esta sección a ciegas.

| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 39 | 📋 | Dashboard de Citas debe mostrar: Placa, Vehículo, Nombre del cliente | Agregar estas 3 columnas a la vista de dashboard |
| 40 | 🐛 | Permite agendar más de una cita en el mismo horario | Bug de integridad — agregar validación de solapamiento de horario por [recurso/bahía/asesor — confirmar cuál es la unidad de exclusividad] |
| 41 | 📋 | Las citas solo se pueden crear en franjas de **20 min** (parametrizable) | Agregar configuración `duracion_franja_minutos` (default 20) y validar que la hora de cita caiga en un múltiplo de la franja |
| 42 | 📋 | Dashboard general: por ahora mostrar solo **Órdenes y Citas de hoy y mañana** | Acotar el resumen del dashboard a esos dos rangos |
| — | 📋 | Detalle de Citas del día por estado: Agendada, Confirmada, Atendida, Cancelada, No asistió | Máquina de estados de Cita — nueva, documentar sus transiciones cuando llegue el detalle funcional |
| — | 📋 | Detalle de Órdenes por estado — **pendiente que Yasmin confirme los estados** al revisar ese módulo | No implementar todavía; esperar confirmación (nota: los estados de OS sí llegaron después, ver ítem 49 más abajo — probablemente esta lista ya está resuelta) |
| 43 | 📋 | Desde una cita agendada, debe existir un acceso directo para **crear la Orden de Servicio** | Agregar botón/acción en el detalle de cita que precargue datos (vehículo/cliente) en el formulario de creación de OS |

---

## 4. Módulo Órdenes de Servicio — cambios estructurales importantes

> ⚠️ **Esta sección tiene el conflicto más grande con el BDD ya documentado.** Léela completa antes de tocar la Fase 3 (Recepción) de `CTI_Implementacion_Escenarios.md`.

### Nombre
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 44 | 🎨 | El nombre correcto es **"Órdenes de Servicio"**, no "Órdenes de Trabajo" | Ojo: en el BDD, "Orden de Trabajo" es un **documento PDF específico** que se genera en la Fase 9 (Planificación de Reparación, RN-PLA-014/016) — es un concepto distinto y sí conserva ese nombre. Lo que hay que renombrar es únicamente la entidad principal del proceso (la OS), no el documento de planificación. |

### ⚠️ Conflicto — orden y secuencia del formulario de Recepción/OS
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 45, 47 | ⚠️ | El orden real de diligenciamiento es: **(1) Motivo de ingreso → (2) Vehículo → (3) SOAT/Tecnomecánica/Kilometraje → (4) Cliente → (5) Síntomas y operaciones**. | **Esto contradice directamente RN-REC-002/005 del BDD**, que establecían que la recepción *inicia con la consulta del Cliente*, y luego continúa con el Vehículo. La secuencia real es la inversa: primero se define el motivo, luego el vehículo, y el cliente se resuelve casi al final. Esto no es un detalle de UI — cambia el flujo de pantallas y probablemente el orden en que se disparan las validaciones y las llamadas a servicio. **Decisión requerida antes de implementar la Fase 3**: usar este orden (45/47) como la versión vigente y marcar como obsoleto el orden narrado en el BDD original. |

### Motivo de Ingreso — tercer valor no documentado
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 47 | ⚠️ | Motivo de Ingreso tiene **3 valores**: Mantenimiento, Aseguradora, **Retoma** (el BDD, RN-REC-025, solo documentaba Mantenimiento y Aseguradora) | Agregar "Retoma" al catálogo `MotivoIngreso`. Para Retoma, el cliente **siempre es CCV** (la concesionaria) — validar con el funcional si esto implica reglas de obligatoriedad distintas (sin síntomas/operaciones del cliente final, por ejemplo, ya que es un vehículo propio) |
| 47 | 📋 | Mantenimiento se subdivide en: Preventivo, Correctivo, **Latonería y Pintura** | El BDD (RN-REC-026) mencionaba "tipo de mantenimiento" sin especificar el catálogo — ahora está confirmado: Preventivo / Correctivo / Latonería y Pintura |

### Vehículo dentro de la OS
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 47 | 📋 | Si el vehículo ya existe, mostrar de solo-consulta: Placa, Marca, Línea-Año Modelo, Color, VIN (bloqueados para editar) | Vista de resumen read-only dentro del formulario de OS |
| 47 | 📋 | Si no existe, botón para crear vehículo **desde la OS** (carga el formulario de creación) y al guardar, precarga esos mismos campos en la OS | Modal/flujo embebido de creación de vehículo dentro de la OS |
| 47 | 📋 | "Link Consulta Rut" dentro de la OS | Confirma que la consulta RUNT se mueve del formulario de Vehículo (ítem 24) hacia acá |

### Cliente dentro de la OS — depende del Motivo de Ingreso
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 47 | 📋 | Precargar el nombre de quien agendó la cita; permitir consulta por nombre o identificación; si existe, mostrar datos básicos y permitir actualizar; si no existe, botón para crear desde la OS | Mismo patrón embebido que el de Vehículo |
| 47 | ⚠️ | **Estructura de cliente(s) condicionada al Motivo de Ingreso**: <br>• Mantenimiento → 1 Cliente (Natural o Jurídica) <br>• Aseguradora → Cliente Aseguradora (crear/consultar) + Perito + N° Siniestro + N° Póliza + **además** Cliente Persona Natural o Jurídica <br>• Retoma → Cliente fijo = CCV | Esto es más granular que RN-REC-027 del BDD, que agrupaba todos los datos de aseguradora en la OS directamente. Ahora el modelo debe soportar **dos relaciones de cliente simultáneas** en el caso Aseguradora (la aseguradora como responsable + el dueño real del vehículo) — revisa cómo esto conecta con Responsables de Pago del Presupuesto (Fase 6), porque probablemente la Aseguradora y el cliente final son responsables de pago distintos para distintos conceptos. |

### Otros ajustes de la OS
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 46 | 🎨 ⚠️ | No mostrar el campo "Técnico asignado" en este formulario | Consistente con el BDD: la asignación de técnico es la Fase 5.3 (Asignación de Técnico Responsable), un paso posterior a la Recepción — confirma que no debe aparecer en este formulario, solo más adelante en el flujo |
| 47 | 📋 | Agregar campo **"Operaciones sugeridas"**, distinto de "Síntomas y Operaciones Solicitadas" | Campo nuevo — aclarar con funcional si "sugeridas" las genera el sistema (ej. desde diagnósticos previos del vehículo) o las digita el asesor |
| 48 | 🐛 | Síntomas y Operaciones están quedando en minúscula | Aplicar la regla general del ítem 5 (mayúsculas) — probablemente el mismo fix backend cubre este caso |

### Máquina de estados de la OS — simplificada respecto al BDD
| # | Tipo | Hallazgo | Acción |
|---|---|---|---|
| 49 | ⚠️ | Estados confirmados: **Abierta → Diagnóstico → Presupuesto y Aprobación → Reparación → Control de Calidad → Lista para Entrega → Entregada → Cerrada** | Comparado con la tabla de 12 estados del BDD (sección 14 del documento de implementación), esta versión **fusiona** "Pendiente Aprobación" y "Aprobada/Rechazada" en un solo estado **"Presupuesto y Aprobación"**, y **no menciona** "Pendiente Repuestos" ni "Cancelada" explícitamente. Antes de tocar la máquina de estados: confirmar con Yasmin si Pendiente Repuestos/Cancelada siguen existiendo como sub-estados o transiciones internas dentro de Reparación/Abierta, o si efectivamente se simplifican fuera del modelo. |

---

## 5. Resumen de conflictos que requieren decisión antes de codificar

Estos son los puntos donde el hallazgo de QA **contradice** algo ya definido en `CTI_Implementacion_Escenarios.md` — no son bugs, son cambios de alcance que hay que confirmar con Yasmin/funcional y luego actualizar el documento base:

1. **Orden del flujo de Recepción** (ítems 45, 47) — Motivo → Vehículo → SOAT/KM → Cliente → Síntomas, en vez de Cliente → Vehículo → Recepción.
2. **Tercer motivo de ingreso "Retoma"** (ítem 47) — no existía en RN-REC-025.
3. **Doble cliente en caso Aseguradora** (ítem 47) — Aseguradora + Cliente final simultáneos, no solo los datos del siniestro colgados de un único cliente.
4. **Máquina de estados de OS simplificada** (ítem 49) — 8 estados nombrados vs. los 12 de la tabla original.
5. **Teléfono unificado** (ítem 7) — reemplaza los campos separados `movil_contacto`/`telefono_fijo` del modelo de Cliente.
6. **Propietario de Vehículo ≠ Cliente** (ítem 38) — cambia el modelo de datos de Vehículo de forma no trivial.
7. **Módulo Citas** — no documentado en el BDD que tienes; se menciona un set de escenarios ya creado que falta incorporar.

**Recomendación:** antes de implementar Recepción/OS (Fase 3) o Cliente (Fase 1), resuelve estos 7 puntos con Yasmin y actualiza `CTI_Implementacion_Escenarios.md` como v3 — de lo contrario el CLI va a implementar sobre una base que ya sabes que está desactualizada.
