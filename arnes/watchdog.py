"""Pieza 9 — watchdog y presupuestos por corrida.

Presupuesto duro de tokens, llamadas y tiempo; anti-loop por turnos
idénticos consecutivos. Al agotarse, la corrida cierra con motivo
declarado, nunca sigue gastando en silencio.
"""

from __future__ import annotations

import hashlib
import time


class PresupuestoAgotado(Exception):
    pass


class Watchdog:
    def __init__(self, max_tokens: int = 20000, max_llamadas: int = 25,
                 max_segundos: float = 600.0, max_repetidos: int = 3):
        self.max_tokens = max_tokens
        self.max_llamadas = max_llamadas
        self.max_segundos = max_segundos
        self.max_repetidos = max_repetidos
        self.tokens = 0
        self.llamadas = 0
        self.inicio = time.time()
        self._ultimo_hash = None
        self._repetidos = 0

    def registrar_turno(self, texto: str, tokens: int = 0) -> None:
        self.llamadas += 1
        self.tokens += tokens
        h = hashlib.sha256(texto.encode("utf-8")).hexdigest()
        self._repetidos = self._repetidos + 1 if h == self._ultimo_hash else 1
        self._ultimo_hash = h
        if self._repetidos >= self.max_repetidos:
            raise PresupuestoAgotado(
                f"anti-loop: {self._repetidos} turnos idénticos")
        if self.tokens > self.max_tokens:
            raise PresupuestoAgotado(
                f"presupuesto de tokens agotado: {self.tokens}")
        if self.llamadas > self.max_llamadas:
            raise PresupuestoAgotado(
                f"presupuesto de llamadas agotado: {self.llamadas}")
        if time.time() - self.inicio > self.max_segundos:
            raise PresupuestoAgotado("presupuesto de tiempo agotado")

    def estado(self) -> dict:
        return {
            "tokens": self.tokens, "llamadas": self.llamadas,
            "segundos": round(time.time() - self.inicio, 2),
            "repetidos": self._repetidos,
        }
