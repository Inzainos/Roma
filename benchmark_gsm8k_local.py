#!/usr/bin/env python3
"""Benchmark GSM8K local para roma-v2:gsm8k — protocolo PREDECLARADO.

Fuentes del protocolo:
- eval.yaml del bucket hf://buckets/inzainos/gsm8k-bucket (descargado):
  template inspect-ai con \boxed{ANSWER}, split test.
- MANIFEST.json cuarentena: benchmark_test_sample=200, train_on_test=false.
- Baselines Colab (benchmark_base/adapter.json): base 39%, adapter 45%.

Protocolo local (fijado ANTES de correr):
1. test.parquet del bucket (1319 preguntas) → primeras 200 (muestreo Colab
   exacto no documentado; se usa orden natural del split, documentado aquí).
2. Prompt = template EXACTO de eval.yaml.
3. Extracción: \boxed{...}; si no hay, último número del texto (mimetiza
   el parsing de los benchmarks Colab, que produjo preds como 1.96875).
4. Gold: número tras '####' en el campo answer (formato estándar GSM8K).
5. Comparación numérica con tolerancia 1e-6.
6. num_predict=512 (Colab usó ~193-256; más generoso, documentado).
7. temperatura 0.2, top_p 0.95 (idéntico a eval_pokemon_tcg).

Uso: python3 benchmark_gsm8k_local.py [--modelo roma-v2:gsm8k] [--n 200]
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from pathlib import Path

import pandas as pd

BASE = "http://127.0.0.1:11434"
PARQUET = Path("/tmp/gsm8k-bucket/test.parquet")

TEMPLATE = (
    "Solve the following math problem efficiently and clearly.  The last line\n"
    "of your response should be of the following format: 'Therefore, the final\n"
    "answer is: $\\boxed{{ANSWER}}$. I hope it is correct' (without quotes)\n"
    "where ANSWER is just the final number or expression that solves the\n"
    "problem. Think step by step before answering.\n\n"
    "{prompt}"
)


def gold_desde_answer(answer: str) -> float | None:
    """GSM8K answer format: '... #### 42' → 42.0"""
    m = re.search(r"####\s*(-?[\d,]+(?:\.\d+)?)", answer)
    if not m:
        return None
    return float(m.group(1).replace(",", ""))


def pred_desde_respuesta(resp: str) -> float | None:
    """Extrae \boxed{N}; fallback: último número del texto."""
    m = re.search(r"\\boxed\{(-?[\d,]+(?:\.\d+)?)\}", resp)
    if not m:
        # último número con/sin coma
        nums = re.findall(r"-?\d{1,3}(?:,\d{3})*(?:\.\d+)?", resp)
        if nums:
            try:
                return float(nums[-1].replace(",", ""))
            except ValueError:
                return None
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return None


def llamar(modelo: str, prompt: str, timeout: int = 120) -> tuple[str, float, int]:
    cuerpo = {
        "model": modelo,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0.2, "num_predict": 512, "top_p": 0.95},
    }
    req = urllib.request.Request(
        f"{BASE}/api/chat",
        data=json.dumps(cuerpo).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        datos = json.loads(resp.read().decode("utf-8"))
    return (
        datos.get("message", {}).get("content", ""),
        round(time.perf_counter() - t0, 2),
        (datos.get("prompt_eval_count") or 0) + (datos.get("eval_count") or 0),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", default="roma-v2:gsm8k")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--salida", default="benchmark_gsm8k_local_resultados.json")
    args = ap.parse_args()

    df = pd.read_parquet(PARQUET)
    print(f"═══ BENCHMARK GSM8K LOCAL — protocolo predeclarado ═══")
    print(f"Modelo: {args.modelo} | Preguntas: {args.n} de {len(df)} (primeras N del split test)")
    print(f"Template: eval.yaml inspect-ai (\\boxed) | num_predict=512 | temp=0.2")
    print(f"Baselines Colab: base 39% / adapter 45%")
    print()

    df = df.head(args.n)
    resultados = []
    aciertos = 0
    t_inicio = time.time()

    for i, row in df.iterrows():
        gold = gold_desde_answer(row["answer"])
        prompt = TEMPLATE.format(prompt=row["question"])
        try:
            resp, lat, tok = llamar(args.modelo, prompt)
            pred = pred_desde_respuesta(resp)
            ok = (gold is not None and pred is not None and abs(gold - pred) < 1e-6)
        except Exception as exc:
            resp, lat, tok = f"ERROR: {type(exc).__name__}: {exc}"[:200], 0, 0
            pred, ok = None, False
        aciertos += ok
        resultados.append({
            "idx": int(i), "gold": gold, "pred": pred, "ok": ok,
            "latencia_s": lat, "tokens": tok,
            "respuesta": resp[:200],
        })
        marca = "✅" if ok else "❌"
        if (i + 1) % 25 == 0 or i < 3:
            tasa = aciertos / (i + 1)
            print(f"  {marca} [{i+1}/{args.n}] tasa acumulada: {tasa:.1%} ({time.time()-t_inicio:.0f}s)", flush=True)

    tasa = aciertos / len(resultados)
    print()
    print(f"═══ RESULTADO FINAL ═══")
    print(f"{args.modelo}: {aciertos}/{len(resultados)} = {tasa:.1%}")
    print(f"vs Colab: base 39% / adapter 45%")
    print(f"Delta vs adapter Colab: {tasa - 0.45:+.1%}")
    latencias = [r["latencia_s"] for r in resultados if r["latencia_s"] > 0]
    if latencias:
        print(f"Latencia media: {sum(latencias)/len(latencias):.1f}s | tokens medios: {sum(r['tokens'] for r in resultados)/len(resultados):.0f}")

    informe = {
        "protocolo": "benchmark_gsm8k_local predeclarado 2026-12-21 (template eval.yaml bucket, primeras N del test, \\boxed + último número fallback, num_predict 512)",
        "modelo": args.modelo,
        "n": len(resultados),
        "aciertos": aciertos,
        "tasa": round(tasa, 4),
        "baselines_colab": {"base": 0.39, "adapter": 0.45},
        "delta_vs_adapter": round(tasa - 0.45, 4),
        "detalle": resultados,
    }
    Path(args.salida).write_text(json.dumps(informe, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n💾 Guardado en {args.salida}")


if __name__ == "__main__":
    main()