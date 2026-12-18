"""Pieza 4 (primera herramienta) — registro declarativo del Arnés Fractal.

Orden de armado paso 1: una sola herramienta, leer_archivo, la más segura:
solo lectura, jaula de ruta dentro de una raíz, límite de salida. Cada
herramienta declara esquema, permisos, timeout y límite; el mediador
(Pieza 3) valida antes de ejecutar.
"""

from __future__ import annotations

import socket
import signal
from pathlib import Path

LIMITE_SALIDA_BYTES = 32_768


# Helper compartido para jaula de ruta (usado por leer_archivo y escribir_archivo)
def _en_jaula(ruta: str, raiz: Path) -> Path:
    raiz = Path(raiz).resolve()
    destino = (raiz / ruta).resolve()
    if raiz != destino and raiz not in destino.parents:
        raise ValueError(f"ruta fuera de la jaula: {ruta}")
    return destino


def leer_archivo(ruta: str, raiz: Path) -> str:
    destino = _en_jaula(ruta, raiz)
    if not destino.is_file():
        raise FileNotFoundError(f"no es archivo: {ruta}")
    datos = destino.read_bytes()
    truncado = len(datos) > LIMITE_SALIDA_BYTES
    texto = datos[:LIMITE_SALIDA_BYTES].decode("utf-8", errors="replace")
    if truncado:
        texto += (
            f"\n[... truncado: {len(datos)} bytes totales, "
            f"se entregaron {LIMITE_SALIDA_BYTES}]"
        )
    return texto


def registro_herramientas(raiz: Path) -> dict:
    """Registro declarativo: nombre -> declaración con función enlazada."""
    return {
        "leer_archivo": {
            "nombre": "leer_archivo",
            "descripcion": (
                "Lee un archivo de texto dentro del directorio de trabajo "
                "y devuelve su contenido."
            ),
            "permiso": "lectura",
            "timeout": 10.0,
            "limite_salida_bytes": LIMITE_SALIDA_BYTES,
            "parametros": {
                "type": "object",
                "properties": {
                    "ruta": {
                        "type": "string",
                        "description": "Ruta relativa al directorio de trabajo.",
                    }
                },
                "required": ["ruta"],
            },
            "funcion": lambda ruta: leer_archivo(ruta, raiz),
        }
    }


def esquemas_para_modelo(registro: dict) -> list[dict]:
    """Lo que el modelo ve: nombre, descripción y parámetros. Nada más."""
    return [
        {
            "nombre": decl["nombre"],
            "descripcion": decl["descripcion"],
            "parametros": decl["parametros"],
        }
        for decl in registro.values()
    ]


# ─── Pieza 3: herramientas por nivel L1–L4 ───────────────────────────────────

def escribir_archivo(ruta: str, contenido: str, raiz: Path) -> str:
    destino = _en_jaula(ruta, raiz)
    destino.parent.mkdir(parents=True, exist_ok=True)
    datos = contenido.encode("utf-8")
    if len(datos) > LIMITE_SALIDA_BYTES:
        raise ValueError("contenido supera el límite de escritura")
    destino.write_bytes(datos)
    return f"escritos {len(datos)} bytes en {ruta}"


def registro_completo(raiz: Path, comandos_concedidos: tuple = (),
                      politica=None) -> dict:
    """Registro declarativo con niveles L1–L4 para el mediador completo."""
    from . import sandbox
    from .politica import (NIVEL_EJECUCION, NIVEL_ESCRITURA, NIVEL_LECTURA,
                           NIVEL_RED)

    registro = registro_herramientas(raiz)
    registro["leer_archivo"]["nivel"] = NIVEL_LECTURA
    registro["escribir_archivo"] = {
        "nombre": "escribir_archivo",
        "descripcion": "Escribe un archivo en el workspace efímero de la tarea.",
        "nivel": NIVEL_ESCRITURA,
        "timeout": 10.0,
        "limite_salida_bytes": 1024,
        "parametros": {
            "type": "object",
            "properties": {
                "ruta": {"type": "string"},
                "contenido": {"type": "string"},
            },
            "required": ["ruta", "contenido"],
        },
        "funcion": lambda ruta, contenido: escribir_archivo(ruta, contenido, raiz),
    }
    registro["ejecutar"] = {
        "nombre": "ejecutar",
        "descripcion": "Ejecuta un comando de la lista blanca, sin shell, en sandbox.",
        "nivel": NIVEL_EJECUCION,
        "timeout": 30.0,
        "limite_salida_bytes": LIMITE_SALIDA_BYTES,
        "parametros": {
            "type": "object",
            "properties": {"argv": {"type": "array"}},
            "required": ["argv"],
        },
        "funcion": lambda argv: sandbox.ejecutar(
            argv, raiz, comandos_concedidos, timeout=30.0
        ),
    }
    registro["navegar"] = {
        "nombre": "navegar",
        "descripcion": "Descarga una URL https de dominio concedido y devuelve texto acotado.",
        "nivel": NIVEL_RED,
        "timeout": 20.0,
        "limite_salida_bytes": LIMITE_SALIDA_BYTES,
        "parametros": {
            "type": "object",
            "properties": {"url": {"type": "string"}},
            "required": ["url"],
        },
        "funcion": lambda url: _navegar(url, politica),
    }
    registro["proponer_memoria"] = {
        "nombre": "proponer_memoria",
        "descripcion": "Propone un texto para memoria; se sella tras verificar.",
        "nivel": NIVEL_ESCRITURA,
        "timeout": 5.0,
        "limite_salida_bytes": 1024,
        "parametros": {
            "type": "object",
            "properties": {"texto": {"type": "string"}},
            "required": ["texto"],
        },
        "funcion": lambda texto: "memoria aceptada para sellado",
    }
    registro["calcular"] = {
        "nombre": "calcular",
        "descripcion": "Calcula una expresión aritmética simple de forma determinista.",
        "nivel": NIVEL_LECTURA,
        "timeout": 2.0,
        "limite_salida_bytes": 256,
        "parametros": {
            "type": "object",
            "properties": {"expresion": {"type": "string"}},
            "required": ["expresion"],
        },
        "funcion": lambda expresion: _calcular(expresion),
    }
    registro["leer_honeycomb"] = {
        "nombre": "leer_honeycomb",
        "descripcion": "Lee un nodo Honeycomb por ID si hay capacidad concedida.",
        "nivel": NIVEL_LECTURA,
        "timeout": 5.0,
        "limite_salida_bytes": LIMITE_SALIDA_BYTES,
        "parametros": {
            "type": "object",
            "properties": {"nodo": {"type": "string"}},
            "required": ["nodo"],
        },
        # Sin capacidad concedida en esta pieza: denegar sin revelar existencia.
        "funcion": lambda nodo: (_ for _ in ()).throw(
            PermissionError("sin capacidad Honeycomb concedida; denegado")
        ),
    }
    return registro


