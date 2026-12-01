# Runbook: [Nombre del proceso]

**Última actualización**: YYYY-MM-DD
**Owner**: Leonardo Ura — Fenova Consulting
**Tiempo estimado**: [X minutos]

---

## ¿Cuándo usar este runbook?

[Descripción del escenario que requiere este procedimiento]

## Pre-requisitos

- [ ] Acceso a [sistema/credenciales]
- [ ] Variables de entorno configuradas: `ENV`, `DATABASE_URL`...
- [ ] [Otra precondición]

## Pasos

### 1. [Paso 1]

```bash
[comando]
```

**Resultado esperado**: [qué deberías ver]
**Si falla**: [qué hacer]

### 2. [Paso 2]

```bash
[comando]
```

### 3. Verificación final

```bash
python scripts/health_check.py
```

## Rollback

Si algo salió mal:
```bash
[comando de rollback]
```

## Escalación

Si el problema persiste después del rollback → [contacto / canal]
