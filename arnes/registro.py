"""Registro JSONL por corrida del Arnés Fractal.

Cada evento del loop (inicio, vuelta, herramienta, cierre) se agrega como una
línea JSON. Append-only: nunca se reescribe una línea ya escrita. La cadena de
hashes y el estado en Honeycomb son la Pieza 6; esto es el log de la Pieza 1.

Rotación por tamaño (default 10 MB, 5 archivos) para evitar crecimiento
indefinido.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path


class RegistroCorrida:
    def __init__(
        self,
        directorio: Path,
        corrida_id: str,
        max_bytes: int = 10_485_760,  # 10 MB
        backup_count: int = 5,
        flush_every: bool = True,
    ):
        self.directorio = Path(directorio)
        self.directorio.mkdir(parents=True, exist_ok=True)
        self.corrida_id = corrida_id
        self.max_bytes = max_bytes
        self.backup_count = backup_count
        self.flush_every = flush_every
        self.ruta = self.directorio / f"corrida-{corrida_id}.jsonl"

    def _rotar_si_necesario(self) -> None:
        try:
            if self.ruta.stat().st_size >= self.max_bytes:
                # Rotar backups existentes
                for i in range(self.backup_count - 1, 0, -1):
                    src = self.directorio / f"corrida-{self.corrida_id}.{i}.jsonl"
                    dst = self.directorio / f"corrida-{self.corrida_id}.{i + 1}.jsonl"
                    if src.exists():
                        if dst.exists():
                            dst.unlink()
                        src.rename(dst)
                # Rotar actual a .1
                dst1 = self.directorio / f"corrida-{self.corrida_id}.1.jsonl"
                if dst1.exists():
                    dst1.unlink()
                self.ruta.rename(dst1)
        except OSError:
            pass  # Si no se puede rotar, seguimos escribiendo

    def escribir(self, evento: dict) -> None:
        self._rotar_si_necesario()
        evento = dict(evento)
        evento.setdefault("ts", datetime.now(timezone.utc).isoformat())
        evento["corrida"] = self.corrida_id
        linea = json.dumps(evento, ensure_ascii=False, sort_keys=True)
        with self.ruta.open("a", encoding="utf-8") as fh:
            fh.write(linea + "\n")
            if self.flush_every:
                fh.flush()
