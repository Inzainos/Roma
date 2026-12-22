"""Pieza 2 (mínima) — Adaptador Ollama del Arnés Fractal.

Ollama es solo runtime de modelos locales: carga el modelo y sirve
inferencia. No orquesta, no decide herramientas, no guarda estado. Este
adaptador traduce entre el formato interno del loop y la API nativa
`/api/chat` de Ollama. Un adaptador por familia de modelo, escrito por
nosotros; solo stdlib (urllib).

Seguridad: `base_url` se valida para permitir solo loopback HTTP o HTTPS
remoto con host válido. El llamante DEBE confiar en el endpoint; no hay
validación de certificado ni pinning.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request

from .loop import Llamada, RespuestaModelo


LIMITE_RESPUESTA_BYTES = 4 * 1024 * 1024
MAX_REINTENTOS = 2


def _validar_base_url(base_url: str) -> str:
    """Solo loopback http o https remoto; nada más entra (Ciberseguridad).
    
    El llamante DEBE confiar en el endpoint: no hay validación de certificado
    TLS, pinning, ni verificación de identidad más allá de esquema/host.
    """
    from urllib.parse import urlparse

    partes = urlparse(base_url)
    host = (partes.hostname or "").lower()
    if partes.scheme == "http" and host in ("127.0.0.1", "localhost", "::1"):
        return base_url.rstrip("/")
    if partes.scheme == "https" and host:
        return base_url.rstrip("/")
    raise ValueError(f"base_url no permitida: {base_url!r}")


class ErrorAdaptador(Exception):
    pass


def _mensajes_a_ollama(mensajes: list[dict]) -> list[dict]:
    """Formato interno -> formato Ollama.

    Interno: {"rol": sistema|usuario|asistente|herramienta, "contenido": str,
              "llamadas": [{"nombre", "argumentos"}], "nombre": str}
    """
    roles = {
        "sistema": "system",
        "usuario": "user",
        "asistente": "assistant",
        "herramienta": "tool",
    }
    salida = []
    for m in mensajes:
        item = {
            "role": roles.get(m.get("rol", "usuario"), "user"),
            "content": m.get("contenido", ""),
        }
        if m.get("llamadas"):
            item["tool_calls"] = [
                {
                    "function": {
                        "name": ll["nombre"],
                        "arguments": ll["argumentos"],
                    }
                }
                for ll in m["llamadas"]
            ]
        if m.get("rol") == "herramienta" and m.get("nombre"):
            item["tool_name"] = m["nombre"]
        salida.append(item)
    return salida


def _herramientas_a_ollama(herramientas: list[dict]) -> list[dict]:
    salida = []
    for h in herramientas:
        salida.append(
            {
                "type": "function",
                "function": {
                    "name": h["nombre"],
                    "description": h.get("descripcion", ""),
                    "parameters": h.get(
                        "parametros",
                        {"type": "object", "properties": {}, "required": []},
                    ),
                },
            }
        )
    return salida


def _llamadas_desde_texto(texto: str, nombres_validos: set) -> list[Llamada]:
    """Respaldo de formato: algunos modelos emiten la llamada como texto JSON
    en vez de tool_calls estructurado (medido 2026-12-16: qwen2.5-coder:7b
    vía Ollama respondió el JSON como contenido). El adaptador traduce.

    Estricto para no inventar llamadas: todo el contenido (con cerca de
    código opcional) debe ser un objeto JSON, o lista de objetos, con
    "name" de una herramienta declarada y "arguments" objeto.
    """
    limpio = texto.strip()
    # Envoltura completa <tool_call>…</tool_call> (nativa Qwen2.5) o
    # <tool>…</tool> (roma-fractal-lora:merged): solo si envuelve TODO el
    # contenido y la etiqueta cierra igual que abre.
    envoltura = re.fullmatch(r"<(tool_call|tool)>\s*(.*?)\s*</\1>", limpio, re.DOTALL)
    if envoltura:
        limpio = envoltura.group(2)
    if limpio.startswith("```"):
        lineas = limpio.splitlines()
        if len(lineas) >= 2 and lineas[-1].strip() == "```":
            limpio = "\n".join(lineas[1:-1]).strip()
    if not limpio.startswith(("{", "[")):
        return []
    try:
        datos = json.loads(limpio)
    except ValueError:
        return []
    candidatos = datos if isinstance(datos, list) else [datos]
    llamadas = []
    for c in candidatos:
        if not isinstance(c, dict):
            return []
        nombre = c.get("name")
        argumentos = c.get("arguments")
        if nombre not in nombres_validos or not isinstance(argumentos, dict):
            return []
        llamadas.append(Llamada(nombre=nombre, argumentos=argumentos))
    return llamadas


class AdaptadorOllama:
    def __init__(
        self,
        modelo: str,
        base_url: str = "http://127.0.0.1:11434",
        num_ctx: int = 8192,
        temperatura: float = 0.2,
        timeout: float = 300.0,
    ):
        self.modelo = modelo
        self.base_url = _validar_base_url(base_url)
        self.num_ctx = num_ctx
        self.temperatura = temperatura
        self.timeout = timeout

    def enviar(
        self,
        mensajes: list[dict],
        herramientas: list[dict],
        *,
        num_ctx: int | None = None,
        temperatura: float | None = None,
        timeout: float | None = None,
    ) -> RespuestaModelo:
        """Envía a Ollama con reintentos en errores transitorios.
        
        Args:
            mensajes: Lista de mensajes en formato interno
            herramientas: Lista de herramientas declaradas
            num_ctx: Override de contexto (default: self.num_ctx)
            temperatura: Override de temperatura (default: self.temperatura)
            timeout: Override de timeout en segundos (default: self.timeout)
        """
        cuerpo = {
            "model": self.modelo,
            "messages": _mensajes_a_ollama(mensajes),
            "stream": False,
            "options": {
                "num_ctx": num_ctx if num_ctx is not None else self.num_ctx,
                "temperature": temperatura if temperatura is not None else self.temperatura,
            },
        }
        if herramientas:
            cuerpo["tools"] = _herramientas_a_ollama(herramientas)

        peticion = urllib.request.Request(
            f"{self.base_url}/api/chat",
            data=json.dumps(cuerpo).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        timeout_efectivo = timeout if timeout is not None else self.timeout
        
        # Reintento simple: 2 intentos totales (1 original + 1 reintento)
        ultimo_error = None
        for intento in range(MAX_REINTENTOS):
            try:
                with urllib.request.urlopen(peticion, timeout=timeout_efectivo) as resp:
                    crudo = resp.read(LIMITE_RESPUESTA_BYTES)
                    if len(crudo) >= LIMITE_RESPUESTA_BYTES:
                        raise ErrorAdaptador(
                            f"respuesta de Ollama supera {LIMITE_RESPUESTA_BYTES} bytes; descartada"
                        )
                    datos = json.loads(crudo.decode("utf-8"))
                break  # éxito
            except urllib.error.HTTPError as exc:
                cuerpo_error = exc.read().decode("utf-8", errors="replace")[:500]
                ultimo_error = ErrorAdaptador(
                    f"Ollama HTTP {exc.code} en {self.base_url}: {cuerpo_error}"
                )
                # No reintentar en 4xx (error cliente), solo 5xx
                if 400 <= exc.code < 500:
                    raise ultimo_error from exc
            except urllib.error.URLError as exc:
                ultimo_error = ErrorAdaptador(f"Ollama no responde en {self.base_url}: {exc}")
            except (ValueError, UnicodeDecodeError) as exc:
                ultimo_error = ErrorAdaptador(f"respuesta de Ollama no es JSON válido: {exc}")
            
            if intento < MAX_REINTENTOS - 1:
                time.sleep(0.5 * (intento + 1))  # backoff 0.5s, 1s
        else:
            # Se agotaron reintentos
            raise ultimo_error from None

        mensaje = datos.get("message") or {}
        texto = mensaje.get("content") or ""
        llamadas = []
        for tc in mensaje.get("tool_calls") or []:
            funcion = tc.get("function") or {}
            argumentos = funcion.get("arguments")
            if isinstance(argumentos, str):
                try:
                    argumentos = json.loads(argumentos)
                except ValueError:
                    argumentos = {"_crudo": argumentos}
            if not isinstance(argumentos, dict):
                argumentos = {"_crudo": argumentos}
            llamadas.append(
                Llamada(nombre=funcion.get("name", ""), argumentos=argumentos)
            )

        if not llamadas and herramientas:
            nombres = {h["nombre"] for h in herramientas}
            desde_texto = _llamadas_desde_texto(texto, nombres)
            if desde_texto:
                llamadas = desde_texto
                texto = ""

        return RespuestaModelo(
            texto=texto,
            llamadas=llamadas,
            tokens_entrada=int(datos.get("prompt_eval_count") or 0),
            tokens_salida=int(datos.get("eval_count") or 0),
        )
