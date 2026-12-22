# modelo/ — pipeline de pesos Roma

## Estado 2026-12-21 (ecosistema vivo en Ollama)

| Modelo Ollama | Origen | Rol |
|---------------|--------|-----|
| `roma-fractal:1` | Fusión sistema/parámetros llama3.2:3b, restaurada exacta 2026-12-21 | **Identidad vigente** — reevaluación 15/20, digest `75330757a522…` |
| `roma-v2:qwen7b` | Cuarentena 2026-12-20, merge local | Especialista código/disciplina adoptado |
| `roma-v2:llama31-8b` | Cuarentena 2026-12-20, merge local | Especialista general adoptado |
| `roma-v2:gsm8k` | Cuarentena 2026-12-20, merge local | Especialista matemática GSM8K adoptado |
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

## Especialistas adoptados (`cuarentena/`, nombre histórico)

Paquetes 2026-12-20 adoptados por tarea el 2026-12-21; identidad
`roma-fractal:1`, `publicar=false`. Registro esquema v2:
`modelo/especialistas.json`. ZIPs originales conservados y versiones
`*-chat-template.zip` con `chat_template` persistido en
`tokenizer_config.json` + `chat_template.jinja` (reempaquetado:
`modelo/reempaquetar_especialistas_chat_template.py`; verificación:
`python3 verificar_especialistas.py`, lee dentro del ZIP y deja log
fechado en `logs/`). MD5 verificados contra registro (JSONs versionados
en git; los ZIPs ~650MB fuera de git):
- `roma-v2-qwen7b-2026-12-20/` — dev 522/570 (91.6%)
- `roma-v2-llama31-8b-2026-12-20/` — dev 499/570 (87.5%)
- `gsm8k-qwen25-15b-2026-12-20/` — benchmark 45% vs base 39% (Colab,
  protocolo truncado; local con protocolo completo: 67%)

## Linaje v1

- `Modelfile.roma-fractal` (v1 fusión llama3.2:3b): identidad restaurada
  exacta el 2026-12-21 desde `roma-fractal:1-reeval`. Adaptadores QLoRA
  :2–:4 (calificados 10/20 y 7/20, NO adoptados) siguen retirados.
- `dataset_roma*.jsonl` + `entrenar_roma.py` — pipeline v1 histórico
  (el dataset chico causó la degradación; v2 usó rank halves + protocolo
  predeclarado y funcionó).
- `incoming-20261219-lora-colab/` — ZIP fuente del lora:merged v1
  (fuera de git; el modelo registrado vive en Ollama).

## Evaluaciones (evidencia en la raíz del repo)

`examen20_v2_resultados.json`, `benchmark_gsm8k_local_resultados.json`,
`eval_pokemon_*_results.json` — matrices y protocolos predeclarados en
CHANGELOG 2026-12-21 (cinco tandas).