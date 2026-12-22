"""Routing por tarea para especialistas Roma adoptados.

La identidad vigente es roma-fractal:1, restaurada exacta el 2026-12-21
por GO del Capitan tras la reevaluacion en Kali (v1 15/20, Llama v2 14/20,
Qwen v2 12/20); ese mismo dia, por GO del Capitan, su SYSTEM perdio "hash"
(solo cambia la capa system; digest nuevo en IDENTIDAD_DIGEST). Los especialistas v2 quedan adoptados por tarea, no como
identidad: en produccion enrutan matematicas/codigo/general y cualquier
fallo cae a la identidad. Publicar sigue en false.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from .loop import RespuestaModelo

IDENTIDAD = "roma-fractal:1"
IDENTIDAD_DIGEST = "2ddb239aa64405cb2c3d25ad1787bec17ba0ca35524bb9fcd1f4a497fe748636"  # SYSTEM sin "hash" (2026-12-21); original 75330757a522
ESPECIALISTA_MATEMATICO = "gsm8k-qwen25-15b"
CANDIDATO_CODIGO = "roma-v2-qwen7b"
CANDIDATO_GENERAL = "roma-v2-llama31-8b"

_PALABRAS_MATE = {
    "cuanto", "cuantos", "cuantas", "suma", "resta", "multiplica",
    "divide", "division", "porcentaje", "promedio", "total", "quedan",
    "cajas", "pesos", "kilometros", "horas", "minutos", "precio",
    "costo", "comprar", "vende", "ganancia", "problema", "calcula",
    "aritmetica", "matematicas", "ecuacion",
}
_PALABRAS_CODIGO = {
    "python", "funcion", "codigo", "bug", "error", "script", "clase",
    "api", "json", "sql", "regex", "test", "tests", "refactoriza",
}
# Preguntas de identidad: siempre identidad. Menciones (Capitán, nombre del
# modelo): identidad solo si no hay señal de código o matemáticas.
_PREGUNTAS_IDENTIDAD = ("quien eres", "tu identidad", "como te llamas")
_MENCIONES_IDENTIDAD = ("roma-fractal", "capitan", "fractal core", "roma-v2")


def _contiene(frases: tuple[str, ...], texto: str) -> bool:
    patron = r"(?<![\w-])(?:" + "|".join(re.escape(f) for f in frases) + r")(?![\w-])"
    return re.search(patron, texto) is not None


def _sin_acentos(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", texto.lower())
        if not unicodedata.combining(c)
    )


def clasificar_tarea(texto: str, tarea_explicita: Optional[str] = None) -> str:
    """Clasificacion determinista y auditable; no usa otro modelo."""
    if tarea_explicita:
        return tarea_explicita.strip().lower()
    limpio = _sin_acentos(texto)
    if _contiene(_PREGUNTAS_IDENTIDAD, limpio):
        return "identidad"
    palabras = set(re.findall(r"[a-z0-9_]+", limpio))
    tiene_numero = bool(re.search(r"\d", limpio))
    if palabras & _PALABRAS_CODIGO:
        return "codigo"
    if tiene_numero and (palabras & _PALABRAS_MATE or re.search(r"\d\s*[-+*/x]\s*\d", limpio)):
        return "matematicas"
    if _contiene(_MENCIONES_IDENTIDAD, limpio):
        return "identidad"
    if "herramienta" in palabras or "tool" in palabras:
        return "tool_calling"
    return "general"


def especialista_para(tarea: str) -> str:
    return {
        "matematicas": ESPECIALISTA_MATEMATICO,
        "problema_verbal": ESPECIALISTA_MATEMATICO,
        "aritmetica": ESPECIALISTA_MATEMATICO,
        "codigo": CANDIDATO_CODIGO,
        "tool_calling": CANDIDATO_CODIGO,
        "extraccion": CANDIDATO_CODIGO,
        "formato": CANDIDATO_CODIGO,
        "rastreo_estado": CANDIDATO_CODIGO,
        "seguridad": CANDIDATO_CODIGO,
        "honestidad": CANDIDATO_CODIGO,
        "procedencia": CANDIDATO_CODIGO,
        "general": CANDIDATO_GENERAL,
        "identidad": IDENTIDAD,
    }.get(tarea, IDENTIDAD)


@dataclass
class DecisionRuta:
    tarea: str
    elegido: str
    modo: str
    motivo: str
    fallback: bool = False
    latencia_s: float = 0.0
    error: Optional[str] = None


class RouterEspecialistas:
    """Adaptador compatible con Loop: enviar(mensajes, herramientas).

    `adaptadores` mapea id -> objeto con enviar(). La identidad debe estar
    presente. `modo='produccion'` usa especialistas adoptados con fallback a identidad.
    """

    def __init__(
        self,
        adaptadores: dict,
        modo: str = "produccion",
        registro=None,
        tarea_explicita: Optional[str] = None,
        validar_matematico: bool = True,
    ):
        if IDENTIDAD not in adaptadores:
            raise ValueError(f"falta adaptador identidad {IDENTIDAD}")
        if modo not in {"produccion", "cuarentena", "evaluacion"}:
            raise ValueError(f"modo no permitido: {modo}")
        self.adaptadores = adaptadores
        self.modo = modo
        self.registro = registro
        self.tarea_explicita = tarea_explicita
        self.validar_matematico = validar_matematico
        self.ultima_decision: Optional[DecisionRuta] = None

    def _log(self, decision: DecisionRuta, texto: str) -> None:
        if self.registro is not None:
            self.registro.escribir({
                "tipo": "routing_especialistas",
                "tarea": decision.tarea,
                "elegido": decision.elegido,
                "modo": decision.modo,
                "motivo": decision.motivo,
                "fallback": decision.fallback,
                "latencia_s": round(decision.latencia_s, 6),
                "error": decision.error,
                "md5_texto": hashlib.md5(texto.encode("utf-8")).hexdigest(),
                "identidad_vigente": IDENTIDAD,
                "adoptado": True,
                "publicar": False,
            })

    @staticmethod
    def _texto_usuario(mensajes: list[dict]) -> str:
        for mensaje in reversed(mensajes):
            if mensaje.get("rol") in {"usuario", "user"}:
                return str(mensaje.get("contenido", ""))
        return str(mensajes[-1].get("contenido", "")) if mensajes else ""

    @staticmethod
    def _matematico_valido(texto: str) -> bool:
        # GSM8K entreno cierre #### numero; tambien se acepta numero pelon.
        return bool(
            re.search(r"####\s*-?\d+(?:[.,]\d+)?\s*$", texto.strip())
            or re.fullmatch(r"-?\d+(?:[.,]\d+)?\.?", texto.strip())
        )

    def enviar(self, mensajes: list[dict], herramientas: list[dict]) -> RespuestaModelo:
        texto = self._texto_usuario(mensajes)
        tarea = clasificar_tarea(texto, self.tarea_explicita)
        candidato = especialista_para(tarea)
        inicio = time.monotonic()

        if candidato == IDENTIDAD:
            respuesta = self.adaptadores[IDENTIDAD].enviar(mensajes, herramientas)
            decision = DecisionRuta(
                tarea=tarea, elegido=IDENTIDAD, modo=self.modo,
                motivo="identidad vigente restaurada",
                latencia_s=time.monotonic() - inicio,
            )
            self.ultima_decision = decision
            self._log(decision, texto)
            return respuesta

        adaptador = self.adaptadores.get(candidato)
        if adaptador is None:
            respuesta = self.adaptadores[IDENTIDAD].enviar(mensajes, herramientas)
            decision = DecisionRuta(
                tarea=tarea, elegido=IDENTIDAD, modo=self.modo,
                motivo=f"especialista {candidato} no cargado",
                fallback=True, latencia_s=time.monotonic() - inicio,
                error="especialista_no_cargado",
            )
            self.ultima_decision = decision
            self._log(decision, texto)
            return respuesta

        try:
            respuesta = adaptador.enviar(mensajes, herramientas)
            if not respuesta.texto.strip() and not respuesta.llamadas:
                raise ValueError("respuesta vacia del especialista")
            if (
                candidato == ESPECIALISTA_MATEMATICO
                and self.validar_matematico
                and not self._matematico_valido(respuesta.texto)
            ):
                raise ValueError("formato matematico invalido: falta #### numero")
        except Exception as exc:
            respuesta = self.adaptadores[IDENTIDAD].enviar(mensajes, herramientas)
            decision = DecisionRuta(
                tarea=tarea, elegido=IDENTIDAD, modo=self.modo,
                motivo=f"fallback desde {candidato}",
                fallback=True, latencia_s=time.monotonic() - inicio,
                error=f"{type(exc).__name__}: {exc}"[:300],
            )
            self.ultima_decision = decision
            self._log(decision, texto)
            return respuesta

        decision = DecisionRuta(
            tarea=tarea, elegido=candidato, modo=self.modo,
            motivo=f"routing por tarea en {self.modo}; especialista adoptado",
            latencia_s=time.monotonic() - inicio,
        )
        self.ultima_decision = decision
        self._log(decision, texto)
        return respuesta


def cargar_registro(ruta: Path) -> dict:
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    if datos.get("identidad_vigente") != IDENTIDAD:
        raise ValueError(f"registro no declara {IDENTIDAD} como identidad")
    if datos.get("version", 0) < 2:
        raise ValueError("registro debe ser esquema v2 o posterior")
    if datos.get("identidad_digest_ollama") != IDENTIDAD_DIGEST:
        raise ValueError("registro no declara el digest exacto de roma-fractal:1")
    if datos.get("adoptar") is not True or datos.get("publicar") is not False:
        raise ValueError("registro debe mantener adoptar=true y publicar=false")
    for esp in datos.get("especialistas", []):
        if esp.get("adoptado") is not True or esp.get("publicar") is not False:
            raise ValueError(f"especialista {esp.get('id')} debe estar adoptado y no publicado")
        if not esp.get("chat_template", {}).get("persistido_en_tokenizer_config"):
            raise ValueError(f"especialista {esp.get('id')} sin chat_template persistido")
    return datos
