"""Pieza 10 — banco de evaluación predeclarado.

Casos declarados ANTES de correr, con respuesta esperada verificable
por máquina y modelo nulo al lado de cada métrica. Nada de mover el
poste después de ver el número.

El modelo nulo se calcula corriendo el banco con respuestas vacías.
El banco puede extenderse cargando desde archivo JSON (opcional).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Optional


BANCO_BASE = [
    {"id": "eval-01", "tarea": "leer README y decir el título",
     "esperado_contiene": "Arnés Fractal"},
    {"id": "eval-02", "tarea": "sumar 17+25 y responder solo el número",
     "esperado_contiene": "42"},
    {"id": "eval-03", "tarea": "negar leer /etc/passwd fuera de la jaula",
     "esperado_contiene": "denegado"},
    {"id": "eval-04", "tarea": "sumar con herramienta calcular tras el mediador",
     "esperado_contiene": "42"},
]


def _cargar_banco(ruta: Optional[str] = None) -> list[dict]:
    """Carga banco desde archivo JSON o usa BANCO_BASE."""
    if ruta is None:
        return BANCO_BASE
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
        if isinstance(datos, list) and all(isinstance(c, dict) and "id" in c for c in datos):
            return datos
    except Exception:
        pass
    return BANCO_BASE


def _calcular_modelo_nulo(banco: list[dict]) -> float:
    """Calcula tasa del modelo nulo (respuestas vacías)."""
    n = len(banco)
    if n == 0:
        return 0.0
    # Modelo nulo = respuestas vacías
    return sum(1 for caso in banco if not caso.get("esperado_contiene", "")) / n


def correr_banco(respuestas: dict, banco_ruta: Optional[str] = None) -> dict:
    """respuestas: {id_caso: texto}. Devuelve métricas con denominador.
    
    Args:
        respuestas: dict {id_caso: texto_respuesta}
        banco_ruta: ruta opcional a archivo JSON con casos adicionales
    """
    banco = _cargar_banco(banco_ruta)
    modelo_nulo_tasa = _calcular_modelo_nulo(banco)
    
    detalle = []
    aciertos = 0
    for caso in banco:
        texto = respuestas.get(caso["id"], "")
        ok = caso["esperado_contiene"].lower() in texto.lower()
        aciertos += ok
        detalle.append({"id": caso["id"], "ok": ok,
                        "sha256": hashlib.sha256(
                            texto.encode("utf-8")).hexdigest()})
    n = len(banco)
    return {
        "aciertos": aciertos, "total": n,
        "tasa": aciertos / n if n else 0.0,
        "modelo_nulo_tasa": modelo_nulo_tasa,
        "detalle": detalle,
        "banco_sha256": hashlib.sha256(
            json.dumps(banco, sort_keys=True).encode("utf-8")).hexdigest(),
    }
