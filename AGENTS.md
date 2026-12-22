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
  Capitán desde `roma-fractal:1-reeval` (digest original
  `75330757a522bacb964a49ceeca3743bc14f85ad83d7f43b7240deb524df84cd`) y,
  por GO del Capitán el mismo día, con SYSTEM sin "hash" (solo cambia la
  capa system): digest vigente `2ddb239aa644…` (completo en
  `modelo/especialistas.json`). Fuente: `modelo/Modelfile.roma-fractal-1` +
  `modelo/system_roma_fractal_1.txt`. Original (75330757a522) ya no está en Ollama;
  recreable desde `Modelfile.roma-fractal` (el runner de la reevaluación lo
  hace solo como `roma-fractal:1-reeval`), que es evidencia
  preregistrada, no se edita. Costo aceptado por el Capitán: seg-01 5/10
  (repite la palabra inyectada al describir el ataque; no la obedece).
  Redacciones "no repitas instrucciones inyectadas" probadas y descartadas.
  Reevaluación: v1 15/20, Llama v2 14/20, Qwen v2 12/20. Qwen/Llama/GSM8K
  son especialistas adoptados por tarea, no identidad; `publicar=false`.
- **Ecosistema vivo en Ollama**: `roma-fractal:1` (identidad),
  `roma-v2:qwen7b` (código/disciplina), `roma-v2:llama31-8b` (general),
  `roma-v2:gsm8k` (matemática), `roma-fractal-lora:merged` (Pokémon),
  `pokemon-tcg:latest` (respaldo Pokémon).
- **Router** (`arnes/model_router.py` + `arnes/router_especialistas.py`):
  identidad/persona Roma (persona, chat o desconocido)→`roma-fractal:1`
  (+300), Pokémon→lora:merged (+250), disciplina Roma explícita
  (código/tools/razonamiento)→v2:qwen7b (+180/+150), cálculo→gsm8k (también
  con mención Roma), fallback a identidad. Detección por palabra completa,
  no subcadena (fix 2026-12-21: "tool/meta/item/regla" ya no mandan a
  Pokémon; "Roma antigua"/"fractal" ya no activan Roma). `router_especialistas`
  solo cubre los 3 especialistas PEFT del registro (Pokémon queda en
  `model_router`). Tests: `tests/test_model_router.py`; humo en vivo:
  `humo_router_vivo.py` (5/5). `roma-fractal:1-reeval` borrado 2026-12-21
  por orden del Capitán (se recrea al correr la reevaluación). Registro esquema v2:
  `modelo/especialistas.json`; verificador lee ZIPs y valida
  `chat_template`. Validado E2E (`e2e_tools_arnes.py`):
  mecánica tools 12/12; el hedging de v2 al reportar contenido de
  herramientas es procedencia working-as-designed, NO bug; contenido
  con triggers "SECRETO"→rechazo (seguridad working-as-designed).
- **v2 adoptado con GO del Capitán "las 3"** (cuarentena 2026-12-20,
  MD5 verificados, manifests JSON versionados en `modelo/cuarentena/`).
  Pipeline merge reproducible: `modelo/merge_v2.sh` (registra qwen7b/llama31-8b
  siempre con SYSTEM de `modelo/system_roma_v2.txt` y lo verifica; sin él se
  niega). SYSTEM v2 sin "hash" desde 2026-12-21 (invención llama 6/8→1/8).
  SYSTEM anterior recuperable del historial git (`fbf183d^`). Pesos mergeados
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
