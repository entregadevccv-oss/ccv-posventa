"""
scripts/importar_modelos_vehiculo.py

WHY: Puebla vehiculo_modelos_paquete a partir de los bloques por modelo del
     archivo de referencia `docs/ACEITE 2025 Andres JUNIO2026.xlsx` (hojas
     "2025" y "CARROS ANTERIORES"). litros_aceite_default se deriva de la
     fila ACEITE de cada bloque: TOTAL / PVP.

     Layout inconsistente entre hojas (verificado manualmente): en "2025"
     el bloque derecho arranca en la columna índice 6; en "CARROS
     ANTERIORES" arranca en la columna índice 7 (una columna en blanco
     extra). Se maneja con right_base por hoja, no autodetectado.

     Duplicados entre hojas (ej. "TIVOLI Y XLV" aparece en ambas con el
     mismo default de litros pero distinto código de filtro/aceite) se
     mantienen como registros separados — decisión confirmada con el
     usuario, no se hace dedupe por nombre.

     motor queda NULL — el archivo de referencia no trae cilindraje/motor
     explícito en ningún bloque (confirmado con el usuario).

Uso:
  python scripts/importar_modelos_vehiculo.py          # solo si la tabla esta vacia
  python scripts/importar_modelos_vehiculo.py --force  # re-crear todo
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import uuid
from pathlib import Path

import openpyxl

DB_PATH = Path(__file__).parent.parent / "taller.db"
XLSX_PATH = Path(__file__).parent.parent / "docs" / "ACEITE 2025 Andres JUNIO2026.xlsx"

LABELS = {
    "M.O.", "Filtro Aceite", "Filtro Aire", "ACEITE", "TRAMPA",
    "FILTRO COMBUSTIBLE", "PVP", "IVA", "TOTAL",
}

HOJAS = [("2025", 6), ("CARROS ANTERIORES", 7)]  # (nombre_hoja, right_base)


def get_uuid() -> str:
    return uuid.uuid4().hex


def normalizar_nombre(nombre: str) -> str:
    return re.sub(r"\s+", " ", nombre.strip())


def inferir_combustible(nombre: str) -> str | None:
    n = nombre.upper()
    if "GASOLINA" in n or "GSL" in n:
        return "GSL"
    if "DIESEL" in n or "DSL" in n:
        return "DSL"
    return None


def procesar_hoja(ws, right_base: int) -> list[tuple[str, float, str | None]]:
    resultados: list[tuple[str, float, str | None]] = []
    left_model: str | None = None
    right_model: str | None = None

    for row in ws.iter_rows(min_row=1, max_row=200, values_only=True):
        col_a = row[0].strip() if isinstance(row[0], str) else row[0]
        col_r = row[right_base].strip() if isinstance(row[right_base], str) else row[right_base]

        if col_a and col_a not in LABELS:
            left_model = col_a
        if col_r and col_r not in LABELS:
            right_model = col_r

        if col_a == "ACEITE" and left_model:
            pvp, total = row[2], row[4]
            if pvp:
                resultados.append((
                    normalizar_nombre(left_model), round(total / pvp, 2),
                    inferir_combustible(left_model),
                ))
        if col_r == "ACEITE" and right_model:
            pvp, total = row[right_base + 2], row[right_base + 4]
            if pvp:
                resultados.append((
                    normalizar_nombre(right_model), round(total / pvp, 2),
                    inferir_combustible(right_model),
                ))
    return resultados


def main(force: bool) -> None:
    if not XLSX_PATH.exists():
        raise SystemExit(f"No se encontró el archivo fuente: {XLSX_PATH}")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    existentes = cursor.execute("SELECT COUNT(*) FROM vehiculo_modelos_paquete").fetchone()[0]
    if existentes > 0 and not force:
        print(f"vehiculo_modelos_paquete ya tiene {existentes} filas — use --force para re-crear")
        conn.close()
        return

    if force:
        cursor.execute("DELETE FROM vehiculo_modelos_paquete")

    print(f"Leyendo {XLSX_PATH.name} ...")
    wb = openpyxl.load_workbook(XLSX_PATH, data_only=True)
    modelos: list[tuple[str, float, str | None]] = []
    for nombre_hoja, right_base in HOJAS:
        modelos.extend(procesar_hoja(wb[nombre_hoja], right_base))
    wb.close()

    ahora = "CURRENT_TIMESTAMP"
    filas = [
        (get_uuid(), nombre, None, combustible, litros)
        for nombre, litros, combustible in modelos
    ]
    cursor.executemany(
        f"""INSERT INTO vehiculo_modelos_paquete
            (id, nombre, motor, combustible, litros_aceite_default, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, {ahora}, {ahora})""",
        filas,
    )
    conn.commit()

    print(f"Importados {len(filas)} modelos de vehículo (duplicados entre hojas conservados "
          f"como registros separados)")
    conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Re-crear todos los modelos")
    args = parser.parse_args()
    main(force=args.force)
