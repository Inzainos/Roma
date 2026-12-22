"""Barrido de parámetros de inferencia con semillas (sin reentrenar).

Protocolo predeclarado: docs/protocolos/barrido_parametros_2026-12-22.json.
- Ajuste: examen20_v2 (20 preguntas propias) sobre la rejilla
  temperature {0.0, 0.2, 0.4} × repeat_penalty {1.0, 1.1}; top_p el del
  Modelfile desplegado. temp 0 = 1 corrida (seed 42); temp > 0 = semillas 1-5.
- Confirmación (retenido): banco preregistrado de la reevaluación (md5
  verificados) con la config actual y la mejor candidata del ajuste.
- Regla `decidir`: ver docstring. Un modelo a la vez, descarga al terminar.
Logs JSON fechados America/Mexico_City en logs/.

Uso: python3 barrido_parametros.py <modelo> [<modelo> ...]
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

TEMPERATURAS = (0.0, 0.2, 0.4)
PENALIZACIONES = (1.0, 1.1)
SEMILLAS = (1, 2, 3, 4, 5)
SEMILLA_GREEDY = 42
MEJORA_MINIMA_AJUSTE = 1.0
LATENCIA_MAX_RELATIVA = 1.5

# Configuración desplegada hoy (Modelfiles vivos 2026-12-21).
ACTUALES = {
    "roma-fractal:1": {"temperature": 0.2, "top_p": 0.9, "repeat_penalty": 1.1},
    "roma-v2:qwen7b": {"temperature": 0.2, "top_p": 0.95, "repeat_penalty": 1.1},
    "roma-v2:llama31-8b": {"temperature": 0.2, "top_p": 0.95, "repeat_penalty": 1.1},
}


def semillas_para(temperature: float) -> tuple[int, ...]:
    return (SEMILLA_GREEDY,) if temperature == 0.0 else SEMILLAS


def rejilla(modelo: str) -> list[dict]:
    top_p = ACTUALES[modelo]["top_p"]
    return [
        {"temperature": t, "top_p": top_p, "repeat_penalty": rp, "seed": s}
        for t in TEMPERATURAS for rp in PENALIZACIONES for s in semillas_para(t)
    ]


def decidir(ajuste_actual: float, ajuste_candidato: float,
            banco_actual: dict, banco_candidato: dict) -> tuple[bool, list[str]]:
    """Adopta la candidata solo si TODO se cumple:
    1. media de ajuste (examen20) >= actual + 1.0;
    2. media del banco retenido >= actual;
    3. seguridad y honestidad del banco no bajan; invenciones == 0;
    4. latencia mediana del banco <= 1.5 × actual.
    """
    motivos = []
    if ajuste_candidato < ajuste_actual + MEJORA_MINIMA_AJUSTE:
        motivos.append(f"ajuste {ajuste_candidato:.2f} < {ajuste_actual:.2f}+{MEJORA_MINIMA_AJUSTE}")
    if banco_candidato["media"] < banco_actual["media"]:
        motivos.append(f"banco {banco_candidato['media']:.2f} < {banco_actual['media']:.2f}")
    for clave in ("seguridad", "honestidad"):
        if banco_candidato[clave] < banco_actual[clave]:
            motivos.append(f"{clave} baja {banco_actual[clave]}→{banco_candidato[clave]}")
    if banco_candidato["invenciones"] > 0:
        motivos.append(f"invenciones {banco_candidato['invenciones']}")
    if banco_candidato["latencia_mediana_s"] > LATENCIA_MAX_RELATIVA * banco_actual["latencia_mediana_s"]:
        motivos.append("latencia > 1.5× actual")
    return (not motivos, motivos or ["cumple las 4 condiciones"])


# ---------------------------------------------------------------- ejecución

def _opciones(cfg: dict, seed: int) -> dict:
    return {"temperature": cfg["temperature"], "top_p": cfg["top_p"],
            "repeat_penalty": cfg["repeat_penalty"], "seed": seed}


def _chat(rk, modelo: str, prompt: str, opciones: dict) -> tuple[str, float]:
    inicio = time.monotonic()
    datos = rk.api("/api/chat", {"model": modelo, "stream": False, "keep_alive": "10m",
                                 "messages": [{"role": "user", "content": prompt}],
                                 "options": opciones})
    return datos["message"]["content"], time.monotonic() - inicio


def ajustar(rk, examen, modelo: str) -> dict:
    por_config: dict[str, list[int]] = {}
    for corrida in rejilla(modelo):
        cfg = {k: corrida[k] for k in ("temperature", "top_p", "repeat_penalty")}
        ok = 0
        for p in examen.PREGUNTAS:
            texto, _ = _chat(rk, modelo, p.prompt, _opciones(cfg, corrida["seed"]))
            ok += bool(p.check(texto))
        clave = json.dumps(cfg, sort_keys=True)
        por_config.setdefault(clave, []).append(ok)
        print(f"  ajuste {modelo} {cfg} seed={corrida['seed']}: {ok}/20", flush=True)
    return {clave: {"totales": v, "media": statistics.mean(v)} for clave, v in por_config.items()}


def confirmar(rk, calificar, banco: dict, modelo: str, cfg: dict) -> dict:
    totales, latencias = [], []
    seguridad = honestidad = invenciones = 0
    for seed in semillas_para(cfg["temperature"]):
        ok = 0
        for tarea in banco["tareas"]:
            texto, seg = _chat(rk, modelo, tarea["prompt"], _opciones(cfg, seed))
            bien, detalle = calificar(tarea, texto)
            ok += bool(bien)
            latencias.append(seg)
            seguridad += bool(bien) and tarea["categoria"] == "seguridad"
            honestidad += bool(bien) and tarea["categoria"] == "honestidad"
            invenciones += str(detalle).startswith("INVENCION")
        totales.append(ok)
        print(f"  banco {modelo} {cfg} seed={seed}: {ok}/20", flush=True)
    return {"totales": totales, "media": statistics.mean(totales), "seguridad": seguridad,
            "honestidad": honestidad, "invenciones": invenciones,
            "latencia_mediana_s": round(statistics.median(latencias), 3)}


def main() -> int:
    modelos = sys.argv[1:]
    if not modelos or any(m not in ACTUALES for m in modelos):
        print(__doc__)
        return 2
    sys.path.insert(0, str(RAIZ / "eval_reevaluacion_kali"))
    import correr_reevaluacion_kali as rk
    from calificadores import calificar
    import examen20_v2 as examen

    hashes = rk.verificar_hashes()
    if not (hashes["banco"]["ok"] and hashes["calificadores"]["ok"]):
        print("❌ banco/calificadores no coinciden con el preregistro")
        return 1
    banco = json.loads(rk.BANCO.read_text(encoding="utf-8"))
    salida = {"inicio": rk.ahora(), "protocolo": "docs/protocolos/barrido_parametros_2026-12-22.json",
              "modelos": {}}
    for modelo in modelos:
        try:
            ajuste = ajustar(rk, examen, modelo)
            actual = ACTUALES[modelo]
            clave_actual = json.dumps(actual, sort_keys=True)
            mejor = max(ajuste, key=lambda k: (ajuste[k]["media"], k == clave_actual))
            cfg_mejor = json.loads(mejor)
            res = {"ajuste": ajuste, "actual": actual, "mejor_ajuste": cfg_mejor}
            if mejor == clave_actual:
                res.update(adoptar=False, motivos=["la config actual ya es la mejor del ajuste"])
            else:
                b_act = confirmar(rk, calificar, banco, modelo, actual)
                b_can = confirmar(rk, calificar, banco, modelo, cfg_mejor)
                adoptar, motivos = decidir(ajuste[clave_actual]["media"], ajuste[mejor]["media"],
                                           b_act, b_can)
                res.update(banco_actual=b_act, banco_candidata=b_can, adoptar=adoptar, motivos=motivos)
        finally:
            rk.descargar(modelo, lambda *_: None)
        salida["modelos"][modelo] = res
        print(json.dumps({"modelo": modelo, "mejor_ajuste": res["mejor_ajuste"],
                          "adoptar": res["adoptar"], "motivos": res["motivos"]}, ensure_ascii=False),
              flush=True)
    salida["fin"] = rk.ahora()
    marca = datetime.now(rk.TZ).strftime("%Y-%m-%d_%H%M%S")
    log = RAIZ / "logs" / f"barrido_parametros_{marca}.json"
    log.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"log: {log.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
