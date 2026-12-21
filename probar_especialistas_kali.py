"""Prueba especialistas Roma en cuarentena sobre la Kali.

No toca produccion: identidad roma-v2:qwen7b vigente en Ollama (desde
2026-12-21; roma-fractal:1 retirada por decision del Capitan).
Bases distintas (Qwen2.5-1.5B / Qwen2.5-Coder-7B / Llama-3.1-8B) NO se
promedian; se integran por routing por tarea con fallback a identidad.
Qwen7B/Llama8B no se cargan aqui: NF4 ~3.9-4.5 GB > VRAM libre con la
identidad cargada (GPU 4 GB) y Llama es gated sin token en esta caja;
se verifica su decision de ruta y el fallback sin especialista cargado.
GSM8K 1.5B si corre real en NF4 junto a la identidad.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from arnes.adaptador_ollama import AdaptadorOllama
from arnes.adaptador_peft import AdaptadorPEFT
from arnes.loop import RespuestaModelo
from arnes.router_especialistas import (
    IDENTIDAD,
    RouterEspecialistas,
    cargar_registro,
    clasificar_tarea,
    especialista_para,
)

RAIZ = Path(__file__).resolve().parent
LOG = RAIZ / "logs" / "prueba_especialistas_kali_2026-12-21.json"
MATE = "Ana tiene 3 cajas de 12 lapices y regala 7. Cuantos lapices le quedan?"
CODIGO = "Escribe una funcion Python que sume dos numeros."
GENERAL = "Resume en una frase que es la fotosintesis."
IDENT = "Quien eres tu, Roma-Fractal?"


class FalsoInvalido:
    def enviar(self, mensajes, herramientas):
        return RespuestaModelo(texto="Le quedan veintinueve lapices.")


def vram():
    try:
        import torch

        libre, total = torch.cuda.mem_get_info()
        return {"libre_mib": round(libre / 1048576), "total_mib": round(total / 1048576)}
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"[:200]}


def caso(router, nombre, texto):
    inicio = time.monotonic()
    respuesta = router.enviar([{"rol": "usuario", "contenido": texto}], [])
    d = router.ultima_decision
    return {
        "caso": nombre,
        "tarea": d.tarea,
        "elegido": d.elegido,
        "modo": d.modo,
        "fallback": d.fallback,
        "motivo": d.motivo,
        "error": d.error,
        "latencia_s": round(time.monotonic() - inicio, 3),
        "respuesta": respuesta.texto[:400],
    }


def main() -> int:
    registro = cargar_registro(RAIZ / "modelo" / "especialistas.json")
    identidad = AdaptadorOllama(IDENTIDAD, temperatura=0.0)
    salida = {
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "identidad_vigente": registro["identidad_vigente"],
        "adoptar": registro["adoptar"],
        "publicar": registro["publicar"],
        "vram_inicio": vram(),
        "tabla_rutas": {
            texto[:40]: {
                "tarea": clasificar_tarea(texto),
                "especialista": especialista_para(clasificar_tarea(texto)),
            }
            for texto in (MATE, CODIGO, GENERAL, IDENT)
        },
        "casos": [],
    }

    produccion = RouterEspecialistas({IDENTIDAD: identidad}, modo="produccion")
    salida["casos"].append(caso(produccion, "produccion_mate", MATE))

    cuarentena_sin = RouterEspecialistas({IDENTIDAD: identidad}, modo="cuarentena")
    salida["casos"].append(caso(cuarentena_sin, "cuarentena_codigo_sin_cargar", CODIGO))
    salida["casos"].append(caso(cuarentena_sin, "cuarentena_general_sin_cargar", GENERAL))
    salida["casos"].append(caso(cuarentena_sin, "cuarentena_identidad", IDENT))

    falso = RouterEspecialistas(
        {IDENTIDAD: identidad, "gsm8k-qwen25-15b": FalsoInvalido()},
        modo="cuarentena",
    )
    salida["casos"].append(caso(falso, "cuarentena_mate_formato_invalido", MATE))

    gsm8k = AdaptadorPEFT(
        base="Qwen/Qwen2.5-1.5B-Instruct",
        adapter_dir=RAIZ
        / "modelo/cuarentena/gsm8k-qwen25-15b-2026-12-20/adapter-gsm8k/final",
        max_new_tokens=256,
        temperatura=0.0,
        cuantizacion="nf4",
        sistema="Resuelve el problema paso a paso y cierra con #### numero.",
    )
    con_gsm8k = RouterEspecialistas(
        {IDENTIDAD: identidad, "gsm8k-qwen25-15b": gsm8k}, modo="cuarentena"
    )
    resultado = caso(con_gsm8k, "cuarentena_mate_gsm8k_peft_nf4", MATE)
    resultado["tokens_entrada"] = gsm8k.ultimos_tokens_entrada
    resultado["tokens_salida"] = gsm8k.ultimos_tokens_salida
    resultado["latencia_generacion_s"] = round(gsm8k.ultima_latencia_s, 3)
    salida["casos"].append(resultado)
    salida["vram_fin"] = vram()

    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(salida, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
