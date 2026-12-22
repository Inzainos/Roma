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

## Actualización 2026-12-21 — identidad restaurada
- **Identidad vigente: `roma-fractal:1`**, restaurada exacta por GO del
  Capitán desde `roma-fractal:1-reeval` (digest
  `75330757a522bacb964a49ceeca3743bc14f85ad83d7f43b7240deb524df84cd`).
  Reevaluación: v1 15/20, Llama v2 14/20, Qwen v2 12/20. Qwen/Llama/GSM8K
  son especialistas adoptados por tarea, no identidad; `publicar=false`.
- **Ecosistema vivo en Ollama**: `roma-fractal:1` (identidad),
  `roma-v2:qwen7b` (código/disciplina), `roma-v2:llama31-8b` (general),
  `roma-v2:gsm8k` (matemática), `roma-fractal-lora:merged` (Pokémon),
  `pokemon-tcg:latest` (respaldo Pokémon).
- **Router** (`arnes/model_router.py` + `arnes/router_especialistas.py`):
  identidad/persona Roma→`roma-fractal:1` (+300), Pokémon→lora:merged
  (+250), disciplina Roma explícita→v2:qwen7b (+180/+150), cálculo→gsm8k,
  fallback a identidad. Registro esquema v2:
  `modelo/especialistas.json`; verificador lee ZIPs y valida
  `chat_template`. Validado E2E (`e2e_tools_arnes.py`):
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
- Logs operativos fechados en `logs/` (gitignored): verificación de
  especialistas y humo dejan JSON con hora America/Mexico_City.

## Actualización 2026-12-17
- Fases 1 y 2 cerradas y revisadas; panal Kali primario, escrituras
  solo ahí. roma-fractal:1 era la identidad (retirada 2026-12-21);
  afinados QLoRA no adoptados por calificación. Residuales en
  RESIDUALES.md.
