# AGENTS.md — Arnés Fractal

- Principio del Capitán: archivos propios desde cero, solo los modelos base
  son de fuera. Base de datos: Honeycomb Grid, no SQLite genérica como
  fuente principal. Motor propio; Ollama solo runtime de modelos locales;
  no OpenCode como motor de agente.
- Estructura: 12 piezas en `~/workspace/your_files/arnes-fractal-piezas.md`.
  Chat que lleva la Pieza 1 (loop): Programación. El Capitán puede dar
  órdenes directas en ese chat además de despachos vía Coordinador.
- Regla 0: nunca asumir, siempre verificar. Cada pieza cierra con
  evidencia: archivos, líneas, md5, tests corridos, log.
- El modelo propone, el mediador dispone. Rechazo total ante formato
  inválido; nada se ejecuta a medias.
- Secretos nunca en prompt, memoria, logs ni dashboard.
- Documentación permanente: README + AGENTS.md + CHANGELOG al día, scripts
  con logs de salida en `logs/`.
- Nada a GitHub, main ni publicación sin decisión del Capitán.
- Quantum queda con su bot, no tocar.

## Actualización 2026-12-21
- **Identidad vigente: `roma-v2:qwen7b`** (roma-fractal:1/:2/:3/:4 y
  kaggle-v1 RETIRADOS de Ollama por decisión del Capitán; `router_
  especialistas.IDENTIDAD` actualizado a roma-v2:qwen7b).
- **Ecosistema vivo en Ollama**: `roma-v2:qwen7b` (disciplina, examen20
  95%), `roma-v2:llama31-8b` (alternativa, 95%), `roma-v2:gsm8k`
  (matemática, GSM8K local 67%), `roma-fractal-lora:merged` (campeón
  Pokémon TCG, 42%), `pokemon-tcg:latest` (respaldo Pokémon, 35%).
- **Router** (`arnes/model_router.py`): Pokémon→lora:merged (+250),
  disciplina Roma explícita→v2:qwen7b (+180/+150), identidad genérica→
  capitan-deamon, cálculo→gsm8k. Validado E2E (`e2e_tools_arnes.py`):
  mecánica tools 12/12; el hedging de v2 al reportar contenido de
  herramientas es procedencia working-as-designed, NO bug; contenido
  con triggers "SECRETO"→rechazo (seguridad working-as-designed).
- **v2 adoptado con GO del Capitán "las 3"** (cuarentena 2026-12-20,
  MD5 verificados, manifests JSON versionados en `modelo/cuarentena/`).
  Pipeline merge reproducible: `modelo/merge_v2.sh`. Pesos mergeados
  viven en blob store Ollama (NO en git; .gitignore los excluye).
- Evaluaciones: TODO lo adoptado certificado (CHANGELOG 2026-12-21,
  cinco tandas). JSONs de evidencia versionados.
- Panal Kali primario sigue vigente; escrituras solo ahí.

## Actualización 2026-12-17
- Fases 1 y 2 cerradas y revisadas; panal Kali primario, escrituras
  solo ahí. roma-fractal:1 era la identidad (retirada 2026-12-21);
  afinados QLoRA no adoptados por calificación. Residuales en
  RESIDUALES.md.
