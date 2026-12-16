"""Registro JSONL por corrida del Arnés Fractal.

Cada evento del loop (inicio, vuelta, herramienta, cierre) se agrega como una
línea JSON. Append-only: nunca se reescribe una línea ya escrita. La cadena de
hashes y el estado en Honeycomb son la Pieza 6; esto es el log de la Pieza 1.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


class RegistroCorrida:
    def __init__(self, directorio: Path, corrida_id: str):
        self.directorio = Path(directorio)
        self.directorio.mkdir(parents=True, exist_ok=True)
        self.corrida_id = corrida_id
        self.ruta = self.directorio / f"corrida-{corrida_id}.jsonl"

    def escribir(self, evento: dict) -> None:
        evento = dict(evento)
        evento.setdefault("ts", datetime.now(timezone.utc).isoformat())
        evento["corrida"] = self.corrida_id
        linea = json.dumps(evento, ensure_ascii=False, sort_keys=True)
        with self.ruta.open("a", encoding="utf-8") as fh:
            fh.write(linea + "\n")
            fh.flush()
