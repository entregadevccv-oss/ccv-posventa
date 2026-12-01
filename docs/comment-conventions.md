# Convención de comentarios — Referencia completa

> Esta convención define qué comentarios se escriben en el código y para qué.
> Los comentarios `WHY/NOTE/HACK` son nodos en el knowledge graph del proyecto.

---

## Las 3 etiquetas

```python
# WHY: decisión de diseño — por qué existe esto así y no de otra manera
#      Cuándo: antes de una función/clase/constante cuya existencia o forma
#      no sea obvia. Si alguien podría preguntar "¿por qué así?", escríbela.

# NOTE: contexto operacional — algo que hay que saber para usar esto correctamente
#       Cuándo: orden de ejecución, precondiciones, efectos secundarios,
#       dependencias implícitas entre módulos, advertencias de uso.

# HACK: deuda técnica consciente — solución no ideal con motivo documentado
#       Cuándo: workarounds, limitaciones de APIs externas, soluciones temporales.
#       SIEMPRE incluir: qué es el workaround, por qué, y cuándo removerse.
```

---

## Reglas de escritura

| ✓ Bien | ✗ Mal |
|--------|-------|
| `# WHY: VWAP porque en activos ilíquidos el precio de cierre tiene spread artificial` | `# Usamos VWAP` |
| `# NOTE: llamar después de init_connection() — falla silenciosamente si no` | `# Llamar después de init` |
| `# HACK: Binance retorna timestamps en ms no en s — remover con SDK v3+` | `# Fix de timestamp` |
| `# HACK: retry manual porque SDK no expone backoff (issue #234, SDK v2.1)` | `# TODO: mejorar esto` |

**Regla de oro**: si el comentario dice **qué** hace el código → es redundante.
Solo escribe si dice **por qué** o **qué no es obvio**.

---

## Formato de HACK (obligatorio)

```python
# HACK: [qué es el workaround]
#       Motivo: [por qué se hace así]
#       Remover cuando: [condición concreta — versión, feature, fecha]
#       Issue/ADR: [referencia si existe]
```

Ejemplo:
```python
# HACK: parseo manual del response porque la API retorna JSON malformado
#       Motivo: el proveedor tiene un bug en su serialización (reportado)
#       Remover cuando: proveedor libere v2.3 o se cambie de proveedor
#       Issue: github.com/org/repo/issues/89
df["ts"] = df["ts"] / 1000
```

---

## Dónde van

```python
# WHY: va ANTES de la clase/función que justifica ────────────────────────
# WHY: Separamos ingesta de transformación para escalar cada etapa
#      independientemente y permitir reintentos por etapa.
class DataIngester:
    ...

def transform(df):
    df["ts"] = pd.to_datetime(df["ts"], unit="ms")  # NOTE: Binance usa ms

    # HACK: retry manual porque el SDK no expone backoff configurable (v2.1)
    #       Remover cuando: actualizar a SDK v3
    for attempt in range(3):
        ...
```

---

## Checklist antes de commit

- [ ] ¿Tomé alguna decisión de diseño no obvia? → `# WHY:`
- [ ] ¿Hay algo que el próximo developer necesita saber para no romper esto? → `# NOTE:`
- [ ] ¿Dejé algo temporal o no ideal? → `# HACK:` con condición de remoción
- [ ] ¿Se necesita un ADR? → `/new-adr`