def _ip_privada(host: str, timeout: float = 5.0) -> bool:
    """True si alguna IP resuelta del host es privada/loopback (R1).
    
    Resuelve DNS con timeout para evitar bloqueo indefinido.
    """
    import ipaddress
    import socket
    import threading

    resultado = {'ips': None, 'error': None}

    def resolver():
        try:
            resultado['ips'] = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
        except OSError as e:
            resultado['error'] = e

    hilo = threading.Thread(target=resolver, daemon=True)
    hilo.start()
    hilo.join(timeout=timeout)
    if hilo.is_alive():
        # Timeout: denegar por seguridad
        return True
    if resultado['error'] is not None:
        return True  # no resuelve: falla cerrado
    if resultado['ips'] is None:
        return True
    for info in resultado['ips']:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local \
                or ip.is_reserved or ip.is_multicast:
            return True
    return False


def _navegar(url: str, politica) -> str:
    """Navega revalidando cada redirect y la IP resuelta (R1).

    Cada salto pasa validar_url (https, dominio concedido, nada
    privado) y chequeo DNS: si el host resuelve a IP privada/
    loopback, denegado. Máximo 5 saltos.
    
    Requiere politica (no opcional) para validación consistente.
    """
    import urllib.request
    from urllib.parse import urlparse

    from .politica import validar_url

    class _RedirectSeguro(urllib.request.HTTPRedirectHandler):
        max_redirections = 5

        def redirect_request(self, req, fp, code, msg, headers, newurl):
            ok, motivo = validar_url(newurl, politica)
            if not ok:
                raise PermissionError(f"redirect denegado: {motivo}")
            host = (urlparse(newurl).hostname or "").lower()
            if _ip_privada(host):
                raise PermissionError("redirect denegado: host resuelve a IP privada")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    host = (urlparse(url).hostname or "").lower()
    if _ip_privada(host):
        raise PermissionError("host resuelve a IP privada; denegado")
    opener = urllib.request.build_opener(_RedirectSeguro)
    peticion = urllib.request.Request(
        url, headers={"User-Agent": "Roma-ArnesFractal/0.3"}
    )
    with opener.open(peticion, timeout=20.0) as resp:
        datos = resp.read(LIMITE_SALIDA_BYTES + 1)
    texto = datos[:LIMITE_SALIDA_BYTES].decode("utf-8", errors="replace")
    if len(datos) > LIMITE_SALIDA_BYTES:
        texto += "\n[... truncado por límite de salida]"
    return texto


def _calcular(expresion: str) -> str:
    """Aritmética determinista sin eval: solo dígitos y + - * / ( ) ."""
    import ast
    import operator

    ops = {ast.Add: operator.add, ast.Sub: operator.sub,
           ast.Mult: operator.mul, ast.Div: operator.truediv,
           ast.USub: operator.neg}

    MAX_PROFUNDIDAD = 20

    def evaluar(nodo, profundidad=0):
        if profundidad > MAX_PROFUNDIDAD:
            raise ValueError("expresión demasiado profunda; denegado")
        if isinstance(nodo, ast.Expression):
            return evaluar(nodo.body, profundidad + 1)
        if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)):
            return nodo.value
        if isinstance(nodo, ast.BinOp) and type(nodo.op) in ops:
            return ops[type(nodo.op)](
                evaluar(nodo.left, profundidad + 1),
                evaluar(nodo.right, profundidad + 1)
            )
        if isinstance(nodo, ast.UnaryOp) and type(nodo.op) in ops:
            return ops[type(nodo.op)](evaluar(nodo.operand, profundidad + 1))
        raise ValueError("expresión no permitida; denegado")

    if len(expresion) > 100:
        raise ValueError("expresión demasiado larga; denegado")
    resultado = evaluar(ast.parse(expresion, mode="eval"))
    return str(int(resultado)) if float(resultado).is_integer() else str(resultado)
