"""
scripts/debt_report.py

WHY: Genera un reporte de deuda técnica escaneando el código fuente.
     Hace visible la deuda acumulada para que pueda priorizarse conscientemente.
     Corre sin dependencias externas — solo stdlib.

Uso:
    python scripts/debt_report.py
    python scripts/debt_report.py --critical     # solo HACKs críticos
    python scripts/debt_report.py --json         # output en JSON
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field, asdict
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
SCAN_DIRS = [PROJECT_ROOT / "src", PROJECT_ROOT / "scripts"]

# Patrones que indican deuda técnica
DEBT_PATTERNS = {
    "HACK":  r"#\s*HACK\s*:(.*)",
    "TODO":  r"#\s*TODO\s*:(.*)",
    "FIXME": r"#\s*FIXME\s*:(.*)",
    "XXX":   r"#\s*XXX\s*:(.*)",
}

# Señales de deuda no documentada
IMPLICIT_DEBT_PATTERNS = {
    "noqa":         r"#\s*noqa",
    "type_ignore":  r"#\s*type:\s*ignore",
    "bare_except":  r"except\s*Exception\s*:\s*pass",
    "magic_number": r"(?<!\w)(?<!#)\b(?:[2-9]\d{2,}|[1-9]\d{3,})\b(?!\s*[=:#])",
}

PRIORITY_KEYWORDS = {
    "critical": ["seguridad", "security", "credencial", "prod", "crítico", "critical",
                 "correctitud", "data loss", "corrupción"],
    "high": ["performance", "memoria", "memory", "leak", "race condition",
             "concurrencia", "importante"],
}


@dataclass
class DebtItem:
    file: str
    line: int
    type: str
    description: str
    priority: str = "low"
    has_removal_condition: bool = False


@dataclass
class DebtReport:
    date: str = field(default_factory=lambda: date.today().isoformat())
    total: int = 0
    by_type: dict[str, int] = field(default_factory=dict)
    by_priority: dict[str, int] = field(default_factory=dict)
    items: list[DebtItem] = field(default_factory=list)


def detect_priority(description: str) -> str:
    desc_lower = description.lower()
    for kw in PRIORITY_KEYWORDS["critical"]:
        if kw in desc_lower:
            return "critical"
    for kw in PRIORITY_KEYWORDS["high"]:
        if kw in desc_lower:
            return "high"
    return "low"


def has_removal_condition(description: str) -> bool:
    indicators = ["remover cuando", "remove when", "cuando:", "until:", "hasta que",
                  "issue:", "adr-", "v", "version", "sdk v"]
    return any(ind in description.lower() for ind in indicators)


def scan_file(filepath: Path) -> list[DebtItem]:
    items = []
    try:
        lines = filepath.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, PermissionError):
        return items

    relative = str(filepath.relative_to(PROJECT_ROOT))

    for i, line in enumerate(lines, start=1):
        # Patrones documentados (HACK, TODO, FIXME, XXX)
        for debt_type, pattern in DEBT_PATTERNS.items():
            match = re.search(pattern, line, re.IGNORECASE)
            if match:
                description = match.group(1).strip()
                priority = detect_priority(description)
                # HACK sin condición de remoción sube de prioridad
                if debt_type == "HACK" and not has_removal_condition(description):
                    if priority == "low":
                        priority = "high"
                items.append(DebtItem(
                    file=relative,
                    line=i,
                    type=debt_type,
                    description=description or "(sin descripción)",
                    priority=priority,
                    has_removal_condition=has_removal_condition(description),
                ))

        # Patrones implícitos
        for debt_type, pattern in IMPLICIT_DEBT_PATTERNS.items():
            if debt_type == "magic_number":
                continue  # muy ruidoso — desactivado por default
            match = re.search(pattern, line, re.IGNORECASE)
            if match and "# WHY:" not in line and "# HACK:" not in line:
                items.append(DebtItem(
                    file=relative,
                    line=i,
                    type=f"implicit:{debt_type}",
                    description=line.strip()[:80],
                    priority="low",
                    has_removal_condition=False,
                ))

    return items


def build_report(critical_only: bool = False) -> DebtReport:
    report = DebtReport()
    all_items: list[DebtItem] = []

    for scan_dir in SCAN_DIRS:
        if not scan_dir.exists():
            continue
        for filepath in sorted(scan_dir.rglob("*.py")):
            all_items.extend(scan_file(filepath))

    if critical_only:
        all_items = [i for i in all_items if i.priority == "critical"]

    # Ordenar: critical → high → low, luego por archivo
    priority_order = {"critical": 0, "high": 1, "low": 2}
    all_items.sort(key=lambda x: (priority_order.get(x.priority, 3), x.file, x.line))

    report.items = all_items
    report.total = len(all_items)
    report.by_type = {}
    report.by_priority = {"critical": 0, "high": 0, "low": 0}

    for item in all_items:
        report.by_type[item.type] = report.by_type.get(item.type, 0) + 1
        report.by_priority[item.priority] = report.by_priority.get(item.priority, 0) + 1

    return report


def print_report(report: DebtReport, verbose: bool = True) -> None:
    sep = "═" * 60

    print(f"\n{sep}")
    print(f"  Reporte de Deuda Técnica — {report.date}")
    print(f"{sep}\n")

    if report.total == 0:
        print("  ✓ Sin deuda técnica detectada\n")
        return

    # Resumen
    crit = report.by_priority.get("critical", 0)
    high = report.by_priority.get("high", 0)
    low  = report.by_priority.get("low", 0)

    print(f"  Total: {report.total} items\n")
    if crit: print(f"  🔴 CRITICAL : {crit}")
    if high: print(f"  🟡 HIGH     : {high}")
    if low:  print(f"  🔵 LOW      : {low}")
    print()

    if report.by_type:
        print("  Por tipo:")
        for t, n in sorted(report.by_type.items(), key=lambda x: -x[1]):
            print(f"    {t:<20} {n}")
        print()

    if not verbose:
        return

    # Detalle por prioridad
    for priority in ["critical", "high", "low"]:
        items = [i for i in report.items if i.priority == priority]
        if not items:
            continue

        icons = {"critical": "🔴", "high": "🟡", "low": "🔵"}
        print(f"  {icons[priority]} {priority.upper()} ({len(items)} items)")
        print(f"  {'─' * 56}")

        for item in items:
            removal = "✓ tiene condición" if item.has_removal_condition else "⚠ sin condición de remoción"
            print(f"  [{item.type}] {item.file}:{item.line}")
            print(f"    {item.description[:70]}")
            if item.type == "HACK":
                print(f"    → {removal}")
            print()

    # Recomendación
    print(f"  {'─' * 56}")
    if crit > 0:
        print(f"  ⚡ Acción inmediata: {crit} CRITICAL — resolver este sprint")
    if high > 0:
        print(f"  📋 Planificar: {high} HIGH — próximo sprint")
    if report.total > 10:
        print(f"  ⚠  {report.total} items totales — considerar sprint de reducción de deuda")
    hacks_sin_condicion = sum(
        1 for i in report.items
        if i.type == "HACK" and not i.has_removal_condition
    )
    if hacks_sin_condicion > 0:
        print(f"  📝 {hacks_sin_condicion} HACK(s) sin condición de remoción — agregar cuándo resolverlos")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Reporte de deuda técnica Fenova")
    parser.add_argument("--critical", action="store_true", help="Solo items críticos")
    parser.add_argument("--json", action="store_true", help="Output en JSON")
    parser.add_argument("--quiet", action="store_true", help="Solo resumen")
    args = parser.parse_args()

    report = build_report(critical_only=args.critical)

    if args.json:
        print(json.dumps(asdict(report), indent=2, ensure_ascii=False))
    else:
        print_report(report, verbose=not args.quiet)

    # Exit code para CI: falla si hay items críticos
    if report.by_priority.get("critical", 0) > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
