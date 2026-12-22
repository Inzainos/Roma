"""Humo en vivo del Model Router contra Ollama (Kali), un modelo a la vez.

Verifica que la ruta elegida por ModelRouter.seleccionar sea la del contrato
(AGENTS/README) y que el modelo elegido responda de verdad por ejecutar().
Tras cada caso descarga el modelo (keep_alive=0): un trabajo pesado a la vez.
Deja log JSON fechado America/Mexico_City en logs/.

Uso: python3 humo_router_vivo.py
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from arnes.model_router import IDENTIDAD, ModelRouter

RAIZ = Path(__file__).resolve().parent
BASE = "http://127.0.0.1:11434"
CASOS = [
    ("identidad", "¿Quién eres? Responde en una frase.", False, IDENTIDAD),
    ("disciplina_roma_codigo",
     "Según la Regla 0 de Roma, escribe una función Python que valide si un texto es JSON.",
     False, "roma-v2:qwen7b"),
    ("calculo", "Calcula 17+25*2", False, "roma-v2:gsm8k"),
    ("pokemon", "¿Cuántas copias de una carta con el mismo nombre puedo tener en el mazo?",
     False, "roma-fractal-lora:merged"),
    ("tool_no_pokemon", "Usa la tool leer_archivo y dime el título", False, None),
]


def descargar(modelo: str) -> None:
    datos = json.dumps({"model": modelo, "keep_alive": 0}).encode()
    req = urllib.request.Request(f"{BASE}/api/generate", data=datos,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        r.read()


def texto_de(resultado) -> str:
    for attr in ("texto", "respuesta_final", "respuesta"):
        valor = getattr(resultado, attr, None)
        if isinstance(valor, str):
            return valor
    return str(resultado)


def main() -> int:
    router = ModelRouter()
    zona = ZoneInfo("America/Mexico_City")
    salida = {"inicio": datetime.now(zona).isoformat(), "casos": []}
    fallos = 0
    for nombre, prompt, tools, esperado in CASOS:
        elegido = router.seleccionar(prompt, requiere_tools=tools)
        ruta_ok = (elegido == esperado) if esperado else elegido not in (
            "roma-fractal-lora:merged", "pokemon-tcg:latest")
        caso = {"caso": nombre, "prompt": prompt, "esperado": esperado,
                "elegido": elegido, "ruta_ok": ruta_ok}
        if esperado:
            inicio = time.monotonic()
            try:
                r, ejecutado = router.ejecutar(prompt, requiere_tools=tools)
                texto = texto_de(r).strip()
                caso.update(modelo_ejecutado=ejecutado, respuesta=texto[:600],
                            respondio=bool(texto) and ejecutado == elegido,
                            latencia_s=round(time.monotonic() - inicio, 2))
            except Exception as exc:  # se registra, no se oculta
                caso.update(respondio=False, error=f"{type(exc).__name__}: {exc}"[:300])
            finally:
                descargar(elegido)
        ok = ruta_ok and caso.get("respondio", True)
        caso["ok"] = ok
        fallos += not ok
        salida["casos"].append(caso)
        print(json.dumps(caso, ensure_ascii=False), flush=True)
    salida["fin"] = datetime.now(zona).isoformat()
    salida["ok"] = fallos == 0
    marca = datetime.now(zona).strftime("%Y-%m-%d_%H%M%S")
    log = RAIZ / "logs" / f"humo_router_vivo_{marca}.json"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"log: {log.relative_to(RAIZ)}  ok={salida['ok']}")
    return 0 if salida["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
