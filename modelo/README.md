# modelo/ — pipeline de pesos Roma

## Estado 2026-12-21 (ecosistema vivo en Ollama)

| Modelo Ollama | Origen | Rol |
|---------------|--------|-----|
| `roma-v2:qwen7b` | Quarentena 2026-12-20, merge local | **Identidad vigente** — disciplina 95% |
| `roma-v2:llama31-8b` | Cuarentena 2026-12-20, merge local | Alternativa disciplina 95% |
| `roma-v2:gsm8k` | Cuarentena 2026-12-20, merge local | Matemática GSM8K 67% local |
| `roma-fractal-lora:merged` | Colab 2026-12-19, merge local | Campeón Pokémon TCG 42% |
| `pokemon-tcg:latest` | externo | Respaldo Pokémon 35% |

Los GGUF mergeados viven en el blob store de Ollama (~/.ollama/models/blobs/);
los archivos locales grandes están fuera de git (.gitignore).

## Scripts del pipeline

- `merge_pipeline.sh` — merge v1 (lora-colab 2026-12-19 → lora:merged)
- `merge_v2.sh` — merge v2 genérico: `./merge_v2.sh <dir_adapter> <base_gguf> <nombre_ollama> [quant]`
  (convert_lora_to_gguf → llama-export-lora → llama-quantize → ollama create)
- `prepare_finetune.py` — generador del dataset v1 (5,000 ejemplos)
- `train_lora.py` / `train_lora_colab.ipynb` — entrenamiento QLoRA (la
  versión del notebook que corrió en Colab T4 está pusheada: MAX_SEQ=1024,
  BF16=False, max_memory 14GiB+2GiB)
- `llama.cpp/` — build local (llama-export-lora + llama-quantize compilados)

## Cuarentena (`cuarentena/`)

Paquetes 2026-12-20 con MD5 verificados contra manifests (JSONs
versionados en git; los ZIPs ~650MB fuera de git):
- `roma-v2-qwen7b-2026-12-20/` — dev 522/570 (91.6%)
- `roma-v2-llama31-8b-2026-12-20/` — dev 499/570 (87.5%)
- `gsm8k-qwen25-15b-2026-12-20/` — benchmark 45% vs base 39% (Colab,
  protocolo truncado; local con protocolo completo: 67%)

## Linaje v1 (histórico, RETIRADO de Ollama)

- `Modelfile.roma-fractal` (v1 fusión llama3.2:3b) y adaptadores
  QLoRA v2-v4 (calificados 10/20 y 7/20, NO adoptados) — borrados en
  limpieza 2026-12-21 (~61GB liberados).
- `dataset_roma*.jsonl` + `entrenar_roma.py` — pipeline v1 histórico
  (el dataset chico causó la degradación; v2 usó rank halves + protocolo
  predeclarado y funcionó).
- `incoming-20261219-lora-colab/` — ZIP fuente del lora:merged v1
  (fuera de git; el modelo registrado vive en Ollama).

## Evaluaciones (evidencia en la raíz del repo)

`examen20_v2_resultados.json`, `benchmark_gsm8k_local_resultados.json`,
`eval_pokemon_*_results.json` — matrices y protocolos predeclarados en
CHANGELOG 2026-12-21 (cinco tandas).