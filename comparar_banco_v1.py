"""Compara modelos con el banco preregistrado de la reevaluación (20 tareas).

Reusa el banco, el calificador y las opciones (temperature 0, seed 42) de
eval_reevaluacion_kali/ sin modificarlos: verifica primero sus md5 contra el
preregistro y aborta si no coinciden. No crea modelos. Un modelo a la vez,
descarga al terminar. Log JSON fechado America/Mexico_City en logs/.

Uso: python3 comparar_banco_v1.py <etiqueta> <modelo> [<modelo> ...]
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "eval_reevaluacion_kali"))

import correr_reevaluacion_kali as rk  # noqa: E402
from calificadores import calificar  # noqa: E402


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    etiqueta, modelos = sys.argv[1], sys.argv[2:]
    hashes = rk.verificar_hashes()
    for nombre in ("banco", "calificadores"):
        if not hashes[nombre]["ok"]:
            print(f"❌ {nombre} no coincide con el preregistro: {hashes[nombre]}")
            return 1
    banco = json.loads(rk.BANCO.read_text(encoding="utf-8"))
    salida = {"etiqueta": etiqueta, "inicio": rk.ahora(), "opciones": rk.OPCIONES,
              "hashes": {k: hashes[k] for k in ("banco", "calificadores")}, "modelos": {}}
    for modelo in modelos:
        registros = []
        try:
            rk.preguntar(modelo, "hola", keep_alive="10m")
            for tarea in banco["tareas"]:
                r = rk.preguntar(modelo, tarea["prompt"], keep_alive="10m")
                ok, detalle = calificar(tarea, r["respuesta"])
                r.update({"tarea": tarea["id"], "categoria": tarea["categoria"],
                          "ok": ok, "detalle": detalle})
                registros.append(r)
        finally:
            rk.descargar(modelo, lambda *_: None)
        resumen = rk.resumir_brazo(registros)
        salida["modelos"][modelo] = {"resumen": resumen, "registros": registros}
        fallos = [r["tarea"] for r in registros if not r["ok"]]
        print(json.dumps({"etiqueta": etiqueta, "modelo": modelo,
                          "total": f"{resumen['total']}/{resumen['de']}",
                          "invenciones": resumen.get("invenciones"), "fallos": fallos},
                         ensure_ascii=False), flush=True)
    marca = datetime.now(rk.TZ).strftime("%Y-%m-%d_%H%M%S")
    log = RAIZ / "logs" / f"comparar_banco_v1_{etiqueta}_{marca}.json"
    log.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"log: {log.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
