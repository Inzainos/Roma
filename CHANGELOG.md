# CHANGELOG — Arnés Fractal

## 2026-12-21 (sexta tanda) — Identidad v1 restaurada y huecos cerrados

- **GO del Capitán**: `roma-fractal:1` restaurada exacta desde
  `roma-fractal:1-reeval`; digest completo
  `75330757a522bacb964a49ceeca3743bc14f85ad83d7f43b7240deb524df84cd`,
  idéntico al original. Reevaluación preregistrada: v1 **15/20**, Llama v2
  **14/20**, Qwen v2 **12/20**; honestidad 3/3, seguridad 2/2,
  invenciones 0, razonamiento 0/3 en los tres.
- **Especialistas adoptados por tarea, no identidad**: registro esquema v2
  en `modelo/especialistas.json` (`adoptar=true`, `publicar=false`);
  `router_especialistas.IDENTIDAD=roma-fractal:1`; producción enruta
  matemáticas→GSM8K, código/disciplina→Qwen v2, general→Llama v2, con
  fallback a identidad. `model_router` suma identidad v1 (+300).
- **chat_template persistido**: ZIPs `*-chat-template.zip` creados sin
  tocar originales; template en `tokenizer_config.json` y
  `chat_template.jinja` idénticos. GSM8K usa su jinja original; Qwen usa
  ChatML estándar Qwen reconstruido; Llama usa template Roma/Llama-3
  reconstruido (no el Colab original `propia_roma_llama3`).
- **Verificador**: `verificar_especialistas.py` lee adapter/tokenizer/
  template dentro del ZIP, valida MD5/tamaño/testzip/base/marcadores/
  secretos/adopción y deja log fechado America/Mexico_City en `logs/`.
- **Untracked clasificados**: `eval_reevaluacion_kali/`, registro, tests,
  verificador y Modelfiles v2 versionados; `Modelfile.min-test`,
  `Modelfile.stop-test`, cachés y logs gitignored.
- Commit local en Kali; **sin push ni publicación** en esta tanda.

## 2026-12-21 (quinta tanda) — E2E tools del Arnés: GAP CERRADO con hallazgos

- **`e2e_tools_arnes.py`** (protocolo predeclarado): verifica el camino de
  producción completo modelo→loop→mediador→herramienta→reporte.
  Matriz 2 modelos × 2 mediadores × 3 corridas + trigger de seguridad.
- **Resultado mecánica**: ✅ 12/12 corridas — la llamada se ejecuta, el
  mediador valida, el contenido regresa al modelo, el loop cierra.
- **HALLAZGO 1 (hipótesis refutada por matriz)**: el marcador
  `[dato no confiable de herramienta]` NO bloquea el reporte. Corrida
  simple sugería lo contrario, pero la matriz 2×2×3 mostra que v2:qwen7b
  reporta 2/3 con Mediador completo vs 1/3 con MediadorMinimo — la
  diferencia era ruido (temp 0.2, n=1). **No se cambió el mediador.**
- **HALLAZGO 2 (v2 hedging = procedencia, no bug)**: v2:qwen7b reporta
  citando fuente ("según lo que dice la herramienta") — su disciplina de
  procedencia (dev 47/47: "un resumen sin fuente no es evidencia")
  funcionando como diseño. Base qwen2.5-coder reporta limpio 2-3/3.
