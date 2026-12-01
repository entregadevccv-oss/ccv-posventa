# Pit Stop IA

> Sistema de gestión inteligente para talleres automotrices que combina FastAPI, agentes de IA (Claude + MiniMax) y automatización vía n8n y WhatsApp.

**Cliente**: Compañía Colombiana de Vehículos  
**Estado**: ![estado](https://img.shields.io/badge/estado-desarrollo-yellow)

---

## Stack técnico

| Capa | Tecnología |
|------|-----------|
| Lenguaje | Python 3.11+ |
| Framework API | FastAPI |
| ORM | SQLAlchemy 2.0 (async) |
| Migraciones | Alembic |
| Validación | Pydantic v2 |
| Auth | JWT + bcrypt |

```
[PROJECT_NAME]/
├── TECHNICAL_DEBT.md       ← registro de deuda técnica activa
├── scaffold.py             ← crea proyectos nuevos desde esta plantilla
│
├── src/
│   ├── core/               ← config, database, security (JWT + bcrypt)
│   ├── models/             ← SQLAlchemy models + mixins (UUID, timestamps, soft-delete)
│   ├── schemas/            ← Pydantic schemas (envelope, paginación, errores)
│   ├── api/                ← FastAPI router, dependencies, endpoints
│   ├── services/           ← capa de lógica de negocio (CRUD genérico)
│   ├── middleware/          ← logging, CORS, etc.
│   ├── main.py             ← entry point FastAPI (app factory)
│   └── module_template.py  ← template base para nuevos módulos de dominio
│
├── alembic/                ← migraciones de base de datos
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│
├── tests/
│   ├── unit/               ← tests en aislamiento
│   ├── integration/        ← tests con infraestructura real
│   └── conftest.py         ← fixtures compartidos (DB, async)
│
├── config/
│   └── .env.example        ← variables de entorno requeridas
│
├── docs/
│   ├── comment-conventions.md
│   ├── decisions/          ← ADRs
│   ├── runbooks/
│   └── diagrams/
│
```

---

## Setup rápido

```bash
# 1. Setup del entorno
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# 2. Variables de entorno
cp config/.env.example .env
# Editar .env con tus credenciales (DB, SECRET_KEY, etc.)

# 3. Verificar entorno
python scripts/health_check.py

# 4. Migraciones BD
alembic upgrade head

# 5. Correr API
python -m uvicorn src.main:app --reload

# 6. Tests
pytest tests/ -v --cov=src

```

---

## Decisiones clave

<!-- Resumen ejecutivo — el detalle está en docs/decisions/ -->

---

## Estado de salud del proyecto

```bash
python scripts/health_check.py   # entorno
python scripts/debt_report.py    # deuda técnica
pytest tests/ --cov=src          # cobertura
ruff check src/                  # linting
alembic current                  # migraciones BD
```

---

*Proyecto generado con plantilla Fenova*