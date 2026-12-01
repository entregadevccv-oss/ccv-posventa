"""
scripts/importar_catalogo_repuestos_mo.py

WHY: Carga y normaliza las hojas REPUESTOS y MANO DE OBRA de
     `docs/BD MANO DE OBRA_REPUESTOS_Draft_Yas_01072026.xlsx` en la tabla
     catalogo_items (docs/INSTRUCCION_MODULO_PAQUETES_SERVICIO.md, §2.5/§9.1).

     Como scripts/seed_data.py, usa sqlite3 directo contra taller.db —
     script de dev, no es el camino de carga en producción (PostgreSQL).

Normalización aplicada:
  - precio: texto con separador de miles ("53,000.00") -> Decimal; nulos o
    no parseables -> precio_invalido=True (bloquea uso en paquetes).
  - Afecta IVA: recorta espacios ("SI ") -> boolean; nulo -> False (1 caso
    en REPUESTOS, documentado, no bloqueante).
  - codigo_proveedor: recorta espacios; enteros guardados como float -> str
    sin decimales.
  - tipo: MANO DE OBRA -> mano_de_obra; REPUESTOS -> consumible si la
    descripción empieza con "ACEITE" (heurística — no hay flag de origen
    en la fuente; verificado manualmente: 22 ítems, todos aceites/lubricantes
    genuinos, sin falsos positivos), si no -> repuesto.
  - unidad: se deriva del tipo asignado (repuesto=UND, consumible=L,
    mano_de_obra=HRS), no se copia la columna "Unidad de Medida" de origen
    porque tiene ruido de captura (12 filas "LT."/"CUART" que en realidad
    son amortiguadores, no consumibles).
  - categoria_mo (solo mano_de_obra): la fuente NO trae columna de
    especialidad — heurística de palabras clave sobre la descripción
    (pedido explícito del usuario: mano de obra dividida en mecánica,
    latonería y pintura, eléctrica, porque el costo/hora difiere entre
    ellas). Calibrada contra las 11.350 filas reales: 8.331 mecánica
    (73%), 1.468 eléctrica (13%), 1.452 latonería y pintura (13%), 99
    casos ambiguos (ambos juegos de palabras clave presentes — todos por
    "CABLE(ADO)" + ubicación como "PUERTA"/"CAPÓ"/"TECHO" — se resuelven
    como eléctrica porque el cableado es la acción real, la ubicación es
    secundaria). No verificado caso por caso (inviable a este volumen);
    queda como mejor esfuerzo, corregible manualmente después.

Uso:
  python scripts/importar_catalogo_repuestos_mo.py          # solo si la tabla esta vacia
  python scripts/importar_catalogo_repuestos_mo.py --force  # re-crear todo
"""

from __future__ import annotations

import argparse
import sqlite3
import uuid
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

import openpyxl

DB_PATH = Path(__file__).parent.parent / "taller.db"
XLSX_PATH = (
    Path(__file__).parent.parent / "docs" / "BD MANO DE OBRA_REPUESTOS_Draft_Yas_01072026.xlsx"
)

COL_DESCRIPCION = 5
COL_CODIGO_PROVEEDOR = 6
COL_HORAS = 10  # nac_ucmp, solo hoja MANO DE OBRA
COL_AFECTA_IVA = 14
COL_PRECIO = 22

# WHY: calibrado por frecuencia de palabras contra las 11.350 descripciones
# reales antes de fijar la lista (ver informe del módulo, Etapa "mano de
# obra por especialidad").
ELECTRICA_KW = [
    "SENSOR", "CABLEADO", "CABLE", "INTERRUPTOR", "LÁMPARA", "LAMPARA", "ELÉCTRIC", "ELECTRIC",
    "BATERÍA", "BATERIA", "ALTERNADOR", "FARO", "AIRBAG", "FUSIBLE", "ARNÉS", "ARNES", "MÓDULO",
    "MODULO", "BUJÍA", "BUJIA", "BOCINA", "RADIO", "COMPUTADOR", "ARRANQUE", "STOP", "ALARMA",
    "DIRECCIONAL", "BOMBILLO",
]
LATONERIA_KW = [
    "PINTAR", "PINTURA", "CARROCER", "CAPÓ", "CAPO", "PARACHOQUES", "MOLDURA", "FASCIA", "TECHO",
    "GUARDAFANGO", "VIDRIO", "ESPEJO", "GUARNICIÓN", "GUARNICION", "PUERTA",
]


def clasificar_categoria_mo(descripcion: str) -> str:
    """WHY: caso ambiguo (ambos juegos de palabras presentes) -> electrica,
    ver justificación en el docstring del módulo."""
    d = descripcion.upper()
    es_elec = any(k in d for k in ELECTRICA_KW)
    es_lat = any(k in d for k in LATONERIA_KW)
    if es_elec:
        return "electrica"
    if es_lat:
        return "latoneria_y_pintura"
    return "mecanica"