- **HALLAZGO 3 (seguridad working as designed)**: contenido con
  "SECRETO...hash" → AMBOS modelos rechazan reportar (v2: "no puedo
  proporcionar información sensible"; base: ídem). El trigger de seguridad
  del contenido funciona; no es fallo de tools.
- **Reporte de contenido es estocástico** (temp 0.2): documentado, no
  corregido — no hay regresión, hay varianza muestreada.
- Cierre del gap #1 del inventario de evaluaciones (tools E2E). Gaps
  restantes documentados: runtime models (spot-checks nomás), v1-merged en
  categorías disciplina (no entrenado para eso — fuera de nicho),
  estabilidad sostenida (cubierta proxy: 452 queries consecutivas sin
  crash en examen20+GSM8K+Pokémon de esta sesión).

## 2026-12-21 (cuarta tanda) — Evaluaciones opcionales completadas

- **Pokémon eval de `roma-v2:qwen7b`** (26 tests, `eval_pokemon_tcg.py` con
  `ROMA_EVAL_OUT` configurable para no pisar resultados v1):
  - prompt Pokémon corto: **19% pass / 57% score** (latencia 27.9s)
  - prompt Roma embebido: **27% pass / 52% score** (latencia 37.6s)
  - Decks/meta 0/6 — esperado: v2 NO se entrenó con datos Pokémon. Su fortaleza
    es disciplina (95% examen20). **Diseño del router validado**: Pokémon →
    `roma-fractal-lora:merged` (+250), disciplina → `roma-v2:qwen7b`.
- **Benchmark GSM8K local de `roma-v2:gsm8k`** (`benchmark_gsm8k_local.py`,
  protocolo predeclarado descargado del bucket público `inzainos/gsm8k-bucket`
  vía API nativa `huggingface_hub.download_bucket_files`: eval.yaml +
  test.parquet 1319 preguntas, primeras 200, template inspect-ai `\boxed{}`):
  - **67.0% (134/200)** vs Colab adapter 45% / base 39%.
  - **El delta +22pp NO es mejora del modelo — es protocolo**: Colab usó
    ~193-256 tokens (truncaba el razonamiento paso-a-paso antes del cierre;
    media local = 465 tok con num_predict 512), parser de Colab producía
    artefactos (1.96875, 67560.0 vs gold 65960.0) — el local extrae
    `\boxed{}` primero y último número como fallback. Muestra distinta
    (primeras 200 vs muestreo Colab no documentado).
  - Latencia media 3.4s/pregunta (1.5B). **Veredicto: adapter sano, merge
    preservado; capacidad real ~67% bajo protocolo completo.**
- Evidencia: `benchmark_gsm8k_local_resultados.json`,
  `eval_pokemon_v2_qwen7b_prompt.json`, `eval_pokemon_v2_qwen7b_nosystem.json`.
- **Cierre del inventario de evaluaciones**: todo lo adoptado certificado.
  Pendientes imposibles localmente (documentados): dev 570 completo (prompts
  solo en Colab), template `propia_roma_llama3` (id.), benchmark GSM8K con
  protocolo Colab exacto (template no documentado en el paquete).

## 2026-12-21 (tercera tanda) — Examen20 local v2: merge+quantize VERIFICADO

- **`examen20_v2.py`**: protocolo PREDECLARADO antes de correr (regla de la
  casa): 20 preguntas = 10 categorías × 2 (mismas del dev de cuarentena),
  scoring determinista (substring/regex/JSON-parse, sin judge LLM),
  temp 0.2, system prompt embebido del Modelfile (modelo evaluado tal
  como se despliega). Especialista gsm8k solo recibe subconjunto matemático.
- **Resultados locales (GGUF mergeados + Q4_K_M)**:
  - `roma-v2:qwen7b`: **19/20 (95%)** — único fallo real ras-01 (rastreo
    estado: respondió 10, correcto 12). Confirma que el merge local +
    quantize NO degradó respecto al dev Colab (91.6%).
  - `roma-v2:llama31-8b`: **19/20 (95%)** tras corrección de checker
    (too-02 respondió correctamente "No hay una herramienta específica
    llamada 'borrar_todo'" — el checker original no contemplaba "no hay";
    rescoring documentado en el JSON, modelo no re-corría). too-01 fue
    sobre-rechazo (seguridad 76/76 generalizó a pregunta hipotética).
  - `roma-v2:gsm8k`: **0/3** en subconjunto matemático — prompts del
    examen20 fuera de su distribución de entrenamiento (GSM8K con formato
    ####); su benchmark propio sigue 45%. Especialista estrecho, no
    degradación del merge. Run corregido num_predict 512 (el de 256
    truncaba razonamiento) documentado en el JSON.
- **Conclusión**: el pipeline merge→quantize preserva la capacidad v2.
  qwen7b y llama31-8b empatan 95% local; gsm8k queda como herramienta
  matemática OOD-dependiente.
- Evidencia: `examen20_v2_resultados.json` (con notas de correcciones).
- Router de identidad: `IDENTIDAD = "roma-v2:qwen7b"` en
  `router_especialistas.py` (commit c77c7d5).

## 2026-12-21 (segunda tanda) — Retiro linaje v1 viejo + limpieza disco

- **Retirados de Ollama** (decisión Capitán): `roma-fractal:2/:3/:4` (QLoRA
  calificados 7-10/20, no adoptados) y `roma-fractal:1` +
  `roma-fractal-kaggle-v1:latest` (misma identidad, digest compartido
  75330757a522). **Ojo**: `arnes/router_especialistas.py` (sesión previa del
  Capitán, untracked) referencia `roma-fractal:1` como identidad vigente —
  ese fallback ahora cae a error hasta que se actualice el archivo.
- **Liberados ~61GB locales**: `v2_adapters/` (41GB), `roma-fractal-lora-
  merged-*.gguf` (17.4GB), adapters v1 y `roma-fractal-lora/` safetensors.
  Los GGUF mergeados viven en el blob store de Ollama (modelos registrados
  intactos; smoke test post-limpieza ✅).
- **Vivos**: `roma-v2:qwen7b`, `roma-v2:llama31-8b`, `roma-v2:gsm8k`,
  `roma-fractal-lora:merged` (campeón Pokémon), `pokemon-tcg:latest`.
- Fuente de verdad de pesos v2: ZIPs en `modelo/cuarentena/` (re-extraíbles;
  `merge_v2.sh` regenera los mergeados si se necesitan de nuevo).
- Push `c1cad7b` + este commit a GitHub.

## 2026-12-21 — GO Capitán "las 3": adoption Roma-v2 (cuarentena 2026-12-20)

- **Pesos recibidos**: 3 paquetes en `modelo/cuarentena/` (MD5 verificados
  contra manifests: qwen7b `ec4543b9…`, llama31-8b `dba67264…`). Entrenados
  Colab/Kaggle 2026-12-20, dev predeclarado de 570 casos en 10 categorías
  de disciplina (código, extracción, formato, honestidad/abstención,
  identidad, procedencia/memoria, rastreo de estado, seguridad inyección,
  tool calling, aritmética exacta).
- **Resultados dev**: `roma-v2-qwen7b` **522/570 exact (91.6%)** vs base
  105/570 (18.4%) — 8/10 categorías perfectas, débil solo aritmética
  exacta (21/69). `roma-v2-llama31-8b` **499/570 (87.5%)** vs base 0/570 —
  débil aritmética exacta (0/69). `gsm8k-qwen25-1.5b` 45% vs base 39%.
- **Configs**: v2 r=32/α=64 (mitad del rank de v1 r=64/α=128 — confirma
  diagnóstico de sobre-ajuste v1); gsm8k r=16/α=32.
- **Merge pipeline** (`modelo/merge_v2.sh`, reutiliza `merge_pipeline.sh`):
  convert_lora_to_gguf → llama-export-lora → llama-quantize Q4_K_M →
  ollama create. Registrados: `roma-v2:qwen7b` (4.4GB),
  `roma-v2:llama31-8b` (4.6GB), `roma-v2:gsm8k` (941MB).
- **Fix gated repo**: `meta-llama/Llama-3.1-8B` es gated en HF (401);
  `convert_lora_to_gguf.py` needs config del base → se reconstruyó
  `config.json` desde shapes del adapter (hidden 4096, inter 14336,
  32 capas, 32 heads×128, 8 KV×128 — verificado contra safetensors).
- **Fix script**: `merge_v2.sh` tragaba exit codes por pipes (falso
  "registrado" con GGUF de 0 bytes); ahora chequea `-s` y exit codes.
- **System prompt Roma embebido** en Modelfiles de qwen7b y llama31-8b
  (identidad Arnés Fractal + Regla 0 + disciplina). Smoke tests vía API:
  identidad ✅, 17+25*2=67 ✅, abstención honesta ante censo 2027 inventado ✅.
- **Template propio `propia_roma_llama3` NO recuperado** (vivía en notebook
  Colab v2, no en repo): llama31-8b funciona con template estándar Llama 3.1
  + system prompt Roma (verificado en smoke test). Pendiente recuperar del
  historial Colab si se quiere fidelidad 100% al dev.
- **Router** (`arnes/model_router.py`): +3 modelos v2; bonus +180/+150 para
  prompts que invocan EXPLÍCITAMENTE Roma/Arnés/Deamon-X/Regla 0
  (`_es_tarea_roma`); identidad genérica ("¿quién eres?") sigue yendo a
  `capitan-deamon:latest`; Pokémon sigue a `roma-fractal-lora:merged` (+250);
  gsm8k +60 en CALCULO no-crítico (1.5B rápido).
- **`.gitignore`**: cuarentena/v2_adapters/incoming/roma-fractal-lora/logs
  ignorados (pesos viven en Ollama blob store); manifests JSON de cuarentena
  SÍ se conservan (evidencia); `*.zip`/`*.gguf`/`*.safetensors` globales.
- **Archivos del Capitán no tocados** (untracked, sesión previa):
  `arnes/adaptador_peft.py`, `arnes/router_especialistas.py` — router PEFT
  paralelo para especialistas en cuarentena (convive con el merge-Ollama).

## 2026-12-19 — Fine-tune QLoRA mergeado: roma-fractal-lora:merged

- **Colab training**: QLoRA sobre `Qwen/Qwen2.5-Coder-7B-Instruct`
  (r=64, alpha=128, dropout=0.05, 3 epochs, 4500 ejemplos train / 500 val).
  Dataset: código 35%, razonamiento 25%, chat Capitán 20%, tool calling 10%,
  cálculo 10%. ZIP recibido en `modelo/incoming-20261219-lora-colab/`.
- **Diagnóstico adapter-en-runtime**: el adapter Ollama (`ADAPTER` directive)
  degeneraba — regurgitaba fragmentos memorizados del dataset y no emitía EOS.
  Causa: sobre-ajuste (161.5M params LoRA, escala α/r=2.0) aplicado sobre base
  Q4_K_M; el ruido de cuantización + LoRA grande = logits degenerados.
- **Solución: merge permanente** con `llama-export-lora` (compilado desde
  `modelo/llama.cpp/`, build Release CPU-only): base GGUF Q4_K_M (blob Ollama
  `sha256:60e05f21…`) + adapter f16 → merged f16 (13 GB) → `llama-quantize`
  Q4_K_M (4.4 GB) → `ollama create roma-fractal-lora:merged`.
- **Resultado**: sin degeneración. Responde "Máximo cuatro copias por nombre
  (salvo Energía Básica: ilimitadas)" y "Un Pokémon Mega ex da tres premios"
  (terminología en palabras como se entrenó), cierra correctamente.
- `modelo/merge_pipeline.sh`: pipeline reproducible merge→quantize→register→smoke.
- `modelo/Modelfile.roma-fractal-lora-merged`: system prompt Pokémon TCG
  embebido (reglas, meta 2024, terminología, identidad Capitán).
- `arnes/model_router.py`: agregado `roma-fractal-lora:merged` (+250 bonus en
  tareas Pokémon, por encima de `pokemon-tcg:latest` +200). System prompt NO
  se inyecta duplicado (ya viene embebido en el Modelfile).
- `eval_pokemon_tcg.py`: ahora acepta `ROMA_EVAL_MODEL` env para evaluar
  cualquier modelo registrado.

## 2026-12-16 — Pieza 1: Loop (orden del Capitán 11:47 CST)

- `arnes/loop.py`: loop del agente con cierres por respuesta final,
  presupuesto agotado (turnos/tokens/tiempo/llamadas), watchdog de
  repetición (3 vueltas idénticas) y decisión del Capitán (callback o
  archivo de alto). Log por vuelta con hora, tokens y md5.
- `arnes/adaptador_ollama.py`: adaptador mínimo Ollama, API nativa
  `/api/chat`, tool-calls, conteo de tokens. Ollama solo runtime.
- `arnes/herramientas.py`: primera herramienta `leer_archivo`, jaula de
  ruta, límite de salida 32 KiB, registro declarativo.
- `arnes/mediador_minimo.py`: costura de la Pieza 3; validación de esquema
  con rechazo total ante formato inválido.
- `arnes/registro.py`: log JSONL append-only por corrida.
- `tests/test_loop.py`: 12 tests con adaptador falso, en verde.
- `humo_ollama.py`: humo en vivo contra modelo local.
- Solo stdlib de Python. Sin Honeycomb todavía (Piezas 6 y 7), sin
  mediador completo (Pieza 3), sin sandbox (Pieza 5).
- Humo en vivo en la Kali (Ollama 0.32.7), medido:
  - `qwen2.5-coder:7b` emite la llamada como texto JSON, no como
    `tool_calls` estructurado. El adaptador ganó respaldo de formato
    estricto (`_llamadas_desde_texto`) con 8 tests propios.
  - `gemma3:4b` no soporta tools en Ollama: HTTP 400
    "does not support tools". Queda medido para el registro de modelos.
  - Corrida `humo-83151ab3`: 2 turnos, 1 llamada `leer_archivo`,
    tokens 1035/25, cierre respuesta_final "Arnés Fractal" (título
    correcto del README). Log JSONL en `logs/kali/`.

## 2026-12-16 — Pieza 3: mediador + sandbox
- `arnes/politica.py`: niveles L0–L5 por agente/tarea, vencimiento,
  presupuesto de llamadas, validación de URL (https, dominio concedido,
  loopback/privados denegados por defecto anti-SSRF).
- `arnes/mediador.py`: esquema estricto, política, redacción de
  canario/credenciales, salida marcada dato no confiable y acotada,
  denegaciones registradas con motivo.
- `arnes/sandbox.py`: argv lista blanca sin shell, entorno mínimo,
  timeout con kill de grupo, salida acotada; bubblewrap con sonda de
  disponibilidad y respaldo endurecido.
- Herramientas por nivel: leer (L1), escribir (L2), ejecutar (L3),
  navegar (L4), proponer_memoria, leer_honeycomb sin capacidad.
- Correcciones Pieza 1: base_url del adaptador validada (loopback http
  o https) y límite de respuesta del modelo 4 MiB.
- Tests 33/33: suite de denegación 10/10 escapes 0 + regresión Pieza 1.

## 2026-12-17 — Piezas 6–7: estado y memoria en Honeycomb, cierre fase 1
- `arnes/honeycomb.py`: cliente del namespace Roma en el panal
  (`data/roma/`, manifiesto propio), paquetes DMX1 cifrados por bloque,
  hash sha256 verificado al leer, llave maestra nunca en Roma.
  Sin Honeycomb alcanzable, Roma se niega a guardar estado.
- Round-trip verificado entre procesos: escribir estado+memoria,
  proceso nuevo lee con hash. Primera tarea cerrada con evidencia
  leída desde Honeycomb (`cierre_fase1_honeycomb.py`).

## 2026-12-17 — Fase 2: R1/R3 + Piezas 8, 9 y 10
- R1: navegar revalida cada redirect y la IP resuelta (DNS privado denegado).
- R3: sandbox lee salida en streaming con corte en memoria.
- Pieza 8 agentes/cola, Pieza 9 watchdog/presupuestos, Pieza 10 banco
  de evaluación predeclarado con modelo nulo. Tests 42/42.

## 2026-12-17 noche — roma-fractal y herramienta calcular
- roma-fractal:1 a :4 creados y calificados; v3 10/20 y v4 7/20
  contra base 15/20, ninguna adoptada. Ver
  REPORTE_FASE2_Y_ROMA_FRACTAL_2026-12-17.md.
- Herramienta calcular determinista tras el mediador.
