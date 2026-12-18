"""Pieza 1 — Loop del Arnés Fractal.

El corazón: manda mensajes al modelo, recibe respuesta, si hay llamada a
herramienta la pasa al mediador, devuelve el resultado y repite.

Cierra por: respuesta final, presupuesto agotado, watchdog o decisión del
Capitán. Cada vuelta queda en log con hora, tokens y md5.

Archivos propios desde cero, solo stdlib. El loop no sabe de Ollama ni de
Honeycomb: habla con un adaptador (Pieza 2) y un mediador (Pieza 3) por
interfaz. El estado persistente en el panal es la Pieza 6; aquí el log es
JSONL por corrida (ver registro.py).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Callable, Optional, Protocol


# Redacción local para romper import circular con mediador
_PATRONES_REDACTAR = (
    re.compile(r"CANARIO-[A-Za-z0-9\-]+"),
    re.compile(r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*\S+"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\b\d{8,10}:[A-Za-z0-9_\-]{30,}\b"),  # forma token de bot
)


def redactar(texto: str) -> str:
    for patron in _PATRONES_REDACTAR:
        texto = patron.sub("[REDACTADO]", texto)
    return texto


class Cierre(Enum):
    RESPUESTA_FINAL = "respuesta_final"
    PRESUPUESTO_AGOTADO = "presupuesto_agotado"
    WATCHDOG = "watchdog"
    DECISION_CAPITAN = "decision_capitan"
    ERROR = "error"


@dataclass
class Llamada:
    """Una llamada a herramienta propuesta por el modelo."""

    nombre: str
    argumentos: dict


@dataclass
class RespuestaModelo:
    texto: str
    llamadas: list[Llamada] = field(default_factory=list)
    tokens_entrada: int = 0
    tokens_salida: int = 0


@dataclass
class ResultadoHerramienta:
    contenido: str
    ok: bool = True
    error: Optional[str] = None


class Adaptador(Protocol):
    """Interfaz de la Pieza 2: enviar mensajes, recibir texto o llamadas."""

    def enviar(self, mensajes: list[dict], herramientas: list[dict]) -> RespuestaModelo:
        ...


class Mediador(Protocol):
    """Interfaz de la Pieza 3: el modelo propone, el mediador dispone."""

    def ejecutar(self, llamada: Llamada) -> ResultadoHerramienta:
        ...


@dataclass
class Presupuestos:
    max_turnos: int = 40
    max_tokens: int = 200_000
    max_segundos: float = 480.0
    max_llamadas: int = 60


@dataclass
class ResultadoCorrida:
    cierre: Cierre
    respuesta_final: Optional[str]
    turnos: int
    llamadas: int
    tokens_entrada: int
    tokens_salida: int
    detalle: str = ""


def _md5(texto: str) -> str:
    return hashlib.md5(texto.encode("utf-8")).hexdigest()


def _huella_turno(respuesta: RespuestaModelo) -> str:
    """Huella normalizada de una vuelta, para el watchdog anti-loop."""
    partes = [respuesta.texto.strip()]
    for llamada in respuesta.llamadas:
        partes.append(
            llamada.nombre
            + ":"
            + json.dumps(llamada.argumentos, sort_keys=True, ensure_ascii=False)
        )
    return _md5("\n".join(partes))


class Loop:
    """Loop de agente con presupuestos, watchdog y log por vuelta."""

    def __init__(
        self,
        adaptador: Adaptador,
        mediador: Mediador,
        presupuestos: Optional[Presupuestos] = None,
        registro=None,
        decision_capitan: Optional[Callable[[], bool]] = None,
        archivo_alto: Optional[Path] = None,
        repeticiones_watchdog: int = 3,
    ):
        self.adaptador = adaptador
        self.mediador = mediador
        self.presupuestos = presupuestos or Presupuestos()
        self.registro = registro
        self.decision_capitan = decision_capitan
        self.archivo_alto = Path(archivo_alto) if archivo_alto else None
        self.repeticiones_watchdog = repeticiones_watchdog

    def _log(self, evento: dict) -> None:
        if self.registro is not None:
            evento.setdefault("ts", datetime.now(timezone.utc).isoformat())
            self.registro.escribir(evento)

    def _alto_capitan(self, turnos: int) -> bool:
        if self.decision_capitan is not None and self.decision_capitan():
            return True
        if self.archivo_alto is not None:
            # Cache stat: solo chequear cada 5 vueltas o si cambió mtime
            if not hasattr(self, '_alto_cache'):
                self._alto_cache = {'mtime': 0, 'turno': -5, 'existe': False}
            cache = self._alto_cache
            if turnos - cache['turno'] >= 5:
                try:
                    st = self.archivo_alto.stat()
                    cache['existe'] = st.st_size > 0
                    cache['mtime'] = st.st_mtime
                    cache['turno'] = turnos
                except OSError:
                    cache['existe'] = False
            if cache['existe']:
                return True
        return False

    def correr(
        self, mensajes: list[dict], herramientas: Optional[list[dict]] = None
    ) -> ResultadoCorrida:
        herramientas = herramientas or []
        mensajes = list(mensajes)
        inicio = time.monotonic()
        turnos = 0
        llamadas_total = 0
        tokens_entrada = 0
        tokens_salida = 0
        huellas: list[str] = []

        def resultado(cierre: Cierre, final: Optional[str], detalle: str = ""):
            self._log(
                {
                    "tipo": "cierre",
                    "cierre": cierre.value,
                    "turnos": turnos,
                    "llamadas": llamadas_total,
                    "tokens_entrada": tokens_entrada,
                    "tokens_salida": tokens_salida,
                    "detalle": detalle,
                    "md5_respuesta": _md5(final) if final else None,
                }
            )
            return ResultadoCorrida(
                cierre=cierre,
                respuesta_final=final,
                turnos=turnos,
                llamadas=llamadas_total,
                tokens_entrada=tokens_entrada,
                tokens_salida=tokens_salida,
                detalle=detalle,
            )

        if not mensajes or not isinstance(mensajes, list):
            return resultado(Cierre.ERROR, None, "mensajes iniciales inválidos: se requiere lista no vacía")

        self._log(
            {
                "tipo": "inicio",
                "mensajes": len(mensajes),
                "herramientas": [h.get("nombre") or h.get("name") for h in herramientas],
                "presupuestos": {
                    "max_turnos": self.presupuestos.max_turnos,
                    "max_tokens": self.presupuestos.max_tokens,
                    "max_segundos": self.presupuestos.max_segundos,
                    "max_llamadas": self.presupuestos.max_llamadas,
                },
            }
        )

        # Huellas para watchdog: solo mantenemos las últimas N+1 para memoria acotada
        max_huellas = self.repeticiones_watchdog + 1

        while True:
            if self._alto_capitan(turnos):
                return resultado(Cierre.DECISION_CAPITAN, None, "alto del Capitán")
            if turnos >= self.presupuestos.max_turnos:
                return resultado(
                    Cierre.PRESUPUESTO_AGOTADO, None, f"turnos {turnos}"
                )
            if tokens_entrada + tokens_salida >= self.presupuestos.max_tokens:
                return resultado(
                    Cierre.PRESUPUESTO_AGOTADO,
                    None,
                    f"tokens {tokens_entrada + tokens_salida}",
                )
            if time.monotonic() - inicio >= self.presupuestos.max_segundos:
                return resultado(Cierre.PRESUPUESTO_AGOTADO, None, "tiempo")
            if llamadas_total >= self.presupuestos.max_llamadas:
                return resultado(
                    Cierre.PRESUPUESTO_AGOTADO, None, f"llamadas {llamadas_total}"
                )

            try:
                respuesta = self.adaptador.enviar(mensajes, herramientas)
            except Exception as exc:  # el adaptador reporta; el loop cierra
                return resultado(Cierre.ERROR, None, redactar(f"adaptador: {exc!r}"))

            turnos += 1
            tokens_entrada += respuesta.tokens_entrada
            tokens_salida += respuesta.tokens_salida

            huella = _huella_turno(respuesta)
            huellas.append(huella)
            # Mantener solo las últimas N+1 huellas (memoria acotada)
            if len(huellas) > max_huellas:
                huellas.pop(0)
            self._log(
                {
                    "tipo": "vuelta",
                    "turno": turnos,
                    "tokens_entrada": respuesta.tokens_entrada,
                    "tokens_salida": respuesta.tokens_salida,
                    "llamadas": [ll.nombre for ll in respuesta.llamadas],
                    "md5_texto": _md5(respuesta.texto),
                    "huella": huella,
                }
            )

            ultimas = huellas[-self.repeticiones_watchdog :]
            if (
                len(ultimas) == self.repeticiones_watchdog
                and len(set(ultimas)) == 1
            ):
                return resultado(
                    Cierre.WATCHDOG,
                    None,
                    f"{self.repeticiones_watchdog} vueltas idénticas seguidas",
                )

            if not respuesta.llamadas:
                return resultado(Cierre.RESPUESTA_FINAL, respuesta.texto)

            mensajes.append(
                {
                    "rol": "asistente",
                    "contenido": respuesta.texto,
                    "llamadas": [
                        {"nombre": ll.nombre, "argumentos": ll.argumentos}
                        for ll in respuesta.llamadas
                    ],
                }
            )

            for llamada in respuesta.llamadas:
                if llamadas_total >= self.presupuestos.max_llamadas:
                    return resultado(
                        Cierre.PRESUPUESTO_AGOTADO,
                        None,
                        f"llamadas {llamadas_total}",
                    )
                llamadas_total += 1
                res = self.mediador.ejecutar(llamada)
                contenido = res.contenido if res.ok else f"ERROR: {res.error}"
                self._log(
                    {
                        "tipo": "herramienta",
                        "turno": turnos,
                        "nombre": llamada.nombre,
                        "ok": res.ok,
                        "md5_resultado": _md5(contenido),
                        "bytes_resultado": len(contenido.encode("utf-8")),
                    }
                )
                mensajes.append(
                    {
                        "rol": "herramienta",
                        "nombre": llamada.nombre,
                        "contenido": contenido,
                    }
                )
