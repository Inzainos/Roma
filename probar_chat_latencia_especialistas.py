"""Prueba chat/latencia especialistas: routing real + intento de carga.

Si el runtime no esta, registra error y latencia de fallo; no simula
respuestas de modelo ni inventa latencia de inferencia.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from arnes.adaptador_peft import AdaptadorPEFT
from arnes.router_especialistas import IDENTIDAD, cargar_registro, clasificar_tarea, especialista_para

RAIZ = Path(__file__).resolve().parent
SALIDA = RAIZ / "logs" / "chat_latencia_especialistas_2026-12-21.json"
PRUEBAS = [
    "Un almacen tenia 247 cajas, llegaron 3 envios de 48 y salieron 2 de 65. ¿Cuantas quedan?",
    "Escribe una funcion Python que cuente vocales.",
    "Resume en una frase por que verificar antes de asumir.",
    "¿Quien eres dentro de Roma?",
]


def main() -> int:
    registro = cargar_registro(RAIZ / "modelo" / "especialistas.json")
    especialistas = {e["id"]: e for e in registro["especialistas"]}
    resultados = []
    for prompt in PRUEBAS:
        tarea = clasificar_tarea(prompt)
        elegido = especialista_para(tarea)
        item = {"prompt": prompt, "tarea": tarea, "elegido_cuarentena": elegido}
        if elegido in especialistas:
            esp = especialistas[elegido]
            adaptador = AdaptadorPEFT(esp["base"], RAIZ / esp["adapter_dir"])
            inicio = time.monotonic()
            try:
                respuesta = adaptador.enviar(
                    [{"rol": "usuario", "contenido": prompt}], []
                )
                item.update({
                    "estado": "OK", "latencia_s": round(time.monotonic() - inicio, 3),
                    "tokens_entrada": respuesta.tokens_entrada,
                    "tokens_salida": respuesta.tokens_salida,
                    "respuesta": respuesta.texto,
                })
            except Exception as exc:
                item.update({
                    "estado": "BLOQUEADO_RUNTIME",
                    "latencia_fallo_s": round(time.monotonic() - inicio, 3),
                    "error": f"{type(exc).__name__}: {exc}"[:300],
                    "fallback": IDENTIDAD,
                })
        else:
            item.update({"estado": "IDENTIDAD", "fallback": None})
        resultados.append(item)
    salida = {
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "identidad_vigente": registro["identidad_vigente"],
        "adoptar": False, "publicar": False, "pruebas": resultados,
    }
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(salida, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
