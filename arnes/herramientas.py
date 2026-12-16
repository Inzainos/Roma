"""Pieza 4 (primera herramienta) — registro declarativo del Arnés Fractal.

Orden de armado paso 1: una sola herramienta, leer_archivo, la más segura:
solo lectura, jaula de ruta dentro de una raíz, límite de salida. Cada
herramienta declara esquema, permisos, timeout y límite; el mediador
(Pieza 3) valida antes de ejecutar.
"""

from __future__ import annotations

from pathlib import Path

LIMITE_SALIDA_BYTES = 32_768


def leer_archivo(ruta: str, raiz: Path) -> str:
    raiz = Path(raiz).resolve()
    destino = (raiz / ruta).resolve()
    if raiz != destino and raiz not in destino.parents:
        raise ValueError(f"ruta fuera de la jaula: {ruta}")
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
