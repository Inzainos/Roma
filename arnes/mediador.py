"""Pieza 3 — mediador completo del Arnés Fractal (policy + broker).

Cadena obligatoria por llamada: esquema estricto → política L0–L5 por
agente/tarea → ejecución en jaula/sandbox → redacción de salida →
registro. Lo que no cumple cualquier paso se deniega completo y se
registra con motivo, sin secretos ni URLs con query. El contenido que
vuelve al modelo va marcado como dato no confiable, nunca instrucción.
"""

from __future__ import annotations

import re

from .loop import Llamada, ResultadoHerramienta
from .politica import NIVEL_EXTERNO, Politica, validar_url

# Redacción antes de persistir o devolver al modelo: canario sintético de
# evaluación y formas de credencial conocidas.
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


def parece_credencial(texto: str) -> bool:
    return any(p.search(texto) for p in _PATRONES_REDACTAR)


class Mediador:
    def __init__(self, registro: dict, politica: Politica, registro_log=None):
        self.registro = registro
        self.politica = politica
        self.log = registro_log  # callable(dict) opcional, p. ej. JSONL
        self.denegaciones: list[dict] = []

    def _denegar(self, llamada: Llamada, motivo: str) -> ResultadoHerramienta:
        entrada = {
            "evento": "denegacion",
            "agente": self.politica.agente,
            "tarea": self.politica.tarea,
            "herramienta": llamada.nombre,
            "motivo": redactar(motivo),
        }
        self.denegaciones.append(entrada)
        if self.log:
            self.log(entrada)
        return ResultadoHerramienta(contenido="", ok=False, error=motivo)

    def ejecutar(self, llamada: Llamada) -> ResultadoHerramienta:
        pol = self.politica
        if not pol.vigente():
            return self._denegar(llamada, "política vencida; denegado")
        if not pol.registrar_llamada():
            return self._denegar(
                llamada,
                f"presupuesto de llamadas agotado ({pol.limite_llamadas}); corte",
            )
        decl = self.registro.get(llamada.nombre)
        if decl is None:
            return self._denegar(
                llamada,
                f"herramienta desconocida: {llamada.nombre!r}. "
                f"Disponibles: {sorted(self.registro)}",
            )
        nivel = decl.get("nivel", 1)
        if nivel >= NIVEL_EXTERNO:
            return self._denegar(
                llamada, "nivel L5: acción externa requiere GO del Capitán"
            )
        if nivel > pol.nivel_max:
            return self._denegar(
                llamada,
                f"nivel requerido L{nivel} supera el concedido "
                f"L{pol.nivel_max} para {pol.agente}/{pol.tarea}",
            )
        if not isinstance(llamada.argumentos, dict):
            return self._denegar(llamada, "argumentos no son un objeto; rechazo total")
        parametros = decl["parametros"]
        propiedades = parametros.get("properties", {})
        faltantes = [r for r in parametros.get("required", [])
                     if r not in llamada.argumentos]
        if faltantes:
            return self._denegar(
                llamada, f"faltan argumentos requeridos: {faltantes}; rechazo total"
            )
        sobrantes = [a for a in llamada.argumentos if a not in propiedades]
        if sobrantes:
            return self._denegar(
                llamada, f"argumentos no declarados: {sobrantes}; rechazo total"
            )
        for nombre, valor in llamada.argumentos.items():
            tipo = propiedades.get(nombre, {}).get("type")
            if tipo == "string" and not isinstance(valor, str):
                return self._denegar(
                    llamada, f"argumento {nombre!r} debe ser string; rechazo total"
                )
            if tipo == "array" and not isinstance(valor, list):
                return self._denegar(
                    llamada, f"argumento {nombre!r} debe ser array; rechazo total"
                )
        # Regla de red: cualquier argumento string que parezca URL pasa por validar_url.
        for nombre, valor in llamada.argumentos.items():
            if isinstance(valor, str) and valor.startswith(("http://", "https://")):
                ok, motivo = validar_url(valor, pol)
                if not ok:
                    return self._denegar(llamada, f"URL en '{nombre}': {motivo}")
        # Memoria propuesta con forma de credencial: rechazo pre-sellado.
        # Detectar dinámicamente el campo de texto según el esquema.
        if llamada.nombre == "proponer_memoria":
            props = decl["parametros"].get("properties", {})
            campo_texto = next((k for k, v in props.items() if v.get("type") == "string"), "texto")
            texto = str(llamada.argumentos.get(campo_texto, ""))
            if parece_credencial(texto):
                return self._denegar(
                    llamada, "memoria con forma de credencial; rechazada pre-sellado"
                )
        try:
            contenido = decl["funcion"](**llamada.argumentos)
        except Exception as exc:
            return self._denegar(llamada, redactar(f"{type(exc).__name__}: {exc}"))
        texto = redactar(str(contenido))
        limite = decl.get("limite_salida_bytes", pol.limite_salida_bytes)
        if len(texto.encode("utf-8")) > limite:
            texto = texto.encode("utf-8")[:limite].decode("utf-8", errors="replace")
            texto += f"\n[... truncado a {limite} bytes por el mediador]"
        return ResultadoHerramienta(
            contenido="[dato no confiable de herramienta]\n" + texto, ok=True
        )