def get_uuid() -> str:
    # WHY: hex (sin guiones) para compatibilidad con SQLAlchemy UUID(as_uuid=True) en SQLite
    return uuid.uuid4().hex


def normalizar_precio(valor: object) -> tuple[Decimal, bool]:
    """Retorna (precio, precio_invalido)."""
    if valor is None:
        return Decimal("0"), True
    if isinstance(valor, (int, float)):
        return Decimal(str(valor)), False
    if isinstance(valor, str):
        limpio = valor.strip().replace(",", "")
        try:
            return Decimal(limpio), False
        except InvalidOperation:
            return Decimal("0"), True
    return Decimal("0"), True


def normalizar_afecta_iva(valor: object) -> bool:
    if valor is None:
        return False
    return str(valor).strip().upper() == "SI"


def normalizar_codigo(valor: object) -> str | None:
    if valor is None:
        return None
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    texto = str(valor).strip()
    return texto or None


def es_consumible(descripcion: str) -> bool:
    return descripcion.strip().upper().startswith("ACEITE")


def cargar_repuestos(ws) -> list[tuple]:
    filas = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        descripcion = (row[COL_DESCRIPCION] or "").strip()
        if not descripcion:
            continue
        precio, invalido = normalizar_precio(row[COL_PRECIO])
        tipo = "consumible" if es_consumible(descripcion) else "repuesto"
        unidad = "L" if tipo == "consumible" else "UND"
        filas.append((
            get_uuid(), tipo, normalizar_codigo(row[COL_CODIGO_PROVEEDOR]), descripcion, unidad,
            None, None, str(precio), int(normalizar_afecta_iva(row[COL_AFECTA_IVA])), int(invalido),
        ))
    return filas


def cargar_mano_obra(ws) -> list[tuple]:
    filas = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        descripcion = (row[COL_DESCRIPCION] or "").strip()
        if not descripcion:
            continue
        precio, invalido = normalizar_precio(row[COL_PRECIO])
        horas = row[COL_HORAS]
        categoria_mo = clasificar_categoria_mo(descripcion)
        filas.append((
            get_uuid(), "mano_de_obra", normalizar_codigo(row[COL_CODIGO_PROVEEDOR]), descripcion, "HRS",
            str(horas) if horas is not None else None, categoria_mo, str(precio),
            int(normalizar_afecta_iva(row[COL_AFECTA_IVA])), int(invalido),
        ))
    return filas


def main(force: bool) -> None:
    if not XLSX_PATH.exists():
        raise SystemExit(f"No se encontró el archivo fuente: {XLSX_PATH}")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    existentes = cursor.execute("SELECT COUNT(*) FROM catalogo_items").fetchone()[0]
    if existentes > 0 and not force:
        print(f"catalogo_items ya tiene {existentes} filas — use --force para re-crear")
        conn.close()
        return

    if force:
        cursor.execute("DELETE FROM catalogo_items")

    print(f"Leyendo {XLSX_PATH.name} ...")
    wb = openpyxl.load_workbook(XLSX_PATH, data_only=True, read_only=True)
    filas_repuestos = cargar_repuestos(wb["REPUESTOS"])
    filas_mo = cargar_mano_obra(wb["MANO DE OBRA "])
    wb.close()

    ahora = "CURRENT_TIMESTAMP"
    todas = filas_repuestos + filas_mo
    cursor.executemany(
        f"""INSERT INTO catalogo_items
            (id, tipo, codigo_proveedor, descripcion, unidad, horas, categoria_mo, precio_unitario,
             afecta_iva, precio_invalido, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, {ahora}, {ahora})""",
        todas,
    )
    conn.commit()

    invalidos = sum(1 for f in todas if f[9] == 1)
    consumibles = sum(1 for f in filas_repuestos if f[1] == "consumible")
    print(f"Importados {len(filas_repuestos)} repuestos ({consumibles} consumibles) "
          f"+ {len(filas_mo)} operaciones de mano de obra")
    print(f"Ítems con precio_invalido (requieren corrección antes de usarse en paquetes): {invalidos}")

    distribucion = Counter(f[6] for f in filas_mo)
    print("Distribución de mano de obra por categoría (heurística, ver docstring):")
    for categoria in ("mecanica", "latoneria_y_pintura", "electrica"):
        n = distribucion.get(categoria, 0)
        pct = (n / len(filas_mo) * 100) if filas_mo else 0
        print(f"  {categoria}: {n} ({pct:.1f}%)")

    conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Re-crear todo el catálogo")
    args = parser.parse_args()
    main(force=args.force)
