"""Pieza 9 — watchdog y presupuestos por corrida (API EXTERNA).

Presupuesto duro de tokens, turnos, llamadas a herramienta y tiempo;
anti-loop por vueltas idénticas consecutivas (texto + llamadas).
Al agotarse, la corrida cierra con motivo declarado, nunca sigue
gastando en silencio.

NOTA: Loop.py (Pieza 1) tiene su propio sistema de presupuestos interno.
Watchdog es API para consumidores externos que quieran controlar sus
propias corridas. No se usa internamente por el loop.
"""

from __future__ import annotations

import hashlib
import json
import time


class PresupuestoAgotado(Exception):
    pass


def _huella_normalizada(texto: str, llamadas: list[dict] | None) -> str:
    """Huella normalizada igual que loop.py: texto + llamadas serializadas."""
    partes = [texto.strip()]
    if llamadas:
        for llamada in sorted(llamadas, key=lambda x: x.get("nombre", "")):
            partes.append(
                llamada.get("nombre", "")
                + ":"
                + json.dumps(llamada.get("argumentos", {}), sort_keys=True, ensure_ascii=False)
            )
    return hashlib.md5("\n".join(partes).encode("utf-8")).hexdigest()


class Watchdog:
    def __init__(self, max_tokens: int = 20000, max_turnos: int = 25,
                 max_llamadas_herramienta: int = 50,
                 max_segundos: float = 600.0, max_repetidos: int = 3):
        self.max_tokens = max_tokens
        self.max_turnos = max_turnos
        self.max_llamadas_herramienta = max_llamadas_herramienta
        self.max_segundos = max_segundos
        self.max_repetidos = max_repetidos
        self.tokens = 0
        self.turnos = 0
        self.llamadas_herramienta = 0
        self.inicio = time.time()
        self._ultimo_hash = None
        self._repetidos = 0

    def registrar_turno(self, texto: str, tokens: int = 0, llamadas: list[dict] | None = None) -> None:
        """Registra una vuelta del modelo.
        
        Args:
            texto: respuesta textual del modelo
            tokens: tokens consumidos en esta vuelta
            llamadas: lista de llamadas a herramienta realizadas (opcional)
        """
        self.turnos += 1
        self.tokens += tokens
        if llamadas:
            self.llamadas_herramienta += len(llamadas)
        
        # Anti-loop: huella normalizada (texto + llamadas) como en loop.py
        h = _huella_normalizada(texto, llamadas)
        self._repetidos = self._repetidos + 1 if h == self._ultimo_hash else 1
        self._ultimo_hash = h
        
        if self._repetidos >= self.max_repetidos:
            raise PresupuestoAgotado(
                f"anti-loop: {self._repetidos} vueltas idénticas consecutivas")
        if self.tokens > self.max_tokens:
            raise PresupuestoAgotado(
                f"presupuesto de tokens agotado: {self.tokens}")
        if self.turnos > self.max_turnos:
            raise PresupuestoAgotado(
                f"presupuesto de turnos agotado: {self.turnos}")
        if self.llamadas_herramienta > self.max_llamadas_herramienta:
            raise PresupuestoAgotado(
                f"presupuesto de llamadas a herramienta agotado: {self.llamadas_herramienta}")
        if time.time() - self.inicio > self.max_segundos:
            raise PresupuestoAgotado("presupuesto de tiempo agotado")

    def registrar_llamada_herramienta(self) -> None:
        """Registra una llamada a herramienta individual (para uso granular)."""
        self.llamadas_herramienta += 1
        if self.llamadas_herramienta > self.max_llamadas_herramienta:
            raise PresupuestoAgotado(
                f"presupuesto de llamadas a herramienta agotado: {self.llamadas_herramienta}")

    def estado(self) -> dict:
        return {
            "tokens": self.tokens,
            "turnos": self.turnos,
            "llamadas_herramienta": self.llamadas_herramienta,
            "segundos": round(time.time() - self.inicio, 2),
            "repetidos": self._repetidos,
        }
